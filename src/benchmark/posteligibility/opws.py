"""OPWS raw evidence schema + evaluator interface (B07).

Defines:
- the raw OPWS evidence schema (already in schemas.OpwsEvidence);
- the evaluator interface every real OPWS executor must implement;
- a deterministic synthetic evaluator used only by fake-world fixtures.

The interface is outcome-independent: it maps a restricted patch (the gold diff
restricted to a selector scope) and per-node group evidence into raw OpwsEvidence.
This module NEVER executes a real OPWS run; it only defines the contract.
"""
from __future__ import annotations

import abc
from typing import Any

from benchmark.posteligibility.hashing import canonical_sha256
from benchmark.posteligibility.schemas import OpwsEvidence

# Group labels (frozen upstream convention).
GROUP_CHANGED = "C"  # behavioral F2P (changed) nodes
GROUP_UNCHANGED = "U"  # P2P preservation (unchanged) nodes


class OpwsEvaluator(abc.ABC):
    """Interface for an OPWS raw-evidence producer.

    A conforming evaluator receives the frozen task identity, the selector arm,
    the editable scope, and returns raw OPWS evidence keyed by node group. The
    interface is deliberately minimal; concrete executors (zero API) implement
    ``evaluate`` and never touch selector/scope content before READY freeze.
    """

    @abc.abstractmethod
    def evaluate(
        self,
        *,
        task_id: str,
        arm: str,
        editable_files: list[str],
        changed_node_ids: list[str],
        unchanged_node_ids: list[str],
        changed_outcomes: list[list[str]],
        unchanged_outcomes: list[list[str]],
    ) -> OpwsEvidence:
        """Produce deterministic raw evidence for one (task, arm) cell."""


class DeterministicSyntheticEvaluator(OpwsEvaluator):
    """Pure deterministic evaluator for fake-world fixtures.

    Repetition outcome lists are taken verbatim from the caller; the identity
    and evidence hash are computed canonically, so identical inputs produce
    byte-identical evidence. No randomness, no API, no scope leakage.
    """

    def evaluate(
        self,
        *,
        task_id: str,
        arm: str,
        editable_files: list[str],
        changed_node_ids: list[str],
        unchanged_node_ids: list[str],
        changed_outcomes: list[list[str]],
        unchanged_outcomes: list[list[str]],
    ) -> OpwsEvidence:
        if len(changed_node_ids) != len(changed_outcomes) or len(unchanged_node_ids) != len(
            unchanged_outcomes
        ):
            raise ValueError("node ids and outcome lists must be aligned")
        groups: dict[str, dict[str, tuple[str, ...]]] = {}
        groups[GROUP_CHANGED] = {
            nid: tuple(out) for nid, out in zip(changed_node_ids, changed_outcomes, strict=True)
        }
        groups[GROUP_UNCHANGED] = {
            nid: tuple(out) for nid, out in zip(unchanged_node_ids, unchanged_outcomes, strict=True)
        }
        identity = canonical_sha256(
            {
                "task_id": task_id,
                "arm": arm,
                "editable_files": sorted(set(editable_files)),
                "groups": {
                    g: {n: list(o) for n, o in sorted(v.items())}
                    for g, v in sorted(groups.items())
                },
            }
        )
        evidence = OpwsEvidence(
            task_id=task_id,
            arm=arm,
            identity=identity,
            groups=groups,
        )
        payload = evidence.to_dict()
        del payload["evidence_sha256"]
        hashed = OpwsEvidence(
            task_id=evidence.task_id,
            arm=evidence.arm,
            identity=evidence.identity,
            groups=evidence.groups,
            evidence_sha256=canonical_sha256(payload),
        )
        return hashed


def verify_evidence_hash(evidence: OpwsEvidence) -> None:
    from benchmark.posteligibility.errors import STOP_HASH_DRIFT, PostEligibilityStopError

    payload = evidence.to_dict()
    del payload["evidence_sha256"]
    recomputed = canonical_sha256(payload)
    if recomputed != evidence.evidence_sha256:
        raise PostEligibilityStopError(
            STOP_HASH_DRIFT,
            f"OPWS evidence hash drift for {evidence.task_id}/{evidence.arm}",
        )


def evidence_group_counts(evidence: OpwsEvidence) -> dict[str, int]:
    return {g: len(v) for g, v in evidence.groups.items()}


def raw_evidence_payload(evidence: OpwsEvidence) -> dict[str, Any]:
    """Deterministic raw-evidence payload for export (sorted, hashed)."""
    return evidence.to_dict()
