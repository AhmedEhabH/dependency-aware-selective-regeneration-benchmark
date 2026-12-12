"""Selector-blind readiness framework (B03).

Readiness is computed from selector-blind evidence ONLY: an empty-diff negative
control and a scoped-gold positive control. No selector output may enter this
phase. The framework is:
- selector-blind by construction: the public API accepts only controls, never
  scopes/arms;
- deterministic: the same controls always produce the same decision;
- threshold-free: ``decide_ready`` uses no scientific threshold (a control is
  simply valid/invalid/resolved).
"""
from __future__ import annotations

from typing import Any

from benchmark.posteligibility.errors import (
    STOP_SELECTOR_LEAKAGE_BEFORE_READY,
    PostEligibilityStopError,
)
from benchmark.posteligibility.schemas import ReadinessRecord

READY = "READY"
NOT_READY_NEGATIVE_CONTROL_INVALID = "NOT_READY_NEGATIVE_CONTROL_INVALID"
NOT_READY_POSITIVE_NOT_RESOLVED = "NOT_READY_POSITIVE_NOT_RESOLVED"

SELECTOR_LEAK_KEYWORDS: tuple[str, ...] = (
    "scope",
    "arm",
    "selector",
    "predicted_set",
    "selected_paths",
)


def assert_selector_blind(payload: dict[str, Any]) -> None:
    """Fail closed if a payload carries selector/scope/arm-shaped keys.

    Raised before READY freeze; any such content is a selector leakage.
    """
    violations = sorted(k for k in payload if any(w in k.lower() for w in SELECTOR_LEAK_KEYWORDS))
    if violations:
        raise PostEligibilityStopError(
            STOP_SELECTOR_LEAKAGE_BEFORE_READY,
            f"selector/scope content reached the selector-blind readiness phase: {violations}",
        )


def decide_ready(
    *,
    negative_control_valid: bool,
    positive_control_resolved: bool | None,
) -> ReadinessRecord:
    """Pure decision for one task from selector-blind controls.

    - READY iff the negative control is valid AND the positive control is
      resolved (True).
    - positive_control_resolved=None means no positive control was attempted
      (e.g. empty scoped gold) => NOT_READY_POSITIVE_NOT_RESOLVED.
    - negative_control_valid=False => NOT_READY_NEGATIVE_CONTROL_INVALID.
    """
    if not negative_control_valid:
        return ReadinessRecord(
            task_id="",  # set by the caller via build_readiness_record
            decision=NOT_READY_NEGATIVE_CONTROL_INVALID,
            negative_control_valid=False,
            positive_control_resolved=positive_control_resolved,
            reason="negative control failed",
        )
    if positive_control_resolved is not True:
        return ReadinessRecord(
            task_id="",
            decision=NOT_READY_POSITIVE_NOT_RESOLVED,
            negative_control_valid=True,
            positive_control_resolved=positive_control_resolved,
            reason="positive control not resolved",
        )
    return ReadinessRecord(
        task_id="",
        decision=READY,
        negative_control_valid=True,
        positive_control_resolved=True,
    )


def build_readiness_record(
    task_id: str,
    *,
    negative_control_valid: bool,
    positive_control_resolved: bool | None,
) -> ReadinessRecord:
    record = decide_ready(
        negative_control_valid=negative_control_valid,
        positive_control_resolved=positive_control_resolved,
    )
    return ReadinessRecord(
        task_id=task_id,
        decision=record.decision,
        negative_control_valid=record.negative_control_valid,
        positive_control_resolved=record.positive_control_resolved,
        reason=record.reason,
    )


def is_ready(record: ReadinessRecord) -> bool:
    return record.decision == READY
