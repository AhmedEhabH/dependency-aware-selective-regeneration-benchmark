"""Tests for the conservation validator (D05)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.dsr_schema import ExclusionRecord
from benchmark.posteligibility.dsr_validate import (
    ConservationError,
    check_output_deterministic,
    ordered_membership_sha256,
    validate_conservation,
)
from benchmark.posteligibility.hashing import canonical_sha256


def _excl(task_id: str) -> ExclusionRecord:
    return ExclusionRecord(
        task_id=task_id,
        primary_reason_code="NO_CHANGED_TEST_EVIDENCE",
        secondary_reason_codes=(),
        evidence_path=f"evidence/{task_id}.json",
        evidence_sha256="3" * 64,
        evidence_locator="census",
        deterministic_rule_id="rule-1",
    )


def test_input_equals_included_plus_excluded():
    proof = validate_conservation(
        input_ids=["a", "b", "c", "d"],
        included_ids=["a", "c"],
        excluded=[_excl("b"), _excl("d")],
    )
    assert proof.n_input == 4
    assert proof.n_included == 2
    assert proof.n_excluded == 2
    assert proof.no_missing and proof.no_duplicates and proof.no_overlap
    assert proof.passed


def test_duplicate_input_fails_closed():
    with pytest.raises(ConservationError):
        validate_conservation(
            input_ids=["a", "a", "c"],
            included_ids=["a", "c"],
            excluded=[],
        )


def test_duplicate_included_fails_closed():
    with pytest.raises(ConservationError):
        validate_conservation(
            input_ids=["a", "c"],
            included_ids=["a", "a"],
            excluded=[],
        )


def test_missing_input_fails_closed():
    with pytest.raises(ConservationError):
        validate_conservation(
            input_ids=["a", "b"],
            included_ids=["a"],
            excluded=[],
        )


def test_overlap_fails_closed():
    with pytest.raises(ConservationError):
        validate_conservation(
            input_ids=["a", "b"],
            included_ids=["a"],
            excluded=[_excl("a")],
        )


def test_output_contains_unknown_id_fails_closed():
    with pytest.raises(ConservationError):
        validate_conservation(
            input_ids=["a"],
            included_ids=["z"],
            excluded=[],
        )


def test_excluded_membership_mismatch_fails_closed():
    with pytest.raises(ConservationError):
        validate_conservation(
            input_ids=["a", "b"],
            included_ids=["a"],
            excluded=[_excl("b")],
            expected_excluded_ids=["c"],
        )


def test_order_is_deterministic():
    a = check_output_deterministic(["b", "a", "c", "a"])
    b = check_output_deterministic(["c", "a", "b", "b"])
    assert a == ["a", "b", "c"]
    assert a == b


def test_membership_hash_deterministic_and_order_independent():
    h1 = ordered_membership_sha256(["b", "a", "c"])
    h2 = ordered_membership_sha256(["c", "a", "b"])
    assert h1 == h2
    assert h1 == canonical_sha256(["a", "b", "c"])


def test_empty_transition_passes():
    proof = validate_conservation(input_ids=[], included_ids=[], excluded=[])
    assert proof.passed
    assert proof.n_input == 0
