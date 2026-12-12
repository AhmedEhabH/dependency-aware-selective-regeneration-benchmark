"""Tests for paired task/arm alignment engine (B06)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.alignment import align_arms, align_cells
from benchmark.posteligibility.errors import (
    STOP_DUPLICATE_TASK,
    STOP_MISMATCHED_TASK_IDS,
    STOP_MISSING_ARM,
    PostEligibilityStopError,
)

TIDS = ["fake-rc-000", "fake-rc-001", "fake-rc-002"]


def test_align_arms_matches_identity() -> None:
    frame = align_arms({"arm_a": TIDS, "arm_b": list(reversed(TIDS))})
    assert frame.task_ids == tuple(sorted(TIDS))
    assert frame.arms == ("arm_a", "arm_b")
    assert frame.cells == {}


def test_align_arms_missing_arm() -> None:
    with pytest.raises(PostEligibilityStopError) as excinfo:
        align_arms({"arm_a": TIDS, "arm_b": TIDS[:-1]})
    assert excinfo.value.token == STOP_MISSING_ARM
    assert excinfo.value.token == STOP_MISSING_ARM


def test_align_arms_no_arms() -> None:
    with pytest.raises(PostEligibilityStopError) as excinfo:
        align_arms({})
    assert excinfo.value.token == STOP_MISSING_ARM


def test_align_arms_duplicate_task() -> None:
    with pytest.raises(PostEligibilityStopError) as excinfo:
        align_arms({"arm_a": TIDS, "arm_b": ["fake-rc-000", "fake-rc-000"]})
    assert excinfo.value.token == STOP_DUPLICATE_TASK


def test_align_arms_mismatched_task_ids() -> None:
    with pytest.raises(PostEligibilityStopError) as excinfo:
        align_arms({"arm_a": TIDS, "arm_b": TIDS + ["fake-rc-999"]})
    assert excinfo.value.token == STOP_MISMATCHED_TASK_IDS


def test_align_cells_fills_and_rejects_outside() -> None:
    frame = align_arms({"arm_a": TIDS, "arm_b": TIDS})
    cells = {("fake-rc-000", "arm_a"): "x"}
    filled = align_cells(frame, cells)
    assert filled.cell("fake-rc-000", "arm_a") == "x"
    with pytest.raises(PostEligibilityStopError) as excinfo:
        align_cells(frame, {("fake-rc-999", "arm_a"): "y"})
    assert excinfo.value.token == STOP_MISMATCHED_TASK_IDS
