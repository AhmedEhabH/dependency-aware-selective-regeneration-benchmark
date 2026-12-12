"""Strict static contracts for future parent-visible scope review.

G4 does not assert that repository ancestry or issue timestamp is proven.
External, independent proof verification is a required future execution gate.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import PurePosixPath
import re
from typing import Iterable

_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


class StopGate(ValueError):
    """Raise on an unverified or unsafe G4 input (fail-closed)."""


def require_sha256(value: str, name: str) -> None:
    if not isinstance(value, str) or _SHA256.fullmatch(value) is None:
        raise StopGate(f"{name}: expected lowercase SHA256 digest")


def legal_path(path: str) -> str:
    if not isinstance(path, str) or not path or "\\" in path or "\x00" in path:
        raise StopGate("path not a safe, nonempty POSIX relative path")
    pp = PurePosixPath(path)
    if pp.is_absolute() or path.startswith("./") or "//" in path:
        raise StopGate("absolute/noncanonical path")
    if any(part in (".", "..") for part in path.split("/")) or pp.as_posix() != path:
        raise StopGate("path traversal or noncanonical file path")
    return path


def scope_digest(paths: Iterable[str]) -> str:
    clean = [legal_path(p) for p in paths]
    if len(clean) != len(set(clean)):
        raise StopGate("duplicate scope path")
    return sha256("\n".join(sorted(clean)).encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class EvidenceItem:
    evidence_id: str
    candidate_path: str
    parent_blob_sha256: str
    asof_utc: str
    parent_visibility_proof_sha256: str
    excerpt_sha256: str
    baseline_seen: bool
    # A SHA string is an identity assertion, not an independently validated proof.

    def static_check(self) -> None:
        if not self.evidence_id or not self.asof_utc:
            raise StopGate("evidence lacks ID or timestamp")
        legal_path(self.candidate_path)
        for name in ("parent_blob_sha256", "parent_visibility_proof_sha256", "excerpt_sha256"):
            require_sha256(getattr(self, name), name)
        if not isinstance(self.baseline_seen, bool):
            raise StopGate("baseline_seen must be Boolean")


@dataclass(frozen=True, slots=True)
class ScopeBase:
    task_id: str
    parent_sha: str
    issue_asof_sha256: str
    legal_universe: frozenset[str]
    s1: frozenset[str]
    s1_sha256: str

    def static_check(self) -> None:
        if not self.task_id or not self.parent_sha:
            raise StopGate("task ID or parent missing")
        require_sha256(self.issue_asof_sha256, "issue_asof_sha256")
        require_sha256(self.s1_sha256, "s1_sha256")
        if not self.legal_universe:
            raise StopGate("empty legal universe")
        for item in self.legal_universe | self.s1:
            legal_path(item)
        if not self.s1 <= self.legal_universe:
            raise StopGate("S1 contains an illegal path")
        if scope_digest(self.s1) != self.s1_sha256:
            raise StopGate("frozen S1 digest mismatch")
