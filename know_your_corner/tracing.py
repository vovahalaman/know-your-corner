"""Langfuse tracing: one trace per user message (issue #3). The only module that imports Langfuse.

Without LANGFUSE_* keys in .env the client is disabled and tracing is a no-op.
"""

import json
import logging
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from itertools import batched

from know_your_corner import config  # loads .env before Langfuse reads its keys

from langfuse import get_client, observe, propagate_attributes  # noqa: E402

log = logging.getLogger(__name__)
langfuse = get_client()

KEEP_DAYS = 14  # The privacy page promises this: change both


def _forget(**which) -> None:
    """Deletes the traces of the online app that match. On a developer's machine nothing is deleted."""
    if not config.ONLINE:
        return
    try:
        api, traces, cursor = langfuse.api, set(), None
        while True:
            page = api.observations.get_many(environment="production", limit=1000, fields="core", cursor=cursor, **which)
            traces |= {o.trace_id for o in page.data}
            cursor = page.meta.cursor
            if not cursor:
                break
        for some in batched(traces, 100):
            api.trace.delete_multiple(trace_ids=some)
    except Exception:  # forget_old() deletes them later
        log.exception("could not delete traces")


def forget_chats(chat_ids: Sequence[str]) -> None:
    for some in batched(chat_ids, 100):
        _forget(filter=json.dumps([{"type": "stringOptions", "column": "sessionId", "operator": "any of", "value": some}]))


def forget_old() -> None:
    # shortcut: runs with the first question of a day, and Langfuse's free plan hides records after 30 days. Without
    # visitors for more than two weeks some stay there: then use Langfuse's own retention setting (paid plan).
    _forget(to_start_time=datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS))


__all__ = ["forget_chats", "forget_old", "langfuse", "observe", "propagate_attributes"]
