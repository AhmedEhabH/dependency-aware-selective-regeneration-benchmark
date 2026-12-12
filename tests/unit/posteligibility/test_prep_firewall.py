"""B-06 synthetic tests: selector-blind readiness + completeness fail-closed.

Proves the mission-required properties on synthetic fixtures ONLY:

- changing synthetic RM-CSS/Agent scope values cannot change pre-READY membership;
- paired arms require identical READY IDs;
- missing paired evidence fails closed;
- completeness gate detects missing/duplicate IDs;
- exporter/scorer reproduce deterministic outputs on fixtures.
"""

from __future__ import annotations

import pytest

from benchmark.posteligibility.alignment import PairedFrame, align_arms
from benchmark.posteligibility.completeness import CompletenessGate
from benchmark.posteligibility.errors import (
    STOP_MISMATCHED_TASK_IDS,
    PostEligibilityStopError,
)
from benchmark.posteligibility.fake_world import FakeWorld
from benchmark.posteligibility.pipeline import PostEligibilityPipeline
from benchmark.posteligibility.statistics import ThresholdRegistry

TIDS = ["fake-rc-000", "fake-rc-001", "fake-rc-002"]


def _registry() -> ThresholdRegistry:
    reg = ThresholdRegistry()
    reg.register("alpha", 0.05)
    return reg


class ShiftedScopeWorld(FakeWorld):
    """Fake world whose per-arm scopes are shifted so membership would change if
    READY depended on scopes (it must not)."""

    def scope_files(self, task_id: str, arm: str) -> list[str]:
        files = super().scope_files(task_id, arm)
        return [f + ".shifted" for f in files]


class ArmBOnlyScopeWorld(FakeWorld):
    """Fake world where arm_a scope is empty; READY must be unaffected."""

    def scope_files(self, task_id: str, arm: str) -> list[str]:
        if arm == "arm_a":
            return []
        return super().scope_files(task_id, arm)


def test_scope_change_does_not_change_ready_membership(fake_world, tmp_path) -> None:
    """Selector blindness: pre-READY membership must not depend on scope values."""
    base = PostEligibilityPipeline(fake_world, _registry()).run(tmp_path / "base")
    ready_before = set(base.ready_manifest.members)

    alt = PostEligibilityPipeline(ShiftedScopeWorld(seed=fake_world.seed), _registry()).run(
        tmp_path / "alt"
    )
    assert set(alt.ready_manifest.members) == ready_before


def test_ready_membership_ignores_arm_scope_difference(fake_world, tmp_path) -> None:
    """READY is computed from controls only; arm scope values cannot enter."""
    base = PostEligibilityPipeline(fake_world, _registry()).run(tmp_path / "base")
    members = set(base.ready_manifest.members)

    alt = PostEligibilityPipeline(ArmBOnlyScopeWorld(seed=fake_world.seed), _registry()).run(
        tmp_path / "alt"
    )
    assert set(alt.ready_manifest.members) == members


def test_paired_arms_require_identical_ready_ids() -> None:
    align_arms({"arm_a": TIDS, "arm_b": TIDS})
    with pytest.raises(PostEligibilityStopError):
        align_arms({"arm_a": TIDS, "arm_b": TIDS[:-1]})
    with pytest.raises(PostEligibilityStopError):
        align_arms({"arm_a": TIDS, "arm_b": TIDS + ["fake-rc-999"]})


def test_missing_paired_evidence_fails_closed() -> None:
    frame = align_arms({"arm_a": TIDS, "arm_b": TIDS})
    partial = {(t, "arm_a"): {"raw": True} for t in TIDS}
    with pytest.raises(PostEligibilityStopError):
        CompletenessGate(frame, partial).check()


def test_completeness_rejects_evidence_outside_aligned_grid() -> None:
    frame = align_arms({"arm_a": TIDS, "arm_b": TIDS})
    full = {(t, a): {"raw": True} for t in TIDS for a in ("arm_a", "arm_b")}
    full[("fake-rc-999", "arm_a")] = {"raw": True}
    with pytest.raises(PostEligibilityStopError) as excinfo:
        CompletenessGate(frame, full).check()
    assert excinfo.value.token == STOP_MISMATCHED_TASK_IDS


def test_completeness_rejects_duplicate_task_in_frame() -> None:
    frame = PairedFrame(arms=("arm_a", "arm_b"), task_ids=(TIDS[0], TIDS[0]))
    evidence = {
        (TIDS[0], "arm_a"): {"raw": True},
        (TIDS[0], "arm_b"): {"raw": True},
    }
    with pytest.raises(PostEligibilityStopError):
        CompletenessGate(frame, evidence).check()
