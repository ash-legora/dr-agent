"""Persistence for tracked items, behind a swappable interface.

`TrackingStore` is the contract the rest of the agent depends on. Two
file-backed implementations ship so the agent works out of the box with no
infrastructure: `SqliteStore` (default) and `JsonStore`. A PostgreSQL-backed
store can be added later by implementing the same interface — nothing else in
the codebase needs to change.
"""

from __future__ import annotations

import json
import sqlite3
from abc import ABC, abstractmethod
from pathlib import Path

from manager_agent.models import (
    Item,
    ItemState,
    TERMINAL_STATES,
    can_transition,
    now_ms,
)


class TransitionError(RuntimeError):
    """Raised when a state change is not permitted by the lifecycle."""


class TrackingStore(ABC):
    @abstractmethod
    def get(self, fingerprint: str) -> Item | None: ...

    @abstractmethod
    def put(self, item: Item) -> None: ...

    @abstractmethod
    def list(self, state: ItemState | None = None) -> list[Item]: ...

    def upsert_observed(self, observed: Item) -> tuple[Item, bool]:
        """Insert a freshly observed item, or fold it into the existing record.

        Returns `(item, is_new)`. Dedup key is the fingerprint. An already
        tracked item is never duplicated: we only bump `last_seen_ms`, and we
        re-open a resolved item solely when its content hash has changed
        (genuine new activity), never merely because it was seen again.
        """
        existing = self.get(observed.fingerprint)
        if existing is None:
            self.put(observed)
            return observed, True

        existing.last_seen_ms = now_ms()
        has_new_activity = existing.content_hash != observed.content_hash
        if has_new_activity:
            existing.content_hash = observed.content_hash
            existing.title = observed.title
            existing.body = observed.body
            existing.url = observed.url
            if existing.state in TERMINAL_STATES:
                existing.state = ItemState.NEEDS_RESPONSE
                existing.draft = ""
                existing.approved_by = ""
                existing.approved_at_ms = 0
            existing.updated_at_ms = now_ms()
        self.put(existing)
        return existing, False

    def transition(self, fingerprint: str, target: ItemState) -> Item:
        item = self._require(fingerprint)
        if item.state == target:
            return item
        if not can_transition(item.state, target):
            raise TransitionError(
                f"illegal transition {item.state.value} -> {target.value} "
                f"for {fingerprint}"
            )
        item.state = target
        item.updated_at_ms = now_ms()
        self.put(item)
        return item

    def attach_draft(self, fingerprint: str, draft: str) -> Item:
        item = self._require(fingerprint)
        item.draft = draft
        item.updated_at_ms = now_ms()
        self.put(item)
        if item.state in (ItemState.NEW, ItemState.NEEDS_RESPONSE):
            self.transition(fingerprint, ItemState.DRAFTED)
        return self._require(fingerprint)

    def approve(self, fingerprint: str, approver: str) -> Item:
        item = self._require(fingerprint)
        if not item.draft.strip():
            raise TransitionError(f"cannot approve {fingerprint}: no draft attached")
        if not approver.strip():
            raise TransitionError("approver must be identified")
        self.transition(fingerprint, ItemState.APPROVED)
        item = self._require(fingerprint)
        item.approved_by = approver
        item.approved_at_ms = now_ms()
        self.put(item)
        return item

    def _require(self, fingerprint: str) -> Item:
        item = self.get(fingerprint)
        if item is None:
            raise KeyError(fingerprint)
        return item


_COLUMNS = [
    "fingerprint",
    "source",
    "external_id",
    "kind",
    "title",
    "author",
    "url",
    "content_hash",
    "state",
    "body",
    "draft",
    "approved_by",
    "approved_at_ms",
    "sent_at_ms",
    "snooze_until_ms",
    "created_at_ms",
    "updated_at_ms",
    "last_seen_ms",
]


class SqliteStore(TrackingStore):
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS items (
                fingerprint TEXT PRIMARY KEY,
                {", ".join(c + " TEXT" for c in _COLUMNS if c not in ("fingerprint",) and not c.endswith("_ms"))},
                {", ".join(c + " INTEGER" for c in _COLUMNS if c.endswith("_ms"))}
            )
            """
        )
        self._conn.commit()

    def get(self, fingerprint: str) -> Item | None:
        cur = self._conn.execute(
            "SELECT * FROM items WHERE fingerprint = ?", (fingerprint,)
        )
        row = cur.fetchone()
        return Item.from_row(dict(row)) if row else None

    def put(self, item: Item) -> None:
        row = item.to_row()
        placeholders = ", ".join("?" for _ in _COLUMNS)
        assignments = ", ".join(f"{c}=excluded.{c}" for c in _COLUMNS if c != "fingerprint")
        self._conn.execute(
            f"INSERT INTO items ({', '.join(_COLUMNS)}) VALUES ({placeholders}) "
            f"ON CONFLICT(fingerprint) DO UPDATE SET {assignments}",
            [row[c] for c in _COLUMNS],
        )
        self._conn.commit()

    def list(self, state: ItemState | None = None) -> list[Item]:
        if state is None:
            cur = self._conn.execute("SELECT * FROM items ORDER BY updated_at_ms DESC")
        else:
            cur = self._conn.execute(
                "SELECT * FROM items WHERE state = ? ORDER BY updated_at_ms DESC",
                (state.value,),
            )
        return [Item.from_row(dict(r)) for r in cur.fetchall()]

    def close(self) -> None:
        self._conn.close()


class JsonStore(TrackingStore):
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._items: dict[str, Item] = {}
        if self.path.exists():
            raw = json.loads(self.path.read_text() or "{}")
            self._items = {k: Item.from_row(v) for k, v in raw.items()}

    def get(self, fingerprint: str) -> Item | None:
        item = self._items.get(fingerprint)
        return Item.from_row(item.to_row()) if item else None

    def put(self, item: Item) -> None:
        self._items[item.fingerprint] = Item.from_row(item.to_row())
        self._flush()

    def list(self, state: ItemState | None = None) -> list[Item]:
        items = [Item.from_row(i.to_row()) for i in self._items.values()]
        if state is not None:
            items = [i for i in items if i.state == state]
        return sorted(items, key=lambda i: i.updated_at_ms, reverse=True)

    def _flush(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {k: v.to_row() for k, v in self._items.items()}
        self.path.write_text(json.dumps(payload, indent=2, sort_keys=True))


def open_store(kind: str, path: str | Path) -> TrackingStore:
    if kind == "sqlite":
        return SqliteStore(path)
    if kind == "json":
        return JsonStore(path)
    raise ValueError(f"unknown store kind: {kind!r} (expected 'sqlite' or 'json')")
