"""The agent: one user message in, one answer out (issue #9).

The interface calls only handle(); it never talks to the model directly.
"""

import json
import logging
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from know_your_corner import db, llm, prompts, store, tools, tracing
from know_your_corner.contract import card
from know_your_corner.schemas import Contract

log = logging.getLogger(__name__)

MAX_ROUNDS = 8
# The longest real chat had 17 questions and 22,000 tokens. Longer ones start over (api.py); one turn may use twice this.
MAX_CHAT_TOKENS = 40_000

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
    places: tuple[dict[str, Any], ...] = ()  # pins for a map: {"name", "lat", "lon", "kind": "neighborhood" | "campus"}
    report: dict[str, Any] | None = None  # the contract was checked: contract.card(), shown under the answer. Not sent to Langfuse
    tokens: int = 0  # length of the chat with this turn


MAX_PLACES = 5


def _places(text: str, campus: str | None = None) -> tuple[dict[str, Any], ...]:
    """The neighborhoods the reply recommends: the prompt makes it write each one as **Name** · rent · minutes."""
    pins, seen = [], set()
    for bold in re.findall(r"\*\*(.+?)\*\*", text):
        n = store.find_neighborhood(bold.split("·")[0].strip())
        if n and n.lat is not None and n.lon is not None and n.id not in seen:
            seen.add(n.id)
            pins.append({"name": n.name, "lat": n.lat, "lon": n.lon, "kind": "neighborhood"})
    pins = pins[:MAX_PLACES]
    c = next((c for c in store.campuses() if c.name == campus), None) if pins and campus else None
    if c and c.lat is not None and c.lon is not None:
        pins.append({"name": c.name, "lat": c.lat, "lon": c.lon, "kind": "campus"})
    return tuple(pins)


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
    name: str | None = None,
) -> Turn:
    """history: earlier messages the model doesn't have, for a chat reopened without an interaction id.

    user_id: the logged-in user, or None for a guest. It never reaches the model.
    session_id: groups a conversation's turns in Langfuse. It never reaches the model.
    contract: what Gemini read from the contract the user attached; analyse_contract checks it. Not sent to Langfuse.
    name: the logged-in user's name. The model gets the first word of it.
    """
    with tracing.propagate_attributes(session_id=session_id, trace_name="chat-turn"):
        turn = _run(prompts.wrap_message(user_text, history), previous_interaction_id, previous_interaction_id, user_id,
                    contract, on_tool, on_text, name)
    tracing.langfuse.update_current_span(
        input=user_text,
        output=turn.text,
        metadata={"ok": turn.ok, "interaction_id": turn.interaction_id},
        level=None if turn.ok else "WARNING",
    )
    return turn


@tracing.observe(name="confirm-turn", as_type="agent", capture_input=False, capture_output=False)
def confirm(
    pending: Pending, approved: bool, user_id: str | None, contract: Contract | None = None,
    on_tool: OnTool = None, on_text: OnText = None, session_id: str | None = None, name: str | None = None,
) -> Turn:
    """Continue a paused turn after the user answered yes or no."""
    declined = {"declined": "The user said no. Nothing was changed."}
    results = pending.results + [
        _function_result(c, tools.run_tool(c.name, c.arguments, user_id, confirmed=True) if approved else declined)
        for c in pending.calls
    ]
    with tracing.propagate_attributes(session_id=session_id, trace_name="confirm-turn"):
        return _run(results, pending.interaction_id, pending.previous_interaction_id, user_id, contract, on_tool, on_text, name)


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
    name: str | None = None,
) -> Turn:
    profile = _profile(user_id)
    system_instruction = prompts.system_instruction(profile)
    # pinned on the map: the saved campus, unless a tool names another this turn; saved as "Name (Institution)"
    saved = (profile or {}).get("campus")
    campus = next((c.name for c in store.campuses() if saved == f"{c.name} ({c.institution})"), None)
    report = None
    for _ in range(MAX_ROUNDS):
        try:
            reply = llm.send(
                input=input,
                system_instruction=system_instruction,
                tools=tools.declarations(user_id),
                previous_interaction_id=interaction_id,
                on_text=on_text,
                about_name=prompts.about_name(name),
            )
        except Exception:
            log.exception("model request failed")
            return Turn(FALLBACK, previous_interaction_id, ok=False)

        if reply.calls and reply.tokens > 2 * MAX_CHAT_TOKENS:
            log.warning("stopped at %d tokens", reply.tokens)
            return Turn(TOO_MANY_ROUNDS, previous_interaction_id, ok=False)

        if reply.calls:
            input, waiting, questions = [], [], []
            for call in reply.calls:
                if on_tool:
                    on_tool(call.name)
                with tracing.langfuse.start_as_current_observation(as_type="tool", name=call.name, input=call.arguments) as obs:
                    result = tools.run_tool(call.name, call.arguments, user_id, contract=contract)
                    logged = "[not logged]" if call.name in llm.PRIVATE_TOOLS and "error" not in result else result
                    obs.update(output=logged, metadata={"call_id": call.id}, level="WARNING" if "error" in result else None)
                if call.name == "analyse_contract" and "error" not in result:
                    report = card(contract)
                if isinstance(result.get("campus"), str):
                    campus = result["campus"]
                if "needs_confirmation" in result:
                    waiting.append(call)
                    questions.append(result["needs_confirmation"])
                else:
                    input.append(_function_result(call, result))
            interaction_id = reply.interaction_id
            if waiting:
                pending = Pending(interaction_id, previous_interaction_id, input, waiting)
                return Turn(" ".join(questions), previous_interaction_id, ok=True, pending=pending, tokens=reply.tokens)
            continue

        if reply.status != "completed" or not reply.text.strip():
            log.warning("unusable reply: status=%s, text length=%d", reply.status, len(reply.text))
            return Turn(FALLBACK, previous_interaction_id, ok=False)

        return Turn(reply.text, reply.interaction_id, ok=True, places=_places(reply.text, campus), report=report,
                    tokens=reply.tokens)

    log.warning("stopped after %d rounds", MAX_ROUNDS)
    return Turn(TOO_MANY_ROUNDS, previous_interaction_id, ok=False)
