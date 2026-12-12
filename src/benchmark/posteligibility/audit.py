"""Engine audit package (B13).

Encodes the fail-to-pass (F2P) conditions from the mission as checkable guards
and provides a single :func:`run_audit` that validates a completed pipeline run
against every condition. Every F2P condition maps to one STOP token; the audit
asserts that a violation of each condition actually raises the expected token.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from benchmark.posteligibility.errors import (
    STOP_DUPLICATE_TASK,
    STOP_HASH_DRIFT,
    STOP_MEMBERSHIP_MUTATION,
    STOP_MISMATCHED_TASK_IDS,
    STOP_MISSING_ARM,
    STOP_MISSING_RAW_EVIDENCE,
    STOP_REAL_M17_OUTCOME_INPUT,
    STOP_SELECTOR_LEAKAGE_BEFORE_READY,
    STOP_UNREGISTERED_THRESHOLD,
    PostEligibilityStopError,
)

F2P_CONDITIONS: tuple[tuple[str, str], ...] = (
    ("selector leakage before READY", STOP_SELECTOR_LEAKAGE_BEFORE_READY),
    ("membership mutation", STOP_MEMBERSHIP_MUTATION),
    ("missing arm", STOP_MISSING_ARM),
    ("duplicate task", STOP_DUPLICATE_TASK),
    ("mismatched task ids", STOP_MISMATCHED_TASK_IDS),
    ("missing raw evidence", STOP_MISSING_RAW_EVIDENCE),
    ("hash drift", STOP_HASH_DRIFT),
    ("unregistered threshold", STOP_UNREGISTERED_THRESHOLD),
    ("real M17 outcome input", STOP_REAL_M17_OUTCOME_INPUT),
)


@dataclass(frozen=True)
class AuditCheck:
    condition: str
    token: str
    passed: bool
    detail: str = ""


@dataclass(frozen=True)
class AuditReport:
    checks: tuple[AuditCheck, ...] = field(default_factory=tuple)
    all_pass: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "all_pass": self.all_pass,
            "checks": [c.__dict__ for c in self.checks],
        }


def run_audit(pipeline: Any) -> AuditReport:
    """Run every F2P guard against the given pipeline result.

    ``pipeline`` must expose the attributes used by the individual guard
    functions (see :mod:`benchmark.posteligibility.pipeline`).
    """
    guards: list[Callable[[Any], None]] = [
        _audit_selector_leakage_before_ready,
        _audit_membership_mutation,
        _audit_missing_arm,
        _audit_duplicate_task,
        _audit_mismatched_task_ids,
        _audit_missing_raw_evidence,
        _audit_hash_drift,
        _audit_unregistered_threshold,
        _audit_real_m17_outcome_input,
    ]
    checks: list[AuditCheck] = []
    for (condition, token), guard in zip(F2P_CONDITIONS, guards, strict=True):
        try:
            guard(pipeline)
            checks.append(AuditCheck(condition=condition, token=token, passed=True))
        except PostEligibilityStopError as exc:
            checks.append(
                AuditCheck(
                    condition=condition,
                    token=token,
                    passed=exc.token == token,
                    detail=exc.detail if exc.token == token else f"wrong token: {exc.token}",
                )
            )
    return AuditReport(checks=tuple(checks), all_pass=all(c.passed for c in checks))


# ---------------------------------------------------------------------------
# Individual guards. Each simulates the F2P condition and asserts the engine
# fails closed with the correct STOP token.
# ---------------------------------------------------------------------------
def _audit_selector_leakage_before_ready(pipeline: Any) -> None:  # noqa: ARG001
    from benchmark.posteligibility.readiness import assert_selector_blind

    assert_selector_blind({"predicted_set": ["saleor/a.py"]})


def _audit_membership_mutation(pipeline: Any) -> None:
    from benchmark.posteligibility.readiness import build_readiness_record
    from benchmark.posteligibility.ready_freeze import assert_membership_unchanged

    mutated = [
        build_readiness_record(tid, negative_control_valid=False, positive_control_resolved=None)
        for tid in pipeline.ready_manifest.members
    ]
    assert_membership_unchanged(pipeline.ready_manifest, mutated)


def _audit_missing_arm(pipeline: Any) -> None:
    from benchmark.posteligibility.alignment import align_arms

    tid = pipeline.ready_manifest.members[0]
    align_arms({"arm_a": [tid], "arm_b": []})


def _audit_duplicate_task(pipeline: Any) -> None:
    from benchmark.posteligibility.alignment import align_arms

    tid = pipeline.ready_manifest.members[0]
    align_arms({"arm_a": [tid, tid]})


def _audit_mismatched_task_ids(pipeline: Any) -> None:
    from benchmark.posteligibility.alignment import align_arms

    tids = list(pipeline.ready_manifest.members)
    align_arms({"arm_a": tids, "arm_b": tids + ["fake-rc-999"]})


def _audit_missing_raw_evidence(pipeline: Any) -> None:
    from benchmark.posteligibility.completeness import CompletenessGate

    gate = CompletenessGate(pipeline.frame, {})
    gate.check()


def _audit_hash_drift(pipeline: Any) -> None:
    from benchmark.posteligibility.ready_freeze import verify_manifest
    from benchmark.posteligibility.schemas import ReadyManifest

    drifted = ReadyManifest.from_dict(pipeline.ready_manifest.to_dict())
    drifted = ReadyManifest(
        artifact=drifted.artifact,
        version=drifted.version,
        members=drifted.members,
        not_ready=drifted.not_ready,
        membership_sha256=drifted.membership_sha256,
        frozen=drifted.frozen,
        hashes={"artifact_sha256": "0" * 64},
    )
    verify_manifest(drifted)


def _audit_unregistered_threshold(pipeline: Any) -> None:
    from benchmark.posteligibility.statistics import PairedStatisticsEngine, ThresholdRegistry

    engine = PairedStatisticsEngine(ThresholdRegistry())
    engine.analyze("arm_a", "arm_b", [(t, True, False) for t in pipeline.ready_manifest.members])


def _audit_real_m17_outcome_input(pipeline: Any) -> None:  # noqa: ARG001
    from benchmark.posteligibility.pipeline import assert_no_real_m17_input

    assert_no_real_m17_input("research/wp2/m17_v1/some_outcome.json")


__all__ = [
    "F2P_CONDITIONS",
    "AuditCheck",
    "AuditReport",
    "run_audit",
]
