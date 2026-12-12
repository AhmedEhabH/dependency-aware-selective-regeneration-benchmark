"""Deterministic hashing primitives for the post-eligibility engine.

Artifacts must be byte-for-byte deterministic. Every payload is hashed with
canonical JSON (sorted keys, compact separators, ensure_ascii=False). A hash
drift (recomputed hash != recorded hash) is a fail-to-pass condition that the
freeze mechanism turns into ``STOP_HASH_DRIFT``.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical_json(payload: Any) -> str:
    """Canonical JSON serialization: sorted keys, compact separators."""
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def canonical_sha256(payload: Any) -> str:
    """Canonical SHA-256 over a JSON-serializable payload."""
    blob = canonical_json(payload).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def text_sha256(text: str) -> str:
    """SHA-256 of raw text (UTF-8)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def membership_sha256(member_ids: list[str]) -> str:
    """Deterministic SHA-256 of a membership list (sorted, de-duplicated)."""
    return canonical_sha256(sorted(set(member_ids)))
