"""The periodic sweep: pull from every enabled source and reconcile the store.

Idempotent by construction — dedup lives in `store.upsert_observed`, so running
the sweep on any schedule (cron/launchd) never creates duplicate items and only
re-opens a resolved item when there is genuinely new activity.
"""

from __future__ import annotations

from dataclasses import dataclass

from manager_agent.adapters import ADAPTERS
from manager_agent.adapters.base import build_item
from manager_agent.config import Config
from manager_agent.store import TrackingStore


@dataclass
class SweepResult:
    seen: int = 0
    new: int = 0
    updated: int = 0
    errors: dict[str, str] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.errors is None:
            self.errors = {}


def run_sweep(store: TrackingStore, config: Config, since_ms: int = 0) -> SweepResult:
    result = SweepResult()
    for source in config.sources:
        adapter_cls = ADAPTERS.get(source)
        if adapter_cls is None:
            result.errors[source] = "unknown source"
            continue
        adapter = adapter_cls()
        try:
            raw_items = adapter.fetch(since_ms)
        except Exception as exc:  # keep one bad source from failing the sweep
            result.errors[source] = str(exc)
            continue
        for raw in raw_items:
            item = build_item(source, raw)
            _, is_new = store.upsert_observed(item)
            result.seen += 1
            if is_new:
                result.new += 1
            else:
                result.updated += 1
    return result
