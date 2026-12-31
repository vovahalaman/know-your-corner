"""HTTP API: lets the React page talk to the agent.

Run: uv run uvicorn know_your_corner.api:app --reload --reload-dir know_your_corner
Online, or after `npm --prefix frontend run build`, it also sends the page itself.
"""

import hmac
import json
import logging
import secrets
from collections.abc import Callable, Iterator
from dataclasses import asdict
from pathlib import Path
from queue import SimpleQueue
from threading import Thread
from typing import Annotated, Any
from uuid import UUID

from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from itsdangerous import BadSignature, URLSafeSerializer
from pydantic import AfterValidator, BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.sessions import SessionMiddleware

from know_your_corner import agent, config, contract, db, llm, tools, tracing
from know_your_corner.schemas import Contract

log = logging.getLogger(__name__)
app = FastAPI(title="Know Your Corner")

LOGIN = all((config.GOOGLE_CLIENT_ID, config.GOOGLE_CLIENT_SECRET, config.SESSION_SECRET))
# The cookie is signed: a visitor can read it but not change it. So it holds only the user's id and name.
SECRET = config.SESSION_SECRET or secrets.token_hex()
app.add_middleware(SessionMiddleware, secret_key=SECRET, same_site="lax", https_only=config.ONLINE)
oauth = OAuth()
oauth.register(
    "google",
    client_id=config.GOOGLE_CLIENT_ID,
    client_secret=config.GOOGLE_CLIENT_SECRET,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid profile", "code_challenge_method": "S256"},
)


@app.get("/api/me")
def me(request: Request) -> dict:
    return {"name": request.session.get("user", {}).get("name"), "login": LOGIN}


@app.get("/api/auth/login")
async def login(request: Request) -> RedirectResponse:
    if not LOGIN:
        raise HTTPException(503, "Login is not set up")
    return await oauth.google.authorize_redirect(request, request.url_for("callback"), prompt="select_account")


@app.get("/api/auth/callback")
async def callback(request: Request) -> RedirectResponse:
    """Google sends the user back here. The library checks that the answer belongs to this browser's login."""
    try:
        user = (await oauth.google.authorize_access_token(request))["userinfo"]
    except Exception as e:
        if isinstance(e, OAuthError) and e.error == "access_denied":  # the user pressed Cancel
            return RedirectResponse("/chat")
        log.exception("login failed")
        return RedirectResponse("/chat?login=failed")
    request.session.clear()
    # sub: Google's id for this person, the same one that the Streamlit app saves chats under
    request.session["user"] = {"id": user["sub"], "name": user.get("name") or "Your account"}
    return RedirectResponse("/chat")


@app.post("/api/auth/logout", status_code=204)
def logout(request: Request) -> None:
    request.session.clear()


def _user_id(request: Request) -> str | None:
    return request.session.get("user", {}).get("id")


def _logged_in(user_id: Annotated[str | None, Depends(_user_id)]) -> str:
    if user_id is None:
        raise HTTPException(401, "Log in first")
    return user_id


# Always from the cookie, never from the page, so nobody can ask for another user's data.
Visitor = Annotated[str | None, Depends(_user_id)]  # None: a guest
User = Annotated[str, Depends(_logged_in)]


# Every question costs money, so online each day has a limit. A yes/no answer counts too, and reading a contract is one more.
GUEST_LIMIT, NETWORK_LIMIT, USER_LIMIT, TOTAL_LIMIT = 20, 200, 50, 500


def _count_question(request: Request, user_id: Visitor) -> None:
    if not config.ONLINE:
        return
    if user_id:
        limits = [(f"user {user_id}", USER_LIMIT, f"You’ve asked your {USER_LIMIT} questions for today. Come back tomorrow.")]
    else:
        guest = request.session.setdefault("guest", secrets.token_hex(8))
        # Deleting the cookie makes a new guest, so guests also share a limit per network (a whole campus can be one).
        # Google puts the real address last; the visitor can make up everything before it. Only a hash is saved.
        address = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
        network = hmac.new(SECRET.encode(), address.encode(), "sha256").hexdigest()
        limits = [
            (f"guest {guest}", GUEST_LIMIT, f"You’ve asked your {GUEST_LIMIT} questions for today. Log in to ask more, or come back tomorrow."),
            (f"network {network}", NETWORK_LIMIT, "Too many questions from your network today. Log in to ask more, or come back tomorrow."),
        ]
    limits.append(("everyone", TOTAL_LIMIT, "The guide has reached its limit for today. Come back tomorrow."))
    for who, limit, message in limits:
        if db.count_question(who) > limit:
            raise HTTPException(429, message)


def _database_down(request: Request, e: Exception) -> JSONResponse:
    log.error("database failed", exc_info=e)
    return JSONResponse({"detail": "The database can't be reached"}, 503)


for error in db.Error:
    app.add_exception_handler(error, _database_down)


# Chats


# A yes/no question waits in the page, not on the server. It is signed, so the page can't change what a yes does.
pending_box = URLSafeSerializer(SECRET, salt="pending")


def _finished(turn: agent.Turn, user_id: str | None, chat_id: str, question: str) -> dict[str, Any]:
    """The last event of a turn. Saves the turn for a logged-in user."""
    if not turn.ok:
        return {"error": turn.text}
    answer = {"text": turn.text, "interaction_id": turn.interaction_id, "places": turn.places}
    if turn.report:
        answer["report"] = turn.report
    if turn.pending:
        answer["pending"] = pending_box.dumps([user_id, chat_id, question, asdict(turn.pending)])
    elif user_id:
        try:
            db.save_turn(user_id, chat_id, question, turn.text, turn.places, bool(turn.report))
            answer["saved"] = True
        except db.Error:
            log.exception("could not save the turn")
            answer["saved"] = False
    return {"done": answer}


def _stream(run: Callable[..., agent.Turn], user_id: str | None, chat_id: str, question: str) -> StreamingResponse:
    """Runs a turn and sends one line of JSON per event: {"tool"}, {"text"} so far, then {"done"} or {"error"}."""
    events: SimpleQueue = SimpleQueue()

    def work() -> None:
        try:
            turn = run(on_tool=lambda name: events.put({"tool": name}), on_text=lambda text: events.put({"text": text}))
            events.put(_finished(turn, user_id, chat_id, question))
        except Exception:
            log.exception("turn failed")
            events.put({"error": agent.FALLBACK})
        finally:
            tracing.langfuse.flush()  # Cloud Run pauses the server after the last line, so traces go out before it
            events.put(None)

    def lines() -> Iterator[str]:
        Thread(target=work).start()  # its own thread, so a closed browser tab doesn't stop the turn halfway
        for event in iter(events.get, None):
            yield json.dumps(event, ensure_ascii=False) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")


def _not_huge(c: Contract) -> Contract:
    if len(c.model_dump_json()) > 200_000:  # about ten times a long contract; more would only cost money
        raise ValueError("The contract is too large")
    return c


PageContract = Annotated[Contract, AfterValidator(_not_huge)]  # it comes from the page, so anyone can change it


class Question(BaseModel):
    chat_id: UUID
    text: str = Field(min_length=1, max_length=4000)
    interaction_id: str | None = None  # from the previous answer, so the agent remembers the chat
    contract: PageContract | None = None  # from /api/contract: the page keeps it, the server doesn't


@app.post("/api/chat", dependencies=[Depends(_count_question)])
def chat(q: Question, user_id: Visitor) -> StreamingResponse:
    history = []
    if user_id and not q.interaction_id:  # a reopened chat: the model gets the earlier messages as text
        try:
            history = db.load_chat(user_id, str(q.chat_id))
        except db.Error:  # the chat still works, just without memory
            log.exception("could not load the history")

    def run(**callbacks) -> agent.Turn:
        return agent.handle(q.text, q.interaction_id, history=history, user_id=user_id, session_id=str(q.chat_id),
                            contract=q.contract, **callbacks)

    return _stream(run, user_id, str(q.chat_id), q.text)


class Decision(BaseModel):
    pending: str
    approved: bool
    contract: PageContract | None = None


@app.post("/api/confirm", dependencies=[Depends(_count_question)])
def confirm(d: Decision, user_id: User) -> StreamingResponse:
    """The user's yes or no to a question from the agent."""
    try:
        asked_user, chat_id, question, data = pending_box.loads(d.pending)
    except BadSignature:
        raise HTTPException(400, "Unknown question")
    if asked_user != user_id:
        raise HTTPException(400, "Unknown question")
    pending = agent.Pending(**data | {"calls": [llm.ToolCall(**call) for call in data["calls"]]})

    def run(**callbacks) -> agent.Turn:
        return agent.confirm(pending, d.approved, user_id, contract=d.contract, **callbacks)

    return _stream(run, user_id, chat_id, question)


@app.get("/api/chats")
def list_chats(user_id: User) -> list[dict[str, str]]:
    return [{"id": c["_id"], "title": c["title"]} for c in db.list_chats(user_id)]


@app.get("/api/chats/{chat_id}")
def load_chat(chat_id: UUID, user_id: User) -> list[dict[str, Any]]:
    messages = db.load_chat(user_id, str(chat_id))
    if not messages:
        raise HTTPException(404, "No such chat")
    return [{"question": q["content"], "text": a["content"], "places": a.get("places", []),
             "checked_contract": a.get("checked_contract", False)}
            for q, a in zip(messages[::2], messages[1::2])]


@app.delete("/api/chats/{chat_id}", status_code=204)
def delete_chat(chat_id: UUID, user_id: User) -> None:
    db.delete_chat(user_id, str(chat_id))


# Contracts


MAX_PDF = 10 * 1024 * 1024  # bytes


@app.post("/api/contract", dependencies=[Depends(_count_question)])
async def read_contract(request: Request, chat_id: UUID) -> Contract:
    """The body is the PDF itself. Nothing is stored: the facts go back to the page, which sends them with each question."""
    pdf = bytearray()
    async for part in request.stream():
        pdf += part
        if len(pdf) > MAX_PDF:
            raise HTTPException(413, "The PDF is larger than 10 MB")
    if not pdf.startswith(b"%PDF-"):  # the file's name alone proves nothing
        raise HTTPException(415, "Not a PDF")
    result = await run_in_threadpool(contract.read, bytes(pdf), str(chat_id))
    if result is None:
        raise HTTPException(502, "The contract could not be read")
    return result


# Saved places


def _tool(name: str, args: dict[str, Any], user_id: str) -> dict[str, Any]:
    result = tools.run_tool(name, args, user_id, confirmed=True)  # the click on the bookmark is the yes
    if "error" in result:
        log.warning("%s: %s", name, result["error"])
        raise HTTPException(400, "That didn't work")
    return result


@app.get("/api/places")
def list_places(user_id: User) -> list[dict[str, Any]]:
    return [{"name": p["name"], "rent": p.get("rent_room")} for p in _tool("get_shortlist", {}, user_id)["shortlist"]]


class SavedPlace(BaseModel):
    name: str
    saved: bool


@app.post("/api/places")
def save_place(p: SavedPlace, user_id: User) -> list[dict[str, Any]]:
    """Saves or removes a place. Returns the new list."""
    _tool("save_to_shortlist" if p.saved else "remove_from_shortlist", {"neighborhood": p.name}, user_id)
    return list_places(user_id)


# The page. While developing, Vite sends it instead (port 5173).


PAGE = Path(__file__).resolve().parent.parent / "frontend" / "dist"

if PAGE.is_dir():
    @app.get("/")
    @app.get("/chat")
    @app.get("/chat/{chat_id}")
    def page() -> FileResponse:
        # no-cache: the browser asks for the newest page each time, because it names the newest scripts
        return FileResponse(PAGE / "index.html", headers={"Cache-Control": "no-cache"})

    app.mount("/assets", GZipMiddleware(StaticFiles(directory=PAGE / "assets")))
    app.mount("/", StaticFiles(directory=PAGE))
