"""Tests for OPWS raw evidence schema + evaluator interface (B07)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.errors import (
    STOP_HASH_DRIFT,
    PostEligibilityStopError,
)
from benchmark.posteligibility.opws import (
    GROUP_CHANGED,
    GROUP_UNCHANGED,
    DeterministicSyntheticEvaluator,
    evidence_group_counts,
    verify_evidence_hash,
)
from benchmark.posteligibility.schemas import FAIL, PASS


def _evaluator() -> DeterministicSyntheticEvaluator:
    return DeterministicSyntheticEvaluator()


def test_evaluator_produces_deterministic_evidence() -> None:
    ev = _evaluator().evaluate(
        task_id="fake-rc-000",
        arm="arm_a",
        editable_files=["saleor/a.py"],
        changed_node_ids=["n1", "n2"],
        unchanged_node_ids=["u1"],
        changed_outcomes=[[PASS] * 3, [FAIL] * 3],
        unchanged_outcomes=[[PASS] * 3],
    )
    ev2 = _evaluator().evaluate(
        task_id="fake-rc-000",
        arm="arm_a",
        editable_files=["saleor/a.py"],
        changed_node_ids=["n1", "n2"],
        unchanged_node_ids=["u1"],
        changed_outcomes=[[PASS] * 3, [FAIL] * 3],
        unchanged_outcomes=[[PASS] * 3],
    )
    assert ev.to_dict() == ev2.to_dict()
    assert ev.evidence_sha256 == ev2.evidence_sha256
    verify_evidence_hash(ev)


def test_evaluator_identity_depends_on_inputs() -> None:
    a = _evaluator().evaluate(
        task_id="fake-rc-000", arm="arm_a", editable_files=["a.py"],
        changed_node_ids=["n1"], unchanged_node_ids=[], changed_outcomes=[[PASS] * 3],
        unchanged_outcomes=[],
    )
    b = _evaluator().evaluate(
        task_id="fake-rc-000", arm="arm_a", editable_files=["b.py"],
        changed_node_ids=["n1"], unchanged_node_ids=[], changed_outcomes=[[PASS] * 3],
        unchanged_outcomes=[],
    )
    assert a.identity != b.identity


def test_evaluator_mismatched_lengths_raises() -> None:
    with pytest.raises(ValueError):
        _evaluator().evaluate(
            task_id="fake-rc-000", arm="arm_a", editable_files=["a.py"],
            changed_node_ids=["n1", "n2"], unchanged_node_ids=[],
            changed_outcomes=[[PASS] * 3], unchanged_outcomes=[],
        )


def test_group_counts() -> None:
    ev = _evaluator().evaluate(
        task_id="fake-rc-000", arm="arm_a", editable_files=["a.py"],
        changed_node_ids=["n1"], unchanged_node_ids=["u1"],
        changed_outcomes=[[PASS] * 3], unchanged_outcomes=[[PASS] * 3],
    )
    counts = evidence_group_counts(ev)
    assert counts[GROUP_CHANGED] == 1
    assert counts[GROUP_UNCHANGED] == 1


def test_evidence_hash_drift_detected() -> None:
    ev = _evaluator().evaluate(
        task_id="fake-rc-000", arm="arm_a", editable_files=["a.py"],
        changed_node_ids=["n1"], unchanged_node_ids=[], changed_outcomes=[[PASS] * 3],
        unchanged_outcomes=[],
    )
    from benchmark.posteligibility.schemas import OpwsEvidence

    tampered = OpwsEvidence(
        task_id=ev.task_id, arm=ev.arm, identity=ev.identity, groups=ev.groups,
        evidence_sha256="0" * 64,
    )
    with pytest.raises(PostEligibilityStopError) as excinfo:
        verify_evidence_hash(tampered)
    assert excinfo.value.token == STOP_HASH_DRIFT
