"""HTTP API: lets the React page talk to the agent.

Run: uv run uvicorn know_your_corner.api:app --reload --reload-dir know_your_corner
"""

import json
import logging
from collections.abc import Callable, Iterator
from queue import SimpleQueue
from threading import Thread
from uuid import UUID

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from know_your_corner import agent

log = logging.getLogger(__name__)
app = FastAPI(title="Know Your Corner")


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


# shortcut: everyone is a guest and there is no limit on questions, add a limit before this goes online
@app.post("/api/chat")
def chat(q: Question) -> StreamingResponse:
    def run(**callbacks) -> agent.Turn:
        return agent.handle(q.text, q.interaction_id, session_id=str(q.chat_id), **callbacks)

    return StreamingResponse(_events(run), media_type="application/x-ndjson")
