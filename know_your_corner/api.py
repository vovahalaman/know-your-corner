"""HTTP API: lets the React page talk to the agent.

Run: uv run uvicorn know_your_corner.api:app --reload --reload-dir know_your_corner
"""

import json
import logging
import secrets
from collections.abc import Callable, Iterator
from queue import SimpleQueue
from threading import Thread
from uuid import UUID

from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware

from know_your_corner import agent, config

log = logging.getLogger(__name__)
app = FastAPI(title="Know Your Corner")

LOGIN = all((config.GOOGLE_CLIENT_ID, config.GOOGLE_CLIENT_SECRET, config.SESSION_SECRET))
# The cookie is signed: a visitor can read it but not change it. So it holds only the user's id and name.
# shortcut: the cookie also travels over plain http, set https_only=True before this goes online
app.add_middleware(SessionMiddleware, secret_key=config.SESSION_SECRET or secrets.token_hex(), same_site="lax")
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


def _events(run: Callable[..., agent.Turn]) -> Iterator[str]:
    """Runs a turn and yields one line of JSON per event: {"tool"}, {"text"} so far, then {"done"} or {"error"}."""
    events: SimpleQueue = SimpleQueue()

    def work() -> None:
        try:
            turn = run(on_tool=lambda name: events.put({"tool": name}), on_text=lambda text: events.put({"text": text}))
            answer = {"text": turn.text, "interaction_id": turn.interaction_id, "places": turn.places}
            events.put({"done": answer} if turn.ok else {"error": turn.text})
        except Exception:
            log.exception("turn failed")
            events.put({"error": agent.FALLBACK})
        finally:
            events.put(None)

    Thread(target=work).start()  # its own thread, so a closed browser tab doesn't stop the turn halfway
    for event in iter(events.get, None):
        yield json.dumps(event, ensure_ascii=False) + "\n"


class Question(BaseModel):
    chat_id: UUID
    text: str = Field(min_length=1, max_length=4000)
    interaction_id: str | None = None  # from the previous answer, so the agent remembers the chat


# shortcut: the agent treats everyone as a guest until chats are saved, and there is no limit on questions, add a limit before this goes online
@app.post("/api/chat")
def chat(q: Question) -> StreamingResponse:
    def run(**callbacks) -> agent.Turn:
        return agent.handle(q.text, q.interaction_id, session_id=str(q.chat_id), **callbacks)

    return StreamingResponse(_events(run), media_type="application/x-ndjson")
