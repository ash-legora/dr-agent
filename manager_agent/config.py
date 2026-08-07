"""Runtime configuration with sane, infra-free defaults.

Everything works out of the box: an unconfigured run uses a local SQLite store
and enables every adapter (adapters with no credentials simply return nothing).
Point `store.kind` at `json`, or later a PostgreSQL store, without touching the
rest of the agent.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CONFIG_PATH = "config/manager-agent.toml"


@dataclass
class Config:
    store_kind: str = "sqlite"
    store_path: str = ".manager_agent/tracking.db"
    voice_profile_path: str = "config/voice-profile.toml"
    sources: list[str] = field(
        default_factory=lambda: ["slack", "gmail", "github", "linear"]
    )
    default_approver: str = ""


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> Config:
    path = Path(path)
    if not path.exists():
        return Config()
    data = tomllib.loads(path.read_text())
    store = data.get("store", {})
    voice = data.get("voice", {})
    review = data.get("review", {})
    return Config(
        store_kind=store.get("kind", Config.store_kind),
        store_path=store.get("path", Config.store_path),
        voice_profile_path=voice.get("profile_path", Config.voice_profile_path),
        sources=data.get("sources", None) or Config().sources,
        default_approver=review.get("default_approver", ""),
    )
