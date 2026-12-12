"""Tests for the completeness gate (B08)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.alignment import PairedFrame, align_arms
from benchmark.posteligibility.completeness import CompletenessGate, verify_completion
from benchmark.posteligibility.errors import (
    STOP_MISSING_RAW_EVIDENCE,
    PostEligibilityStopError,
)

TIDS = ["fake-rc-000", "fake-rc-001"]


def _frame() -> PairedFrame:
    return align_arms({"arm_a": TIDS, "arm_b": TIDS})


def test_completeness_passes_with_full_evidence() -> None:
    frame = _frame()
    evidence = {(t, a): {"raw": True} for t in TIDS for a in ("arm_a", "arm_b")}
    report = CompletenessGate(frame, evidence).check()
    assert report.complete is True
    assert report.expected_cells == 4
    assert report.present_cells == 4
    verify_completion(report)


def test_completeness_missing_evidence_stops() -> None:
    frame = _frame()
    evidence = {(t, a): {"raw": True} for t in TIDS for a in ("arm_a",)}
    with pytest.raises(PostEligibilityStopError) as excinfo:
        CompletenessGate(frame, evidence).check()
    assert excinfo.value.token == STOP_MISSING_RAW_EVIDENCE


def test_report_or_stop_raises_on_missing() -> None:
    frame = _frame()
    with pytest.raises(PostEligibilityStopError):
        CompletenessGate(frame, {}).report_or_stop()


def test_verify_completion_rejects_incomplete() -> None:
    from benchmark.posteligibility.schemas import CompletionReport

    inc = CompletionReport(
        artifact="completeness_gate", expected_cells=4, present_cells=2,
        missing_cells=(("fake-rc-000", "arm_b"),), complete=False,
    )
    with pytest.raises(PostEligibilityStopError) as excinfo:
        verify_completion(inc)
    assert excinfo.value.token == STOP_MISSING_RAW_EVIDENCE
