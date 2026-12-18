"""The agent: one user message in, one answer out (issue #9).

The interface calls only handle(); it never talks to the model directly.
"""

import json
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from know_your_corner import db, llm, prompts, tools, tracing
from know_your_corner.schemas import Contract

log = logging.getLogger(__name__)

MAX_ROUNDS = 8

OnTool = Callable[[str], None] | None  # called with a tool's name just before it runs
OnText = Callable[[str], None] | None  # called with the answer's text so far, as it arrives

FALLBACK = "Sorry, I couldn't answer that just now. Please try again in a moment."
TOO_MANY_ROUNDS = "I couldn't finish that one. Could you ask a narrower question, for example about one neighborhood?"


@dataclass(frozen=True)
class Pending:
    """A turn paused until the user says yes or no. Pass it to confirm()."""

    interaction_id: str
    previous_interaction_id: str | None
    results: list[dict[str, Any]]  # tools of the same round that already ran
    calls: list[llm.ToolCall]  # tools waiting for the answer


@dataclass(frozen=True)
class Turn:
    text: str
    interaction_id: str | None
    ok: bool
    pending: Pending | None = None  # set: text is a yes/no question, nothing has been deleted yet


def _function_result(call: llm.ToolCall, result: dict[str, Any]) -> dict[str, Any]:
    is_error = "error" in result
    log.info("tool %s(%s) -> %s", call.name, call.arguments, "error" if is_error else "ok")
    return {
        "type": "function_result",
        "call_id": call.id,
        "name": call.name,
        "result": json.dumps(result, ensure_ascii=False),
        "is_error": is_error,
    }


@tracing.observe(name="chat-turn", as_type="agent", capture_input=False, capture_output=False)
def handle(
    user_text: str,
    previous_interaction_id: str | None,
    history: Sequence[dict[str, str]] = (),
    user_id: str | None = None,
    session_id: str | None = None,
    contract: Contract | None = None,
    on_tool: OnTool = None,
    on_text: OnText = None,
) -> Turn:
    """history: earlier messages the model doesn't have, for a chat reopened without an interaction id.

    user_id: the logged-in user, or None for a guest. It never reaches the model.
    session_id: groups a conversation's turns in Langfuse. It never reaches the model.
    contract: what Gemini read from the contract the user attached; analyse_contract checks it. Not sent to Langfuse.
    """
    with tracing.propagate_attributes(session_id=session_id, trace_name="chat-turn"):
        turn = _run(prompts.wrap_message(user_text, history), previous_interaction_id, previous_interaction_id, user_id,
                    contract, on_tool, on_text)
    tracing.langfuse.update_current_span(
        input=user_text,
        output=turn.text,
        metadata={"ok": turn.ok, "interaction_id": turn.interaction_id},
        level=None if turn.ok else "WARNING",
    )
    return turn


def confirm(
    pending: Pending, approved: bool, user_id: str | None, contract: Contract | None = None,
    on_tool: OnTool = None, on_text: OnText = None,
) -> Turn:
    """Continue a paused turn after the user answered yes or no."""
    declined = {"declined": "The user said no. Nothing was changed."}
    results = pending.results + [
        _function_result(c, tools.run_tool(c.name, c.arguments, user_id, confirmed=True) if approved else declined)
        for c in pending.calls
    ]
    return _run(results, pending.interaction_id, pending.previous_interaction_id, user_id, contract, on_tool, on_text)


def _profile(user_id: str | None) -> dict[str, Any] | None:
    if user_id is None:
        return None
    try:
        return db.get_profile(user_id)
    except db.Error:  # the chat still works, just without memory
        log.exception("could not load the profile")
        return {}


def _run(
    input: str | list[dict[str, Any]],
    interaction_id: str | None,
    previous_interaction_id: str | None,  # where the conversation goes back to if this turn fails
    user_id: str | None,
    contract: Contract | None = None,
    on_tool: OnTool = None,
    on_text: OnText = None,
) -> Turn:
    system_instruction = prompts.system_instruction(_profile(user_id))
    for _ in range(MAX_ROUNDS):
        try:
            reply = llm.send(
                input=input,
                system_instruction=system_instruction,
                tools=tools.declarations(user_id),
                previous_interaction_id=interaction_id,
                on_text=on_text,
            )
        except Exception:
            log.exception("model request failed")
            return Turn(FALLBACK, previous_interaction_id, ok=False)

        if reply.calls:
            input, waiting, questions = [], [], []
            for call in reply.calls:
                if on_tool:
                    on_tool(call.name)
                with tracing.langfuse.start_as_current_observation(as_type="tool", name=call.name, input=call.arguments) as obs:
                    result = tools.run_tool(call.name, call.arguments, user_id, contract=contract)
                    logged = "[not logged]" if call.name in llm.PRIVATE_TOOLS and "error" not in result else result
                    obs.update(output=logged, metadata={"call_id": call.id}, level="WARNING" if "error" in result else None)
                if "needs_confirmation" in result:
                    waiting.append(call)
                    questions.append(result["needs_confirmation"])
                else:
                    input.append(_function_result(call, result))
            interaction_id = reply.interaction_id
            if waiting:
                pending = Pending(interaction_id, previous_interaction_id, input, waiting)
                return Turn(" ".join(questions), previous_interaction_id, ok=True, pending=pending)
            continue

        if reply.status != "completed" or not reply.text.strip():
            log.warning("unusable reply: status=%s, text length=%d", reply.status, len(reply.text))
            return Turn(FALLBACK, previous_interaction_id, ok=False)

        return Turn(reply.text, reply.interaction_id, ok=True)

    log.warning("stopped after %d rounds", MAX_ROUNDS)
    return Turn(TOO_MANY_ROUNDS, previous_interaction_id, ok=False)
