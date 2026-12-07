"""AI access: the only module that imports the Gemini SDK."""

import threading
from dataclasses import dataclass
from typing import Any

from google import genai

from know_your_corner import config


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ModelReply:
    interaction_id: str
    status: str
    text: str
    calls: list[ToolCall]


_lock = threading.Lock()
_shared: genai.Client | None = None


def _client() -> genai.Client:
    # One client for all threads. @cache is not thread-safe: parallel first calls each built a
    # client, and the extras were garbage-collected mid-request, closing their connection.
    global _shared
    with _lock:
        if _shared is None:
            if not config.GOOGLE_API_KEY:
                raise RuntimeError("GOOGLE_API_KEY is not set. Copy .env.example to .env and add your key.")
            _shared = genai.Client(api_key=config.GOOGLE_API_KEY)
        return _shared


def send(
    input: str | list[dict[str, Any]],
    system_instruction: str,
    tools: list[dict[str, Any]],
    previous_interaction_id: str | None,
) -> ModelReply:
    interaction = _client().interactions.create(
        model=config.MODEL,
        input=input,
        system_instruction=system_instruction,
        tools=tools,
        previous_interaction_id=previous_interaction_id,
    )
    calls = [
        ToolCall(id=s.id, name=s.name, arguments=s.arguments or {})
        for s in interaction.steps or []
        if s.type == "function_call"
    ]
    return ModelReply(
        interaction_id=interaction.id,
        status=interaction.status,
        text=interaction.output_text or "",
        calls=calls,
    )
