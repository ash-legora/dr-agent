"""Deterministic fingerprints so the same source item is tracked once across sweeps.

The fingerprint identifies *which* item this is (stable across sweeps); the
content hash identifies whether that item has changed since we last saw it
(e.g. a new comment on an existing issue), which lets the store re-open a
resolved thread only when there is genuinely new activity.
"""

from __future__ import annotations

import hashlib


def fingerprint(source: str, external_id: str) -> str:
    return f"{source}:{external_id}"


def content_hash(*parts: str) -> str:
    digest = hashlib.sha256()
    for part in parts:
        digest.update(part.encode("utf-8"))
        digest.update(b"\x00")
    return digest.hexdigest()
