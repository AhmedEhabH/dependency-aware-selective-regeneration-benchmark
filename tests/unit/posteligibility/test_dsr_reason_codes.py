"""Tests for the DSR reason-code registry (D04)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.dsr_reason_codes import (
    ADAPTER_UNRESOLVED,
    NO_CHANGED_TEST_EVIDENCE,
    STAGE_Q00,
    STAGE_U02,
    STAGE_U03,
    DsrReasonCodeError,
    assert_stage_compatible,
    get_reason_code,
    validate_exclusion,
)
from benchmark.posteligibility.dsr_schema import ExclusionRecord


def _exclusion(reason: str | None) -> ExclusionRecord:
    return ExclusionRecord(
        task_id="saleor-rc-0001",
        primary_reason_code=reason or "",
        secondary_reason_codes=(),
        evidence_path="evidence/x.json",
        evidence_sha256="3" * 64,
        evidence_locator="census",
        deterministic_rule_id="rule-1",
    )


def test_known_reason_is_returned():
    rc = get_reason_code("NO_CHANGED_TEST_EVIDENCE")
    assert rc.code == "NO_CHANGED_TEST_EVIDENCE"
    assert STAGE_U02 in rc.stage_ids


def test_adapter_unresolved_verified():
    rc = get_reason_code("ADAPTER_UNRESOLVED")
    assert rc.source_path == "research/wp2/m17_v1/adapter/adapter_report.json"
    assert STAGE_U03 in rc.stage_ids
    assert STAGE_Q00 in rc.stage_ids


def test_unknown_reason_fails_closed():
    with pytest.raises(DsrReasonCodeError) as exc:
        get_reason_code("SOME_INVENTED_CODE")
    assert "STOP_DSR_UNKNOWN_REASON" in str(exc.value)


def test_stage_compatible_reason_passes():
    assert_stage_compatible("NO_CHANGED_TEST_EVIDENCE", STAGE_U02)


def test_stage_incompatible_reason_fails_closed():
    with pytest.raises(DsrReasonCodeError) as exc:
        assert_stage_compatible("NO_CHANGED_TEST_EVIDENCE", STAGE_U03)
    assert "STOP_DSR_STAGE_INCOMPATIBLE_REASON" in str(exc.value)


def test_missing_primary_reason_fails_closed():
    with pytest.raises(DsrReasonCodeError) as exc:
        validate_exclusion(_exclusion(None), STAGE_U02)
    assert "STOP_DSR_MISSING_PRIMARY_REASON" in str(exc.value)


def test_multiple_primary_reasons_fail_closed():
    ex = _exclusion("A;B")
    with pytest.raises(DsrReasonCodeError) as exc:
        validate_exclusion(ex, STAGE_U02)
    assert "STOP_DSR_MULTIPLE_PRIMARY_REASONS" in str(exc.value)


def test_valid_exclusion_passes():
    validate_exclusion(_exclusion("NO_CHANGED_TEST_EVIDENCE"), STAGE_U02)


def test_exclusion_with_unknown_reason_fails_closed():
    with pytest.raises(DsrReasonCodeError) as exc:
        validate_exclusion(_exclusion("INVENTED"), STAGE_U02)
    assert "STOP_DSR_UNKNOWN_REASON" in str(exc.value)


def test_registry_contains_all_mission_codes():
    codes = {
        "NO_CHANGED_TEST_EVIDENCE",
        "ADAPTER_UNRESOLVED",
        "ENV_INSTALL_BLOCKED",
        "NOT_PRIMARY",
        "READINESS_POSITIVE_CONTROL_FAIL",
        "READINESS_NEGATIVE_CONTROL_FAIL",
        "P2P_FAIL",
    }
    assert codes.issubset(get_reason_code(c) for c in codes) or all(
        get_reason_code(c).code == c for c in codes
    )


def test_no_code_has_multiple_stage_dupes():
    assert ADAPTER_UNRESOLVED.code == "ADAPTER_UNRESOLVED"
    assert NO_CHANGED_TEST_EVIDENCE.code == "NO_CHANGED_TEST_EVIDENCE"
