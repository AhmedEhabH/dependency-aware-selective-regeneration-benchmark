"""Tests for the selector-blindness firewall (D06)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.dsr_firewall import (
    PRE_READY_STAGES,
    SelectorLeakageError,
    allowed_provenance_path,
    assert_path_allowed,
    env_forbidden_paths,
    forbidden_paths,
    guarded_open,
    normalize,
)
from benchmark.posteligibility.dsr_reason_codes import STAGE_U02

PRE_READY = STAGE_U02


def test_synthetic_selector_path_read_fails_closed():
    with pytest.raises(SelectorLeakageError):
        assert_path_allowed(
            "research/wp1a/sip_rmcss_per_task_predictions.json", stage_id=PRE_READY
        )


def test_agent_prediction_path_fails_closed():
    with pytest.raises(SelectorLeakageError):
        assert_path_allowed(
            "research/wp1b/main-297-2026-09-22/wp1b_agent_predictions.json",
            stage_id=PRE_READY,
        )


def test_allowed_provenance_artifact_passes():
    assert allowed_provenance_path(
        "research/wp2/wp2_saleor_main297_census_2026-09-22.json", stage_id=PRE_READY
    )


def test_forbidden_fragment_keyword_fails_closed():
    with pytest.raises(SelectorLeakageError):
        assert_path_allowed(
            "some/other/path/wp1b_agent_predictions.json", stage_id=PRE_READY
        )


def test_extra_forbidden_injection_fails_closed():
    with pytest.raises(SelectorLeakageError):
        assert_path_allowed(
            "future/selector_output.json",
            stage_id=PRE_READY,
            extra_forbidden=("future/selector_output.json",),
        )


def test_env_forbidden_paths_injection(monkeypatch):
    monkeypatch.setenv("M17_DSR_FORBIDDEN_PATHS", "a.json,b.json")
    assert env_forbidden_paths() == ["a.json", "b.json"]


def test_env_forbidden_paths_empty():
    assert env_forbidden_paths() == []


def test_guarded_open_fails_on_selector_path():
    with pytest.raises(SelectorLeakageError):
        guarded_open(
            "research/wp1b/main-297-2026-09-22/agent_run_records.jsonl",
            stage_id=PRE_READY,
        )


def test_guarded_open_allows_provenance():
    guarded_open("research/wp2/wp2_oracle_confirmation_selection_2026-09-22.json", stage_id=PRE_READY)


def test_readiness_stage_is_pre_ready():
    assert "DSR_U06_READY" not in PRE_READY_STAGES
    assert "DSR_U05_PRIMARY_ELIGIBLE" in PRE_READY_STAGES


def test_forbidden_registry_is_explicit():
    paths = forbidden_paths()
    assert "research/wp1a/sip_rmcss_per_task_predictions.json" in paths
    assert len(paths) >= 5


def test_normalize_mixed_separators():
    assert normalize("research\\wp1a\\x.json") == "research/wp1a/x.json"
