"""AI access: the only module that imports the Gemini SDK."""

import json
import threading
from dataclasses import dataclass
from typing import Any

from google import genai

from know_your_corner import config, tracing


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
    with tracing.langfuse.start_as_current_observation(
        as_type="generation",
        name="generate-reply",
        model=config.MODEL,
        input=[{"role": "system", "content": system_instruction}, *_as_messages(input)],
        metadata={"previous_interaction_id": previous_interaction_id, "tools": [t.get("name") for t in tools]},
    ) as generation:
        interaction = _client().interactions.create(
            model=config.MODEL,
            input=input,
            system_instruction=system_instruction,
            tools=tools,
            previous_interaction_id=previous_interaction_id,
        )
        steps = interaction.steps or []
        calls = [ToolCall(id=s.id, name=s.name, arguments=s.arguments or {}) for s in steps if s.type == "function_call"]
        reply = ModelReply(
            interaction_id=interaction.id,
            status=interaction.status,
            text=interaction.output_text or "",
            calls=calls,
        )
        output: dict[str, Any] = {
            "role": "assistant",
            "content": reply.text,
            "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.arguments)}}
                for c in calls
            ],
        }
        # Thought summaries only arrive if the model returns them; keep them next to the decision they explain.
        thoughts = [t.text for s in steps if s.type == "thought" for t in s.summary or [] if getattr(t, "text", None)]
        if thoughts:
            output["thoughts"] = thoughts
        generation.update(
            output=output,
            usage_details=_usage(interaction.usage),
            metadata={"interaction_id": reply.interaction_id, "status": reply.status},
            # requires_action is a normal tool-call round, not a problem.
            level=None if reply.status in ("completed", "requires_action") else "WARNING",
        )
        return reply


def _as_messages(input: str | list[dict[str, Any]]) -> list[dict[str, Any]]:
    # OpenAI chat format, so Langfuse renders role-labeled messages and links tool calls to results.
    if isinstance(input, str):
        return [{"role": "user", "content": input}]
    return [{"role": "tool", "tool_call_id": r["call_id"], "name": r["name"], "content": r["result"]} for r in input]


def _usage(usage: Any) -> dict[str, int]:
    if usage is None:
        return {}
    fields = {
        "input": usage.total_input_tokens,
        "output": usage.total_output_tokens,
        "output_reasoning": usage.total_thought_tokens,
        "input_cached_tokens": usage.total_cached_tokens,
        "total": usage.total_tokens,
    }
    return {k: v for k, v in fields.items() if v is not None}
