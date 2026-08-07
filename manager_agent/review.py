"""The review-gated send path — the single choke point for outbound messages.

`send` is the *only* way a reply leaves the system, and it refuses to act
unless the item has been explicitly approved by a human. It also runs the
outbound-content guards immediately before delivery. There is deliberately no
auto-send code path anywhere in the agent.
"""

from __future__ import annotations

from manager_agent import guards
from manager_agent.adapters.base import SourceAdapter
from manager_agent.models import Item, ItemState, now_ms
from manager_agent.store import TrackingStore


class ReviewRequired(RuntimeError):
    """Raised when a send is attempted on an item that is not approved."""


def send(
    store: TrackingStore,
    adapter: SourceAdapter,
    fingerprint: str,
    *,
    dry_run: bool = False,
) -> str:
    item = store.get(fingerprint)
    if item is None:
        raise KeyError(fingerprint)

    if not item.is_approved():
        raise ReviewRequired(
            f"{fingerprint} is in state {item.state.value}; a human must approve "
            "the draft before it can be sent"
        )
    if not item.draft.strip():
        raise ReviewRequired(f"{fingerprint} has no draft to send")

    guards.assert_clean(item.draft)

    if dry_run:
        return f"dry-run: would send to {item.source} ({item.url})"

    receipt = adapter.send(item)
    store.transition(fingerprint, ItemState.SENT)
    sent = store.get(fingerprint)
    assert sent is not None
    sent.sent_at_ms = now_ms()
    store.put(sent)
    return receipt
