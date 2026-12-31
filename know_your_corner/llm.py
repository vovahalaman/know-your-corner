"""AI access: the only module that imports the Gemini SDK."""

import base64
import json
import threading
import time
from collections.abc import Callable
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
    tokens: int = 0  # the whole chat so far, which Gemini reads (and bills) again with every call


PRIVATE_TOOLS = {"analyse_contract", "get_contract_clauses"}  # their results describe the user's own contract: kept out of Langfuse

# Without a limit a stuck request waits forever. In seconds; long contracts have taken two minutes.
ANSWER_TIMEOUT, CONTRACT_TIMEOUT = 60, 150


class Busy(RuntimeError):
    """Gemini failed before any of the answer was shown, usually because it is overloaded."""


_lock = threading.Lock()
_shared: genai.Client | None = None


def _client() -> genai.Client:
    # One client for all threads. @cache is not thread-safe: parallel first calls each built a
    # client, and the extras were garbage-collected mid-request, closing their connection.
    global _shared
    with _lock:
        if _shared is None:
            if config.USE_VERTEXAI:
                if not config.GOOGLE_CLOUD_PROJECT:
                    raise RuntimeError("GOOGLE_CLOUD_PROJECT is not set. Add it to .env, or turn off GOOGLE_GENAI_USE_VERTEXAI.")
                _shared = genai.Client(vertexai=True, project=config.GOOGLE_CLOUD_PROJECT,
                                       location=config.GOOGLE_CLOUD_LOCATION)
            else:
                if not config.GOOGLE_API_KEY:
                    raise RuntimeError("GOOGLE_API_KEY is not set. Copy .env.example to .env and add your key.")
                # vertexai=False: the SDK would otherwise switch on its own when GOOGLE_GENAI_USE_VERTEXAI is set
                _shared = genai.Client(vertexai=False, api_key=config.GOOGLE_API_KEY)
        return _shared


def read_pdf(
        pdf: bytes,
        system_instruction: str,
        schema: dict[str, Any],
) -> str:
    with tracing.langfuse.start_as_current_observation(
        as_type="generation",
        name="read_contract",
        model=config.MODEL,
        # no input since we don't want to store sensitive data from the pdf in langfuse
        metadata={"pdf_kb": len(pdf) // 1024},
    ) as generation:
        interaction = _client().interactions.create(
            model=config.MODEL,
            system_instruction=system_instruction,
            input=[
                {"type": "document", "mime_type": "application/pdf", "data": base64.b64encode(pdf).decode()},
                {"type": "text", "text": "Extract the contract's details."},
            ],
            response_format={"type": "text", "mime_type": "application/json", "schema": schema},
            generation_config={"thinking_level": "medium"},  # without it, risky clauses of a long contract are missed
            store=False,
            timeout=CONTRACT_TIMEOUT,
        )
        # no output either: the answer comes from the contract
        generation.update(
            usage_details=_usage(interaction.usage),
            metadata={"status": interaction.status},
            level=None if interaction.status == "completed" else "WARNING",
        )
        return interaction.output_text or ""


def send(*args, **kwargs) -> ModelReply:
    """Like _send(), with one more try if Gemini is busy."""
    try:
        return _send(*args, **kwargs)
    except Busy:
        time.sleep(1)
        return _send(*args, **kwargs)


def _send(
    input: str | list[dict[str, Any]],
    system_instruction: str,
    tools: list[dict[str, Any]],
    previous_interaction_id: str | None,
    on_text: Callable[[str], None] | None = None,
    about_name: str = "",
) -> ModelReply:
    """on_text: called with the reply's text so far, each time a piece of it arrives.

    about_name: added to system_instruction, but kept out of Langfuse.
    """
    with tracing.langfuse.start_as_current_observation(
        as_type="generation",
        name="generate-reply",
        model=config.MODEL,
        input=[{"role": "system", "content": system_instruction}, *_as_messages(input)],
        metadata={"previous_interaction_id": previous_interaction_id, "tools": [t.get("name") for t in tools]},
    ) as generation:
        stream = _client().interactions.create(
            model=config.MODEL,
            input=input,
            system_instruction=system_instruction + about_name,
            tools=tools,
            previous_interaction_id=previous_interaction_id,
            stream=True,
            timeout=ANSWER_TIMEOUT,
        )
        # The final event has no steps, so the text and tool calls are collected from the pieces.
        interaction_id, status, usage, text, thoughts = "", None, None, "", []
        calls: dict[int, dict[str, Any]] = {}  # step index -> id, name, arguments, argument pieces
        for event in stream:
            kind = getattr(event, "event_type", None)
            if kind == "interaction.created":
                interaction_id = event.interaction.id
            elif kind == "interaction.completed":
                interaction_id, status, usage = event.interaction.id, event.interaction.status, event.interaction.usage
            elif kind == "error":
                raise (RuntimeError if text else Busy)(f"model stream failed: {event.error}")
            elif kind == "step.start" and event.step.type == "function_call":
                calls[event.index] = {"id": event.step.id, "name": event.step.name,
                                      "arguments": event.step.arguments or {}, "pieces": []}
            elif kind == "step.delta":
                delta = event.delta
                if delta.type == "text":
                    text += delta.text
                    if on_text:
                        on_text(text)
                elif delta.type == "arguments_delta" and event.index in calls:
                    calls[event.index]["pieces"].append(delta.arguments or "")
                elif delta.type == "thought_summary" and getattr(delta.content, "text", None):
                    thoughts.append(delta.content.text)
        reply = ModelReply(
            interaction_id=interaction_id,
            status=status or "incomplete",
            text=text,
            calls=[ToolCall(c["id"], c["name"], json.loads("".join(c["pieces"])) if c["pieces"] else c["arguments"])
                   for c in calls.values()],
            tokens=(usage and usage.total_tokens) or 0,
        )
        calls = reply.calls
        output: dict[str, Any] = {
            "role": "assistant",
            "content": reply.text,
            "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.arguments)}}
                for c in calls
            ],
        }
        # Thought summaries only arrive if the model returns them; keep them next to the decision they explain.
        if thoughts:
            output["thoughts"] = thoughts
        generation.update(
            output=output,
            usage_details=_usage(usage),
            metadata={"interaction_id": reply.interaction_id, "status": reply.status},
            # requires_action is a normal tool-call round, not a problem.
            level=None if reply.status in ("completed", "requires_action") else "WARNING",
        )
        return reply


def _as_messages(input: str | list[dict[str, Any]]) -> list[dict[str, Any]]:
    # OpenAI chat format, so Langfuse renders role-labeled messages and links tool calls to results.
    if isinstance(input, str):
        return [{"role": "user", "content": input}]
    return [{"role": "tool", "tool_call_id": r["call_id"], "name": r["name"],
             "content": "[not logged]" if r["name"] in PRIVATE_TOOLS and not r["is_error"] else r["result"]} for r in input]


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
