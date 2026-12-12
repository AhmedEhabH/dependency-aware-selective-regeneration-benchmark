"""Tests for READY freeze/immutability (B04)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.errors import (
    STOP_HASH_DRIFT,
    STOP_MEMBERSHIP_MUTATION,
    STOP_SELECTOR_LEAKAGE_BEFORE_READY,
    PostEligibilityStopError,
)
from benchmark.posteligibility.readiness import build_readiness_record
from benchmark.posteligibility.ready_freeze import (
    assert_frozen,
    assert_membership_unchanged,
    build_ready_manifest,
    freeze_manifest,
    verify_manifest,
)
from benchmark.posteligibility.schemas import ReadinessRecord


def _records(task_ids: list[str] | None = None) -> list[ReadinessRecord]:
    ids = list(task_ids or ("fake-rc-000", "fake-rc-001", "fake-rc-002"))
    return [
        build_readiness_record(t, negative_control_valid=True, positive_control_resolved=True)
        for t in ids
    ]


def test_build_ready_manifest_members_sorted() -> None:
    m = build_ready_manifest(_records())
    assert m.members == ("fake-rc-000", "fake-rc-001", "fake-rc-002")
    assert m.frozen is False


def test_freeze_is_idempotent_and_verifiable() -> None:
    m = freeze_manifest(build_ready_manifest(_records()))
    verify_manifest(m)
    assert m.frozen is True
    m2 = freeze_manifest(m)
    assert m2.hashes == m.hashes


def test_assert_frozen_fails_before_freeze() -> None:
    m = build_ready_manifest(_records())
    with pytest.raises(PostEligibilityStopError) as excinfo:
        assert_frozen(m)
    assert excinfo.value.token == STOP_SELECTOR_LEAKAGE_BEFORE_READY


def test_membership_mutation_detected() -> None:
    m = freeze_manifest(build_ready_manifest(_records()))
    mutated = _records()[:-1]
    with pytest.raises(PostEligibilityStopError) as excinfo:
        assert_membership_unchanged(m, mutated)
    assert excinfo.value.token == STOP_MEMBERSHIP_MUTATION


def test_not_ready_map_mutation_detected() -> None:
    m = freeze_manifest(build_ready_manifest(_records()))
    recs = _records()
    recs[0] = build_readiness_record(
        recs[0].task_id, negative_control_valid=True, positive_control_resolved=False
    )
    with pytest.raises(PostEligibilityStopError) as excinfo:
        assert_membership_unchanged(m, recs)
    assert excinfo.value.token == STOP_MEMBERSHIP_MUTATION


def test_unchanged_membership_passes() -> None:
    m = freeze_manifest(build_ready_manifest(_records()))
    assert_membership_unchanged(m, _records())


def test_hash_drift_detected() -> None:
    m = freeze_manifest(build_ready_manifest(_records()))
    drifted = freeze_manifest(build_ready_manifest(_records()))
    # Corrupt the recorded hash (simulates tampering).
    from benchmark.posteligibility.schemas import ReadyManifest

    tampered = ReadyManifest(
        artifact=drifted.artifact,
        version=drifted.version,
        members=drifted.members,
        not_ready=drifted.not_ready,
        membership_sha256=drifted.membership_sha256,
        frozen=drifted.frozen,
        hashes={"artifact_sha256": "0" * 64},
    )
    with pytest.raises(PostEligibilityStopError) as excinfo:
        verify_manifest(tampered)
    assert excinfo.value.token == STOP_HASH_DRIFT
    assert m.hashes["artifact_sha256"] != tampered.hashes["artifact_sha256"]
