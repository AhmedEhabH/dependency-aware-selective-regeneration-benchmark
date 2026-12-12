"""Paired task/arm alignment engine (B06).

Builds the paired task x arm matrix that all downstream analysis consumes. The
engine guarantees identical task identity across arms:
- a task present in one arm but missing in another => ``STOP_MISSING_ARM``;
- a duplicated task id within an arm => ``STOP_DUPLICATE_TASK``;
- arms that do not share the exact same task-id set => ``STOP_MISMATCHED_TASK_IDS``.

The result preserves task alignment: every downstream row is keyed by the
shared task identity and every arm column is present.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from benchmark.posteligibility.errors import (
    STOP_DUPLICATE_TASK,
    STOP_MISMATCHED_TASK_IDS,
    STOP_MISSING_ARM,
    PostEligibilityStopError,
)
from benchmark.posteligibility.hashing import canonical_sha256


@dataclass(frozen=True)
class PairedFrame:
    """Aligned task x arm matrix.

    ``arms`` is the sorted tuple of arm names. ``task_ids`` is the shared sorted
    tuple of task ids. ``cells`` maps ``(task_id, arm)`` to a per-cell value
    (scope, evidence, score, ...). All arms are present for every task.
    """

    arms: tuple[str, ...]
    task_ids: tuple[str, ...]
    cells: dict[tuple[str, str], Any] = field(default_factory=dict)

    def cell(self, task_id: str, arm: str) -> Any:
        return self.cells[(task_id, arm)]

    def has_cell(self, task_id: str, arm: str) -> bool:
        return (task_id, arm) in self.cells

    def to_dict(self) -> dict[str, Any]:
        return {
            "arms": list(self.arms),
            "task_ids": list(self.task_ids),
            "cells": {
                f"{t}|{a}": v
                for (t, a), v in sorted(self.cells.items(), key=lambda kv: (kv[0][0], kv[0][1]))
            },
        }


def align_arms(arm_tasks: dict[str, list[str]]) -> PairedFrame:
    """Deterministically align per-arm task lists into a shared PairedFrame.

    ``arm_tasks`` maps arm name -> task ids observed in that arm. The engine
    requires every arm to carry the exact same task-id set (no extra, no
    missing) and each arm to contain no duplicate task id.

    Returns a frame with empty cells; callers populate cells per
    ``(task_id, arm)`` via :func:`align_cells`.
    """
    if not arm_tasks:
        raise PostEligibilityStopError(STOP_MISSING_ARM, "no arms provided to alignment engine")

    arms = tuple(sorted(arm_tasks))
    per_arm_sets: dict[str, tuple[str, ...]] = {}
    for arm in arms:
        ids = arm_tasks[arm]
        if len(ids) != len(set(ids)):
            dupes = sorted({tid for tid in ids if ids.count(tid) > 1})
            raise PostEligibilityStopError(
                STOP_DUPLICATE_TASK,
                f"duplicate task ids in arm {arm}: {dupes}",
            )
        per_arm_sets[arm] = tuple(sorted(ids))

    reference = per_arm_sets[arms[0]]
    for arm in arms[1:]:
        if per_arm_sets[arm] != reference:
            missing = sorted(set(reference) - set(per_arm_sets[arm]))
            extra = sorted(set(per_arm_sets[arm]) - set(reference))
            if missing:
                raise PostEligibilityStopError(
                    STOP_MISSING_ARM,
                    f"arm {arm} is missing tasks: {missing}",
                )
            if extra:
                raise PostEligibilityStopError(
                    STOP_MISMATCHED_TASK_IDS,
                    f"arm {arm} has extra task ids: {extra}",
                )
            raise PostEligibilityStopError(
                STOP_MISMATCHED_TASK_IDS,
                f"arm {arm} task ids mismatch the reference arm {arms[0]}",
            )

    cells: dict[tuple[str, str], Any] = {}
    return PairedFrame(arms=arms, task_ids=reference, cells=cells)


def align_cells(frame: PairedFrame, per_cell: dict[tuple[str, str], Any]) -> PairedFrame:
    """Return a new frame with cells populated from ``per_cell``.

    Any cell outside the aligned (task, arm) grid is rejected.
    """
    for key in per_cell:
        if key[0] not in frame.task_ids or key[1] not in frame.arms:
            raise PostEligibilityStopError(
                STOP_MISMATCHED_TASK_IDS,
                f"cell {key} is outside the aligned grid",
            )
    cells = dict(frame.cells)
    cells.update(per_cell)
    return PairedFrame(arms=frame.arms, task_ids=frame.task_ids, cells=cells)


def paired_frame_hash(frame: PairedFrame) -> str:
    """Canonical hash of the aligned grid (used for export/audit checks)."""
    payload = {
        "arms": list(frame.arms),
        "task_ids": list(frame.task_ids),
        "cell_keys": sorted(f"{t}|{a}" for (t, a) in frame.cells),
    }
    return canonical_sha256(payload)
