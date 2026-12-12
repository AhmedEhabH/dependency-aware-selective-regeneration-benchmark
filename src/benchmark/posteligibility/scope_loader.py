"""Frozen selector-scope loaders (B05).

Scopes may be read ONLY from a frozen READY snapshot. The loader:
- refuses to load any scope before the READY manifest is frozen
  (``STOP_SELECTOR_LEAKAGE_BEFORE_READY``);
- loads scopes only for READY members;
- verifies the stored scope hash (``STOP_HASH_DRIFT`` on mismatch);
- is deterministic: identical inputs -> identical scope records.
"""
from __future__ import annotations

from typing import Any

from benchmark.posteligibility.errors import (
    STOP_HASH_DRIFT,
    STOP_MISSING_RAW_EVIDENCE,
    PostEligibilityStopError,
)
from benchmark.posteligibility.hashing import canonical_sha256
from benchmark.posteligibility.ready_freeze import assert_frozen, verify_manifest
from benchmark.posteligibility.schemas import (
    ReadyManifest,
    ScopeRecord,
    recompute_scope_hash,
)


class FrozenScopeLoader:
    """Loads selector scopes exclusively from a frozen READY snapshot.

    ``raw_scopes`` is the frozen selector-scope store: a dict mapping
    ``(task_id, arm)`` to a raw scope payload with an ``editable_files`` list
    and a recorded ``scope_sha256``. The loader verifies the hash of every
    scope it returns and never reads from any other source.
    """

    def __init__(self, manifest: ReadyManifest, raw_scopes: dict[tuple[str, str], dict[str, Any]]) -> None:
        verify_manifest(manifest)
        assert_frozen(manifest)
        self._manifest = manifest
        self._raw_scopes = dict(raw_scopes)

    @property
    def manifest(self) -> ReadyManifest:
        return self._manifest

    def member_ids(self) -> tuple[str, ...]:
        return self._manifest.members

    def has_scope(self, task_id: str, arm: str) -> bool:
        return (task_id, arm) in self._raw_scopes

    def load(self, task_id: str, arm: str) -> ScopeRecord:
        """Load one scope for a READY member, verifying its hash."""
        assert_frozen(self._manifest)
        if task_id not in self._manifest.members:
            raise PostEligibilityStopError(
                STOP_MISSING_RAW_EVIDENCE,
                f"scope requested for non-READY task {task_id}",
            )
        key = (task_id, arm)
        if key not in self._raw_scopes:
            raise PostEligibilityStopError(
                STOP_MISSING_RAW_EVIDENCE,
                f"no frozen scope for {task_id}/{arm}",
            )
        raw = self._raw_scopes[key]
        editable = tuple(sorted(str(f) for f in raw.get("editable_files", [])))
        computed = recompute_scope_hash(task_id, arm, list(editable))
        recorded = str(raw.get("scope_sha256", ""))
        if computed != recorded:
            raise PostEligibilityStopError(
                STOP_HASH_DRIFT,
                f"scope hash drift for {task_id}/{arm}: {computed} != {recorded}",
            )
        return ScopeRecord(
            task_id=task_id,
            arm=arm,
            editable_files=editable,
            raw_files=tuple(sorted(str(f) for f in raw.get("raw_files", []))),
            scope_sha256=computed,
        )

    def load_all(self) -> dict[tuple[str, str], ScopeRecord]:
        """Load every scope for READY members deterministically."""
        out: dict[tuple[str, str], ScopeRecord] = {}
        for task_id in sorted(self._manifest.members):
            for arm in sorted({a for (t, a) in self._raw_scopes if t == task_id}):
                out[(task_id, arm)] = self.load(task_id, arm)
        return out


def build_scope_store(raw_scopes: dict[tuple[str, str], list[str]]) -> dict[tuple[str, str], dict[str, Any]]:
    """Deterministically hash every raw scope payload (task_id, arm) -> files."""
    store: dict[tuple[str, str], dict[str, Any]] = {}
    for (task_id, arm), files in raw_scopes.items():
        editable = sorted(set(files))
        store[(task_id, arm)] = {
            "editable_files": editable,
            "raw_files": editable,
            "scope_sha256": recompute_scope_hash(task_id, arm, editable),
        }
    return store


def scope_record_hash(record: ScopeRecord) -> str:
    return canonical_sha256(
        {
            "task_id": record.task_id,
            "arm": record.arm,
            "editable_files": list(record.editable_files),
        }
    )
