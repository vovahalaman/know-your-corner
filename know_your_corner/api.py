"""HTTP API: lets the React page talk to the agent.

Run: uv run uvicorn know_your_corner.api:app --reload --reload-dir know_your_corner
Online, or after `npm --prefix frontend run build`, it also sends the page itself.
"""

import hmac
import ipaddress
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
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from itsdangerous import BadSignature, URLSafeSerializer
from pydantic import AfterValidator, BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as NotFound
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.sessions import SessionMiddleware

from know_your_corner import agent, config, contract, db, llm, tools, tracing
from know_your_corner.schemas import Contract

log = logging.getLogger(__name__)
app = FastAPI(title="Know Your Corner")

LOGIN = all((config.GOOGLE_CLIENT_ID, config.GOOGLE_CLIENT_SECRET, config.SESSION_SECRET))
# The cookie is signed: a visitor can read it but not change it. So it holds only the user's id, name and picture address.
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
    user = request.session.get("user", {})
    return {"name": (user["name"] or "Student") if user else None, "picture": user.get("picture"), "login": LOGIN}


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
    request.session["user"] = {"id": user["sub"], "name": user.get("name"), "picture": user.get("picture")}
    return RedirectResponse("/chat")


@app.post("/api/auth/logout", status_code=204)
def logout(request: Request) -> None:
    request.session.clear()


def _user_id(request: Request) -> str | None:
    return request.session.get("user", {}).get("id")


def _name(request: Request) -> str | None:
    return request.session.get("user", {}).get("name")


def _logged_in(user_id: Annotated[str | None, Depends(_user_id)]) -> str:
    if user_id is None:
        raise HTTPException(401, "Log in first")
    return user_id


# Always from the cookie, never from the page, so nobody can ask for another user's data.
Visitor = Annotated[str | None, Depends(_user_id)]  # None: a guest
User = Annotated[str, Depends(_logged_in)]
Name = Annotated[str | None, Depends(_name)]


# Every question costs money, so online each day has a limit. A yes/no answer counts too, and reading a contract is one more.
GUEST_LIMIT, NETWORK_LIMIT, USER_LIMIT, TOTAL_LIMIT = 20, 200, 50, 500


def _network(address: str) -> str:
    """One home has billions of IPv6 addresses, which all share their first half."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    return str(ipaddress.ip_network((ip, 64), strict=False)) if ip.version == 6 else address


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
        network = hmac.new(SECRET.encode(), _network(address).encode(), "sha256").hexdigest()
        limits = [
            (f"guest {guest}", GUEST_LIMIT, f"You’ve asked your {GUEST_LIMIT} questions for today. Log in to ask more, or come back tomorrow."),
            (f"network {network}", NETWORK_LIMIT, "Too many questions from your network today. Log in to ask more, or come back tomorrow."),
        ]
    limits.append(("everyone", TOTAL_LIMIT, "The guide has reached its limit for today. Come back tomorrow."))
    for who, limit, message in limits:
        count = db.count_question(who)
        if count > limit:
            raise HTTPException(429, message)
    if count == 1:  # the first question of the day, from anyone
        Thread(target=tracing.forget_old).start()


def _database_down(request: Request, e: Exception) -> JSONResponse:
    log.error("database failed", exc_info=e)
    return JSONResponse({"detail": "The database can't be reached"}, 503)


for error in db.Error:
    app.add_exception_handler(error, _database_down)


# Chats


# A yes/no question waits in the page, not on the server. It is signed, so the page can't change what a yes does.
pending_box = URLSafeSerializer(SECRET, salt="pending")
# The page also carries how long its chat is, together with Gemini's id of the last answer. Signed for the same reason.
chat_box = URLSafeSerializer(SECRET, salt="chat")


def _open_chat(token: str | None) -> tuple[str | None, int]:
    """Gemini's id of the last answer, and the chat's length in tokens."""
    try:
        interaction_id, tokens = chat_box.loads(token) if token else (None, 0)
        return interaction_id, tokens
    except BadSignature:  # changed by the visitor, or from before an update of the app: go on without memory
        return None, 0


def _finished(turn: agent.Turn, user_id: str | None, chat_id: str, question: str, new: bool) -> dict[str, Any]:
    """The last event of a turn. Saves the turn for a logged-in user. new: nothing in this chat was answered before."""
    if not turn.ok:
        return {"error": turn.text}
    chat = turn.interaction_id and chat_box.dumps([turn.interaction_id, turn.tokens])
    answer = {"text": turn.text, "interaction_id": chat, "places": turn.places}
    if turn.report:
        answer["report"] = turn.report
    if turn.pending:
        answer["pending"] = pending_box.dumps([user_id, chat_id, question, new, asdict(turn.pending)])
    elif user_id:
        try:
            answer["saved"] = db.save_turn(user_id, chat_id, question, turn.text, turn.places, bool(turn.report), new)
        except db.Error:
            log.exception("could not save the turn")
            answer["saved"] = False
    return {"done": answer}


def _stream(run: Callable[..., agent.Turn], user_id: str | None, chat_id: str, question: str, new: bool) -> StreamingResponse:
    """Runs a turn and sends one line of JSON per event: {"tool"}, {"text"} so far, then {"done"} or {"error"}."""
    events: SimpleQueue = SimpleQueue()

    def work() -> None:
        try:
            turn = run(on_tool=lambda name: events.put({"tool": name}), on_text=lambda text: events.put({"text": text}))
            events.put(_finished(turn, user_id, chat_id, question, new))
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
    if len(c.model_dump_json()) > 60_000:  # about three times a long contract; more would only cost money
        raise ValueError("The contract is too large")
    return c


PageContract = Annotated[Contract, AfterValidator(_not_huge)]  # it comes from the page, so anyone can change it


class Question(BaseModel):
    chat_id: UUID
    text: str = Field(min_length=1, max_length=4000)
    interaction_id: str | None = Field(None, max_length=2000)  # from the previous answer, so the agent remembers the chat
    contract: PageContract | None = None  # from /api/contract: the page keeps it, the server doesn't


@app.post("/api/chat", dependencies=[Depends(_count_question)])
def chat(q: Question, user_id: Visitor, name: Name) -> StreamingResponse:
    interaction_id, tokens = _open_chat(q.interaction_id)
    if tokens > agent.MAX_CHAT_TOKENS:
        if not user_id:
            raise HTTPException(429, "This chat has become too long. Please start a new one.")
        interaction_id = None  # go on with only the last messages, as in a reopened chat
    history = []
    if user_id and not interaction_id:  # a reopened chat: the model gets the earlier messages as text
        try:
            history = db.load_chat(user_id, str(q.chat_id))
        except db.Error:  # the chat still works, just without memory
            log.exception("could not load the history")

    def run(**callbacks) -> agent.Turn:
        return agent.handle(q.text, interaction_id, history=history, user_id=user_id, session_id=str(q.chat_id),
                            contract=q.contract, name=name, **callbacks)

    return _stream(run, user_id, str(q.chat_id), q.text, new=not q.interaction_id and not history)


class Decision(BaseModel):
    pending: str
    approved: bool
    contract: PageContract | None = None


@app.post("/api/confirm", dependencies=[Depends(_count_question)])
def confirm(d: Decision, user_id: User, name: Name) -> StreamingResponse:
    """The user's yes or no to a question from the agent."""
    try:
        asked_user, chat_id, question, new, data = pending_box.loads(d.pending)
    except BadSignature:
        raise HTTPException(400, "Unknown question")
    if asked_user != user_id:
        raise HTTPException(400, "Unknown question")
    pending = agent.Pending(**data | {"calls": [llm.ToolCall(**call) for call in data["calls"]]})

    def run(**callbacks) -> agent.Turn:
        return agent.confirm(pending, d.approved, user_id, contract=d.contract, session_id=chat_id, name=name, **callbacks)

    return _stream(run, user_id, chat_id, question, new)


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
    if db.delete_chat(user_id, str(chat_id)):
        tracing.forget_chats([str(chat_id)])


# The user's own data


@app.get("/api/account")
def download_data(user_id: User) -> JSONResponse:
    return JSONResponse(jsonable_encoder({"google_id": user_id} | db.export_user(user_id)),
                        headers={"Content-Disposition": 'attachment; filename="know-your-corner-data.json"', "Cache-Control": "no-store"})


@app.delete("/api/account", status_code=204)
def delete_data(request: Request, user_id: User) -> None:
    """Deletes everything saved for this user, and logs them out."""
    tracing.forget_chats(db.delete_user(user_id))
    request.session.clear()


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

class Files(StaticFiles):
    """Files the browser may keep for some days without asking again."""

    def __init__(self, directory: Path, days: int) -> None:
        super().__init__(directory=directory)
        self.keep = f"public, max-age={days * 24 * 60 * 60}"

    def file_response(self, *args, **kwargs) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = self.keep
        return response

    async def get_response(self, path: str, scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except NotFound as e:
            # a wrong address gets the page, which shows the homepage. A missing file or API call stays an error
            if e.status_code != 404 or "." in path or path.startswith("api/"):
                raise
            return page(404)


def page(status: int = 200) -> FileResponse:
    # no-cache: the browser asks for the newest page each time, because it names the newest scripts
    return FileResponse(PAGE / "index.html", status, headers={"Cache-Control": "no-cache"})


if PAGE.is_dir():
    for path in ("/", "/chat", "/chat/{chat_id}", "/privacy", "/terms"):
        app.add_api_route(path, lambda: page(), response_class=FileResponse)

    app.mount("/assets", GZipMiddleware(Files(PAGE / "assets", days=365)))  # their names change with their content
    app.mount("/", Files(PAGE, days=7))
