"""Tests for selector-blind readiness (B03)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.errors import (
    STOP_SELECTOR_LEAKAGE_BEFORE_READY,
    PostEligibilityStopError,
)
from benchmark.posteligibility.readiness import (
    NOT_READY_NEGATIVE_CONTROL_INVALID,
    NOT_READY_POSITIVE_NOT_RESOLVED,
    READY,
    assert_selector_blind,
    build_readiness_record,
    is_ready,
)


def test_ready_requires_both_controls() -> None:
    rec = build_readiness_record(
        "fake-rc-000", negative_control_valid=True, positive_control_resolved=True
    )
    assert rec.decision == READY
    assert is_ready(rec)


def test_not_ready_negative_control_invalid() -> None:
    rec = build_readiness_record(
        "fake-rc-000", negative_control_valid=False, positive_control_resolved=True
    )
    assert rec.decision == NOT_READY_NEGATIVE_CONTROL_INVALID
    assert not is_ready(rec)


def test_not_ready_positive_not_resolved_none() -> None:
    rec = build_readiness_record(
        "fake-rc-000", negative_control_valid=True, positive_control_resolved=None
    )
    assert rec.decision == NOT_READY_POSITIVE_NOT_RESOLVED
    assert not is_ready(rec)


def test_not_ready_positive_false() -> None:
    rec = build_readiness_record(
        "fake-rc-000", negative_control_valid=True, positive_control_resolved=False
    )
    assert rec.decision == NOT_READY_POSITIVE_NOT_RESOLVED


def test_deterministic() -> None:
    a = build_readiness_record(
        "fake-rc-000", negative_control_valid=True, positive_control_resolved=True
    )
    b = build_readiness_record(
        "fake-rc-000", negative_control_valid=True, positive_control_resolved=True
    )
    assert a.to_dict() == b.to_dict()


def test_selector_leakage_detected() -> None:
    with pytest.raises(PostEligibilityStopError) as excinfo:
        assert_selector_blind({"predicted_set": ["saleor/a.py"]})
    assert excinfo.value.token == STOP_SELECTOR_LEAKAGE_BEFORE_READY


def test_selector_leakage_arm_detected() -> None:
    with pytest.raises(PostEligibilityStopError):
        assert_selector_blind({"arm_a_scope": ["a.py"]})


def test_selector_blind_payload_ok() -> None:
    assert_selector_blind({"negative_control_valid": True, "tree_sha": "abc"})
