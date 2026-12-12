"""Independent scorer (B09).

Two independent implementations derive robust/strict outcomes from the SAME
raw OPWS evidence. They must agree exactly; any disagreement is a fail-to-pass
condition raised as ``STOP_HASH_DRIFT`` (score disagreement). The scorer:
- is a pure function of raw evidence groups;
- produces an exact, deterministic score row;
- runs an independent re-implementation and requires exact agreement.
"""
from __future__ import annotations

from benchmark.posteligibility.errors import (
    STOP_HASH_DRIFT,
    PostEligibilityStopError,
)
from benchmark.posteligibility.hashing import canonical_sha256
from benchmark.posteligibility.opws import GROUP_CHANGED, GROUP_UNCHANGED
from benchmark.posteligibility.schemas import PASS, OpwsEvidence, ScoredRow


def _all_pass(outcomes: list[str] | tuple[str, ...]) -> bool:
    return all(o == PASS for o in outcomes)


def _count_failures(outcomes: list[str] | tuple[str, ...]) -> int:
    return sum(1 for o in outcomes if o != PASS)


def score_robust(groups: dict[str, dict[str, tuple[str, ...]]]) -> bool:
    """Robust outcome: every changed F2P node passes 3/3 AND no unchanged P2P
    node is non-passing in >= 2 repetitions (or has fewer than 2 outcomes)."""
    for _nid, outs in (groups.get(GROUP_CHANGED) or {}).items():
        if not _all_pass(outs):
            return False
    for _nid, outs in (groups.get(GROUP_UNCHANGED) or {}).items():
        if _count_failures(outs) >= 2 or len(outs) < 2:
            return False
    return True


def score_strict(groups: dict[str, dict[str, tuple[str, ...]]]) -> bool:
    """Strict outcome: every changed F2P node passes 3/3 AND no unchanged P2P
    node is non-passing in ANY repetition."""
    for _nid, outs in (groups.get(GROUP_CHANGED) or {}).items():
        if not _all_pass(outs):
            return False
    return all(
        _count_failures(outs) <= 0 for _nid, outs in (groups.get(GROUP_UNCHANGED) or {}).items()
    )


def score_one(evidence: OpwsEvidence) -> ScoredRow:
    """Primary scoring implementation (deterministic pure function)."""
    robust = score_robust(evidence.groups)
    strict = score_strict(evidence.groups)
    return _build_row(evidence, robust, strict)


def score_one_independent(evidence: OpwsEvidence) -> ScoredRow:
    """Independent re-implementation with a different code path.

    Computes the same semantics via per-node aggregation (a set of failing
    nodes per group) instead of per-node early-exit, so a bug in one
    implementation is detected by disagreement.
    """
    c_fail = {
        nid
        for nid, outs in (evidence.groups.get(GROUP_CHANGED) or {}).items()
        if not _all_pass(outs)
    }
    u_fail = {
        nid
        for nid, outs in (evidence.groups.get(GROUP_UNCHANGED) or {}).items()
        if _count_failures(outs) >= 2 or len(outs) < 2
    }
    u_strict_fail = {
        nid
        for nid, outs in (evidence.groups.get(GROUP_UNCHANGED) or {}).items()
        if _count_failures(outs) > 0
    }
    robust = not c_fail and not u_fail
    strict = not c_fail and not u_strict_fail
    return _build_row(evidence, robust, strict)


def _build_row(evidence: OpwsEvidence, robust: bool, strict: bool) -> ScoredRow:
    payload = {
        "task_id": evidence.task_id,
        "arm": evidence.arm,
        "robust": robust,
        "strict": strict,
    }
    return ScoredRow(
        task_id=evidence.task_id,
        arm=evidence.arm,
        robust=robust,
        strict=strict,
        score_sha256=canonical_sha256(payload),
    )


def score_with_independent_agreement(evidence: OpwsEvidence) -> ScoredRow:
    """Score once with two independent implementations; require exact agreement.

    Raises ``STOP_HASH_DRIFT`` if the two scores disagree (a scorer defect).
    """
    primary = score_one(evidence)
    independent = score_one_independent(evidence)
    if (
        primary.robust != independent.robust
        or primary.strict != independent.strict
        or primary.score_sha256 != independent.score_sha256
    ):
        raise PostEligibilityStopError(
            STOP_HASH_DRIFT,
            f"independent scorer disagreement for {evidence.task_id}/{evidence.arm}",
        )
    return primary


def score_frame(evidence_by_cell: dict[tuple[str, str], OpwsEvidence]) -> dict[tuple[str, str], ScoredRow]:
    """Score every cell in a paired frame deterministically."""
    return {
        cell: score_with_independent_agreement(evidence)
        for cell, evidence in sorted(evidence_by_cell.items())
    }
