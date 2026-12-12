"""Tests for the independent scorer (B09)."""
from __future__ import annotations

from benchmark.posteligibility.opws import DeterministicSyntheticEvaluator
from benchmark.posteligibility.schemas import FAIL, PASS, OpwsEvidence
from benchmark.posteligibility.scorer import (
    score_frame,
    score_one,
    score_one_independent,
    score_robust,
    score_strict,
    score_with_independent_agreement,
)


def _evidence(
    changed: list[list[str]] | None = None,
    unchanged: list[list[str]] | None = None,
) -> OpwsEvidence:
    return DeterministicSyntheticEvaluator().evaluate(
        task_id="fake-rc-000",
        arm="arm_a",
        editable_files=["a.py"],
        changed_node_ids=["c1"],
        unchanged_node_ids=["u1"],
        changed_outcomes=changed or [[PASS] * 3],
        unchanged_outcomes=unchanged or [[PASS] * 3],
    )


def test_robust_and_strict_all_pass() -> None:
    ev = _evidence()
    assert score_robust(ev.groups) is True
    assert score_strict(ev.groups) is True


def test_robust_fails_changed_node() -> None:
    ev = _evidence(changed=[[FAIL] * 3])
    assert score_robust(ev.groups) is False
    assert score_strict(ev.groups) is False


def test_robust_forgives_single_unchanged_failure() -> None:
    ev = _evidence(unchanged=[[PASS, FAIL, PASS]])
    assert score_robust(ev.groups) is True  # 1/3 failure forgiven
    assert score_strict(ev.groups) is False  # strict fails on any


def test_robust_fails_unchanged_2_of_3() -> None:
    ev = _evidence(unchanged=[[PASS, FAIL, FAIL]])
    assert score_robust(ev.groups) is False


def test_robust_fails_short_unchanged() -> None:
    ev = _evidence(unchanged=[[PASS]])
    assert score_robust(ev.groups) is False  # fewer than 2 outcomes => robust fails
    assert score_strict(ev.groups) is True  # strict only counts non-passing outcomes


def test_independent_implementations_agree() -> None:
    for changed in ([[PASS] * 3], [[FAIL] * 3], [[PASS, FAIL, PASS]]):
        for unchanged in ([[PASS] * 3], [[PASS, FAIL, PASS]], [[PASS, FAIL, FAIL]]):
            ev = _evidence(changed=changed, unchanged=unchanged)
            primary = score_one(ev)
            ind = score_one_independent(ev)
            assert primary.robust == ind.robust
            assert primary.strict == ind.strict
            assert primary.score_sha256 == ind.score_sha256


def test_score_with_independent_agreement() -> None:
    ev = _evidence()
    row = score_with_independent_agreement(ev)
    assert row.robust is True
    assert row.strict is True
    assert len(row.score_sha256) == 64


def test_score_frame_deterministic() -> None:
    evs = {
        ("fake-rc-000", "arm_a"): _evidence(),
        ("fake-rc-000", "arm_b"): _evidence(changed=[[FAIL] * 3]),
    }
    a = score_frame(evs)
    b = score_frame(evs)
    assert {k: v.to_dict() for k, v in a.items()} == {k: v.to_dict() for k, v in b.items()}
