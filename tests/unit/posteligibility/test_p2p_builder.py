"""Tests for the deterministic P2P builder framework (B02)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.errors import (
    STOP_HASH_DRIFT,
    PostEligibilityStopError,
)
from benchmark.posteligibility.p2p_builder import (
    build_p2p_artifact,
    build_p2p_task_set,
    classify_p2p_node,
    is_stable_pass,
    rebuild_p2p_artifact,
    verify_p2p_artifact,
)
from benchmark.posteligibility.schemas import FAIL, PASS


def _records(task_id: str) -> list[dict[str, object]]:
    return [
        {
            "node_id": f"{task_id}::test_c",
            "parent_outcomes": [FAIL, FAIL, FAIL],
            "target_outcomes": [PASS, PASS, PASS],
        },
        {
            "node_id": f"{task_id}::test_u1",
            "parent_outcomes": [PASS, PASS, PASS],
            "target_outcomes": [PASS, PASS, PASS],
        },
        {
            "node_id": f"{task_id}::test_u2",
            "parent_outcomes": [PASS, PASS, FAIL],
            "target_outcomes": [PASS, PASS, PASS],
        },
    ]


def test_is_stable_pass() -> None:
    assert is_stable_pass([PASS, PASS, PASS])
    assert not is_stable_pass([PASS, PASS, FAIL])
    assert not is_stable_pass([])
    assert not is_stable_pass([FAIL, FAIL, FAIL])


def test_classify_p2p_node() -> None:
    assert classify_p2p_node([PASS] * 3, [PASS] * 3) == "STABLE_P2P"
    assert classify_p2p_node([FAIL] * 3, [PASS] * 3) == "NOT_STABLE_P2P"
    assert classify_p2p_node([PASS, PASS, FAIL], [PASS] * 3) == "NOT_STABLE_P2P"


def test_build_p2p_task_set_only_stable() -> None:
    ts = build_p2p_task_set("fake-rc-000", _records("fake-rc-000"))
    assert ts.node_ids == ("fake-rc-000::test_u1",)
    assert ts.defined is True


def test_build_p2p_task_set_undefined_when_empty() -> None:
    ts = build_p2p_task_set("fake-rc-001", [])
    assert ts.defined is False
    assert ts.node_ids == ()


def test_build_p2p_artifact_membership_and_hash() -> None:
    art = build_p2p_artifact(
        tasks=[build_p2p_task_set("fake-rc-000", _records("fake-rc-000"))],
        scope="fake-world",
    )
    assert art.membership["STABLE_P2P"] == ("fake-rc-000",)
    assert len(art.hashes["artifact_sha256"]) == 64
    assert verify_p2p_artifact(art)["all_pass"]


def test_build_p2p_artifact_deterministic() -> None:
    a1 = build_p2p_artifact(
        tasks=[build_p2p_task_set("fake-rc-000", _records("fake-rc-000"))], scope="fake-world"
    )
    a2 = build_p2p_artifact(
        tasks=[build_p2p_task_set("fake-rc-000", _records("fake-rc-000"))], scope="fake-world"
    )
    assert a1.to_dict() == a2.to_dict()
    assert a1.hashes == a2.hashes


def test_rebuild_p2p_artifact_reproduces() -> None:
    recs = _records("fake-rc-000")
    art = build_p2p_artifact(tasks=[build_p2p_task_set("fake-rc-000", recs)], scope="fake-world")
    rebuilt = rebuild_p2p_artifact(art, {"fake-rc-000": recs})
    assert rebuilt.membership == art.membership


def test_rebuild_detects_evidence_drift() -> None:
    recs = _records("fake-rc-000")
    art = build_p2p_artifact(tasks=[build_p2p_task_set("fake-rc-000", recs)], scope="fake-world")
    drifted = [
        {
            "node_id": f"{n}",
            "parent_outcomes": [FAIL] * 3,
            "target_outcomes": [FAIL] * 3,
        }
        for n in ("fake-rc-000::test_u1",)
    ]
    with pytest.raises(PostEligibilityStopError) as excinfo:
        rebuild_p2p_artifact(art, {"fake-rc-000": drifted})
    assert excinfo.value.token == STOP_HASH_DRIFT


def test_verify_p2p_artifact_defined_consistency() -> None:
    art = build_p2p_artifact(tasks=[], scope="fake-world")
    assert verify_p2p_artifact(art)["all_pass"]
