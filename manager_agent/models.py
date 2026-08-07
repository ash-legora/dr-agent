"""Core domain types: tracked items and their lifecycle state machine.

An item is anything a manager may need to respond to or acknowledge: a Slack
mention, an email, a GitHub issue/PR/review/comment, a Linear ticket, etc.
Every item is tracked through a fixed lifecycle and no outbound reply may be
sent until it has been explicitly approved by a human.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field, asdict
from enum import Enum


class ItemState(str, Enum):
    NEW = "new"
    NEEDS_RESPONSE = "needs-response"
    DRAFTED = "drafted"
    AWAITING_REVIEW = "awaiting-review"
    APPROVED = "approved"
    SENT = "sent"
    DONE = "done"
    SNOOZED = "snoozed"


# Allowed forward transitions. Any transition not listed here is rejected by the
# store, which keeps the lifecycle auditable and prevents an unapproved draft
# from ever reaching SENT.
ALLOWED_TRANSITIONS: dict[ItemState, set[ItemState]] = {
    ItemState.NEW: {ItemState.NEEDS_RESPONSE, ItemState.DONE, ItemState.SNOOZED},
    ItemState.NEEDS_RESPONSE: {ItemState.DRAFTED, ItemState.DONE, ItemState.SNOOZED},
    ItemState.DRAFTED: {
        ItemState.AWAITING_REVIEW,
        ItemState.NEEDS_RESPONSE,
        ItemState.SNOOZED,
        ItemState.DONE,
    },
    ItemState.AWAITING_REVIEW: {
        ItemState.APPROVED,
        ItemState.DRAFTED,
        ItemState.NEEDS_RESPONSE,
        ItemState.SNOOZED,
    },
    ItemState.APPROVED: {ItemState.SENT, ItemState.DRAFTED, ItemState.NEEDS_RESPONSE},
    ItemState.SENT: {ItemState.DONE},
    ItemState.DONE: set(),
    ItemState.SNOOZED: {
        ItemState.NEEDS_RESPONSE,
        ItemState.NEW,
        ItemState.DONE,
    },
}

# States from which an item is considered resolved and should not resurface.
TERMINAL_STATES: frozenset[ItemState] = frozenset({ItemState.DONE})


def can_transition(current: ItemState, target: ItemState) -> bool:
    return target in ALLOWED_TRANSITIONS.get(current, set())


def now_ms() -> int:
    return int(time.time() * 1000)


@dataclass
class Item:
    fingerprint: str
    source: str
    external_id: str
    kind: str
    title: str
    author: str
    url: str
    content_hash: str
    state: ItemState = ItemState.NEW
    body: str = ""
    draft: str = ""
    approved_by: str = ""
    approved_at_ms: int = 0
    sent_at_ms: int = 0
    snooze_until_ms: int = 0
    created_at_ms: int = field(default_factory=now_ms)
    updated_at_ms: int = field(default_factory=now_ms)
    last_seen_ms: int = field(default_factory=now_ms)

    def to_row(self) -> dict:
        row = asdict(self)
        row["state"] = self.state.value
        return row

    @classmethod
    def from_row(cls, row: dict) -> "Item":
        data = dict(row)
        data["state"] = ItemState(data["state"])
        return cls(**data)

    def is_approved(self) -> bool:
        return self.state == ItemState.APPROVED and bool(self.approved_by)
