"""Deterministic P2P (pass-to-pass) preservation builder framework (B02).

The framework builds the deterministic preservation set: nodes that are
STABLE_P2P (parent stable PASS 3/3 AND target stable PASS 3/3). It is a pure,
outcome-blind function of raw per-node repetition evidence. No population,
eligibility, readiness rule or real result is embedded; the caller supplies the
evidence (synthetic fixtures in tests).

Guarantees:
- deterministic artifacts (sorted node ids, canonical hashing);
- ``rebuild`` re-derives the exact same artifact from the same evidence
  (used to detect hash drift / input drift);
- membership is a deterministic function of selector-blind evidence only.
"""
from __future__ import annotations

from typing import Any

from benchmark.posteligibility.errors import (
    STOP_HASH_DRIFT,
    PostEligibilityStopError,
)
from benchmark.posteligibility.hashing import canonical_sha256, membership_sha256
from benchmark.posteligibility.schemas import (
    PASS,
    P2PArtifact,
    P2PTaskSet,
)

P2P_VERSION = "posteligibility-p2p-v1"
P2P_ARTIFACT_NAME = "p2p_preservation"

__all__ = [
    "P2PArtifact",
    "P2P_VERSION",
    "P2P_ARTIFACT_NAME",
    "is_stable_pass",
    "classify_p2p_node",
    "extract_p2p_node_ids",
    "build_p2p_task_set",
    "build_p2p_artifact",
    "rebuild_p2p_artifact",
    "verify_p2p_artifact",
]


def is_stable_pass(outcomes: list[str] | tuple[str, ...]) -> bool:
    """A node is stable PASS iff all three repetitions are ``passed``.

    Any non-``passed`` outcome (including a missing repetition) fails
    stability. An empty evidence list is NOT stable (fail closed).
    """
    return list(outcomes) == [PASS, PASS, PASS]


def classify_p2p_node(
    parent_outcomes: list[str] | tuple[str, ...],
    target_outcomes: list[str] | tuple[str, ...],
) -> str:
    """Deterministic P2P classification for one node.

    Returns ``"STABLE_P2P"`` when both states are stable PASS 3/3, else
    ``"NOT_STABLE_P2P"``. This is the ONLY preservation class the engine
    recognises (F2P/other classes belong to the frozen upstream taxonomy and
    are out of scope here).
    """
    if is_stable_pass(parent_outcomes) and is_stable_pass(target_outcomes):
        return "STABLE_P2P"
    return "NOT_STABLE_P2P"


def extract_p2p_node_ids(records: list[dict[str, Any]]) -> list[str]:
    """Node ids whose record classifies STABLE_P2P, sorted + de-duplicated."""
    node_ids: set[str] = set()
    for rec in records:
        cls = classify_p2p_node(
            rec.get("parent_outcomes") or [],
            rec.get("target_outcomes") or [],
        )
        if cls == "STABLE_P2P":
            node_ids.add(str(rec["node_id"]))
    return sorted(node_ids)


def build_p2p_task_set(
    task_id: str,
    records: list[dict[str, Any]],
) -> P2PTaskSet:
    """Deterministic per-task preservation set."""
    node_ids = extract_p2p_node_ids(records)
    return P2PTaskSet(
        task_id=task_id,
        node_ids=tuple(node_ids),
        defined=len(node_ids) > 0,
    )


def build_p2p_artifact(
    *,
    tasks: list[P2PTaskSet],
    version: str = P2P_VERSION,
    scope: str = "synthetic-fake-world",
    evidence_sha256: str = "",
) -> P2PArtifact:
    """Assemble the deterministic P2P artifact for a list of task sets.

    Membership is derived deterministically from the task sets (sorted task
    ids). The artifact carries a canonical hash so a later freeze can detect
    drift.
    """
    sorted_tasks = tuple(sorted(tasks, key=lambda t: t.task_id))
    membership = {
        "STABLE_P2P": tuple(t.task_id for t in sorted_tasks if t.defined)
    }
    payload = {
        "artifact": P2P_ARTIFACT_NAME,
        "version": version,
        "scope": scope,
        "evidence_sha256": evidence_sha256,
        "tasks": [t.to_dict() for t in sorted_tasks],
        "membership": {k: list(v) for k, v in membership.items()},
    }
    artifact_hash = canonical_sha256(payload)
    hashes = {
        "artifact_sha256": artifact_hash,
        "membership_stable_p2p_sha256": membership_sha256(
            list(membership["STABLE_P2P"])
        ),
        "evidence_sha256": evidence_sha256,
    }
    return P2PArtifact(
        artifact=P2P_ARTIFACT_NAME,
        version=version,
        scope=scope,
        tasks=sorted_tasks,
        membership=membership,
        hashes=hashes,
    )


def rebuild_p2p_artifact(artifact: P2PArtifact, records_by_task: dict[str, list[dict[str, Any]]]) -> P2PArtifact:
    """Re-derive the artifact from raw evidence; used to detect input drift.

    Raises ``STOP_HASH_DRIFT`` when the re-derived task sets disagree with the
    recorded ones (the recorded artifact is treated as the source of truth and
    the evidence no longer reproduces it).
    """
    rebuilt_tasks = [
        build_p2p_task_set(tid, records_by_task.get(tid, []))
        for tid in sorted(t.task_id for t in artifact.tasks)
    ]
    rebuilt = build_p2p_artifact(tasks=rebuilt_tasks, version=artifact.version, scope=artifact.scope)
    if rebuilt.membership != artifact.membership or {t.task_id for t in rebuilt.tasks} != {
        t.task_id for t in artifact.tasks
    }:
        raise PostEligibilityStopError(
            STOP_HASH_DRIFT,
            "P2P artifact no longer matches the raw evidence",
        )
    return rebuilt


def verify_p2p_artifact(artifact: P2PArtifact) -> dict[str, Any]:
    """Independent verification of one P2P artifact (deterministic checks)."""
    tasks = sorted(artifact.tasks, key=lambda t: t.task_id)
    checks = {
        "tasks_sorted_unique": [t.task_id for t in tasks] == sorted({t.task_id for t in tasks}),
        "node_ids_sorted_unique": all(
            list(t.node_ids) == sorted(set(t.node_ids)) for t in tasks
        ),
        "defined_consistent": all((len(t.node_ids) > 0) == t.defined for t in tasks),
        "membership_matches_tasks": artifact.membership["STABLE_P2P"] == tuple(
            t.task_id for t in tasks if t.defined
        ),
    }
    return {"all_pass": all(checks.values()), "checks": checks}
