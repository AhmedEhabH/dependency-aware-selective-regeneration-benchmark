"""Post-eligibility artifact schemas (B01).

Frozen dataclasses describing every deterministic artifact the engine
produces or consumes. The schemas are outcome-independent: they never embed a
population, eligibility rule, readiness threshold, or real result. ``from_dict``
validates the minimal invariants; deeper cross-artifact checks live in the
freeze/audit layers.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Any

from benchmark.posteligibility.hashing import canonical_sha256, membership_sha256

# A single repetition outcome for a test node.
PASS = "passed"
FAIL = "failed"
MISSING = "missing"

STABLE_REPS = 3


# ---------------------------------------------------------------------------
# B01.1 Task identity
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class TaskIdentity:
    task_id: str
    repo: str = "saleor"
    era: str = "py39"
    parent_commit: str = ""
    target_commit: str = ""

    def to_dict(self) -> dict[str, str]:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> TaskIdentity:
        return cls(
            task_id=str(payload["task_id"]),
            repo=str(payload.get("repo", "saleor")),
            era=str(payload.get("era", "py39")),
            parent_commit=str(payload.get("parent_commit", "")),
            target_commit=str(payload.get("target_commit", "")),
        )


# ---------------------------------------------------------------------------
# B01.2 P2P preservation set (B02 output)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class P2PTaskSet:
    """Deterministic pass-to-pass preservation node ids for one task."""

    task_id: str
    node_ids: tuple[str, ...] = ()
    defined: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "node_ids": list(self.node_ids),
            "defined": self.defined,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> P2PTaskSet:
        node_ids = tuple(str(n) for n in payload["node_ids"])
        return cls(
            task_id=str(payload["task_id"]),
            node_ids=node_ids,
            defined=bool(payload.get("defined", len(node_ids) > 0)),
        )


@dataclass(frozen=True)
class P2PArtifact:
    """Full deterministic P2P preservation artifact (one per task set)."""

    artifact: str
    version: str
    scope: str
    tasks: tuple[P2PTaskSet, ...] = ()
    membership: dict[str, tuple[str, ...]] = field(default_factory=dict)
    hashes: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "artifact": self.artifact,
            "version": self.version,
            "scope": self.scope,
            "tasks": [t.to_dict() for t in sorted(self.tasks, key=lambda t: t.task_id)],
            "membership": {k: list(v) for k, v in sorted(self.membership.items())},
            "hashes": dict(sorted(self.hashes.items())),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> P2PArtifact:
        tasks = tuple(P2PTaskSet.from_dict(t) for t in payload["tasks"])
        membership = {
            str(k): tuple(str(v) for v in vs)
            for k, vs in payload.get("membership", {}).items()
        }
        return cls(
            artifact=str(payload["artifact"]),
            version=str(payload["version"]),
            scope=str(payload.get("scope", "")),
            tasks=tasks,
            membership=membership,
            hashes={str(k): str(v) for k, v in payload.get("hashes", {}).items()},
        )


# ---------------------------------------------------------------------------
# B01.3 Readiness record (B03 output) and READY manifest (B04 output)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ReadinessRecord:
    """Selector-blind readiness outcome for one task."""

    task_id: str
    decision: str
    negative_control_valid: bool
    positive_control_resolved: bool | None = None
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "decision": self.decision,
            "negative_control_valid": self.negative_control_valid,
            "positive_control_resolved": self.positive_control_resolved,
            "reason": self.reason,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ReadinessRecord:
        return cls(
            task_id=str(payload["task_id"]),
            decision=str(payload["decision"]),
            negative_control_valid=bool(payload["negative_control_valid"]),
            positive_control_resolved=(
                bool(payload["positive_control_resolved"])
                if payload.get("positive_control_resolved") is not None
                else None
            ),
            reason=str(payload.get("reason", "")),
        )


@dataclass(frozen=True)
class ReadyManifest:
    """Frozen READY membership manifest. After freeze it is immutable."""

    artifact: str
    version: str
    members: tuple[str, ...] = ()
    not_ready: dict[str, str] = field(default_factory=dict)
    membership_sha256: str = ""
    frozen: bool = False
    hashes: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "artifact": self.artifact,
            "version": self.version,
            "members": list(self.members),
            "not_ready": dict(sorted(self.not_ready.items())),
            "membership_sha256": self.membership_sha256,
            "frozen": self.frozen,
            "hashes": dict(sorted(self.hashes.items())),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ReadyManifest:
        members = tuple(str(m) for m in payload.get("members", []))
        return cls(
            artifact=str(payload["artifact"]),
            version=str(payload.get("version", "")),
            members=members,
            not_ready={str(k): str(v) for k, v in payload.get("not_ready", {}).items()},
            membership_sha256=str(payload.get("membership_sha256", "")),
            frozen=bool(payload.get("frozen", False)),
            hashes={str(k): str(v) for k, v in payload.get("hashes", {}).items()},
        )


# ---------------------------------------------------------------------------
# B01.4 Selector scope (B05 output)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ScopeRecord:
    """One selector's editable scope for one task (frozen after READY)."""

    task_id: str
    arm: str
    editable_files: tuple[str, ...] = ()
    raw_files: tuple[str, ...] = ()
    scope_sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "arm": self.arm,
            "editable_files": list(self.editable_files),
            "raw_files": list(self.raw_files),
            "scope_sha256": self.scope_sha256,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ScopeRecord:
        return cls(
            task_id=str(payload["task_id"]),
            arm=str(payload["arm"]),
            editable_files=tuple(str(f) for f in payload.get("editable_files", [])),
            raw_files=tuple(str(f) for f in payload.get("raw_files", [])),
            scope_sha256=str(payload.get("scope_sha256", "")),
        )


# ---------------------------------------------------------------------------
# B01.5 OPWS raw evidence (B07 output)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class OpwsEvidence:
    """Raw oracle-patch-within-scope evidence for one (task, arm) cell.

    ``groups`` maps group labels ("C" changed F2P nodes, "U" unchanged P2P
    nodes) to per-node ordered repetition outcomes. This is RAW evidence: the
    resolved robust/strict flags are computed later by the scorer (B09).
    """

    task_id: str
    arm: str
    identity: str
    groups: dict[str, dict[str, tuple[str, ...]]] = field(default_factory=dict)
    evidence_sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "arm": self.arm,
            "identity": self.identity,
            "groups": {
                g: {n: list(out) for n, out in sorted(v.items())}
                for g, v in sorted(self.groups.items())
            },
            "evidence_sha256": self.evidence_sha256,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> OpwsEvidence:
        groups = {
            str(g): {
                str(n): tuple(str(o) for o in outs)
                for n, outs in (payload["groups"].get(g) or {}).items()
            }
            for g in payload.get("groups", {})
        }
        return cls(
            task_id=str(payload["task_id"]),
            arm=str(payload["arm"]),
            identity=str(payload["identity"]),
            groups=groups,
            evidence_sha256=str(payload.get("evidence_sha256", "")),
        )


# ---------------------------------------------------------------------------
# B01.6 Completion report (B08 output)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CompletionReport:
    artifact: str
    expected_cells: int
    present_cells: int
    missing_cells: tuple[tuple[str, str], ...] = ()
    complete: bool = False
    hashes: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "artifact": self.artifact,
            "expected_cells": self.expected_cells,
            "present_cells": self.present_cells,
            "missing_cells": [list(c) for c in sorted(self.missing_cells)],
            "complete": self.complete,
            "hashes": dict(sorted(self.hashes.items())),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> CompletionReport:
        missing = tuple(
            (str(t), str(a)) for t, a in payload.get("missing_cells", [])
        )
        return cls(
            artifact=str(payload["artifact"]),
            expected_cells=int(payload["expected_cells"]),
            present_cells=int(payload["present_cells"]),
            missing_cells=missing,
            complete=bool(payload.get("complete", False)),
            hashes={str(k): str(v) for k, v in payload.get("hashes", {}).items()},
        )


# ---------------------------------------------------------------------------
# B01.7 Scored result (B09 output)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ScoredRow:
    task_id: str
    arm: str
    robust: bool
    strict: bool
    score_sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "arm": self.arm,
            "robust": self.robust,
            "strict": self.strict,
            "score_sha256": self.score_sha256,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ScoredRow:
        return cls(
            task_id=str(payload["task_id"]),
            arm=str(payload["arm"]),
            robust=bool(payload["robust"]),
            strict=bool(payload["strict"]),
            score_sha256=str(payload.get("score_sha256", "")),
        )


def recompute_membership_hash(members: list[str]) -> str:
    return membership_sha256(members)


def recompute_scope_hash(task_id: str, arm: str, editable_files: list[str]) -> str:
    return canonical_sha256(
        {"task_id": task_id, "arm": arm, "editable_files": sorted(set(editable_files))}
    )
