"""Langfuse tracing: one trace per user message (issue #3). The only module that imports Langfuse.

Without LANGFUSE_* keys in .env the client is disabled and tracing is a no-op.
"""

from know_your_corner import config  # noqa: F401  loads .env before Langfuse reads its keys

from langfuse import get_client, observe, propagate_attributes  # noqa: E402

langfuse = get_client()

__all__ = ["langfuse", "observe", "propagate_attributes"]
