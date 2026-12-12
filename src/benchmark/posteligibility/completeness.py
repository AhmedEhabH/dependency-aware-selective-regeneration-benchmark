"""Completeness gate (B08).

The gate verifies that EVERY (task, arm) cell in the aligned paired frame has
raw OPWS evidence before any scoring/analysis may proceed. A missing cell is a
fail-to-pass condition => ``STOP_MISSING_RAW_EVIDENCE``.
"""
from __future__ import annotations

from typing import Any

from benchmark.posteligibility.alignment import PairedFrame
from benchmark.posteligibility.errors import (
    STOP_MISMATCHED_TASK_IDS,
    STOP_MISSING_RAW_EVIDENCE,
    PostEligibilityStopError,
)
from benchmark.posteligibility.hashing import canonical_sha256
from benchmark.posteligibility.schemas import CompletionReport

COMPLETION_ARTIFACT = "completeness_gate"
COMPLETION_VERSION = "posteligibility-completeness-v1"


class CompletenessGate:
    """Verifies that every aligned (task, arm) cell has raw evidence."""

    def __init__(self, frame: PairedFrame, evidence: dict[tuple[str, str], Any]) -> None:
        self._frame = frame
        self._evidence = dict(evidence)

    def check(self) -> CompletionReport:
        if len(self._frame.task_ids) != len(set(self._frame.task_ids)):
            raise PostEligibilityStopError(
                STOP_MISMATCHED_TASK_IDS,
                f"duplicate task ids in frame: {self._frame.task_ids}",
            )
        expected = {
            (task_id, arm)
            for task_id in self._frame.task_ids
            for arm in self._frame.arms
        }
        outside = sorted(set(self._evidence) - expected)
        if outside:
            raise PostEligibilityStopError(
                STOP_MISMATCHED_TASK_IDS,
                f"evidence outside aligned grid: {outside}",
            )
        missing = sorted(expected - set(self._evidence))
        if missing:
            raise PostEligibilityStopError(
                STOP_MISSING_RAW_EVIDENCE,
                f"missing raw evidence for cells: {missing}",
            )
        present = sorted(set(self._evidence) & expected)
        payload = {
            "artifact": COMPLETION_ARTIFACT,
            "version": COMPLETION_VERSION,
            "expected_cells": len(expected),
            "present_cells": len(present),
            "missing_cells": [],
            "complete": True,
        }
        return CompletionReport(
            artifact=COMPLETION_ARTIFACT,
            expected_cells=len(expected),
            present_cells=len(present),
            missing_cells=(),
            complete=True,
            hashes={"artifact_sha256": canonical_sha256(payload)},
        )

    def report_or_stop(self) -> CompletionReport:
        return self.check()


def verify_completion(report: CompletionReport) -> None:
    if not report.complete or report.missing_cells:
        raise PostEligibilityStopError(
            STOP_MISSING_RAW_EVIDENCE,
            "completeness gate not passed",
        )
