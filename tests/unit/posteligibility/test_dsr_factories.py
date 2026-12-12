"""Tests for the future DSR factories (D16)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.dsr_builder import RuleResult
from benchmark.posteligibility.dsr_factories import (
    FUTURE_STAGES,
    FutureDsrError,
    FutureStageConfig,
    assert_no_prohibited_outcome_input,
    build_future_stage,
)
from benchmark.posteligibility.dsr_schema import ExclusionRecord, SelectionRuleRef


def _rule() -> SelectionRuleRef:
    return SelectionRuleRef(
        rule_kind="READINESS_RULE",
        code_path="benchmark/posteligibility/future_readiness_rule.py",
        code_sha256="1" * 64,
        function="apply",
        parameters={},
        rule_text_or_canonical_spec="future frozen readiness rule",
        frozen_commit="future-commit",
        frozen_at="",
        chronology_status="OUTCOME_INDEPENDENT",
    )


def _config(stage_id: str, **overrides: object) -> FutureStageConfig:
    kwargs = dict(
        stage_id=stage_id,
        stage_role="READY",
        stage_title="t",
        scientific_purpose="p",
        scientific_basis_source="basis",
        input_artifact_path="future/input.json",
        input_artifact_sha256="0" * 64,
    )
    kwargs.update(overrides)
    return FutureStageConfig(**kwargs)  # type: ignore[arg-type]


def test_future_stages_registered():
    assert {
        "DSR_U04_ENV_EXECUTABLE",
        "DSR_U05_PRIMARY_ELIGIBLE",
        "DSR_U06_READY",
        "DSR_U07_OPWS_ANALYSIS_CENSUS",
    } == FUTURE_STAGES


def test_builds_readable_future_dsr():
    rec = build_future_stage(
        config=_config("DSR_U06_READY", require_selector_blind=True),
        input_ids=["a", "b"],
        rule_result=RuleResult(
            included_ids=("a",),
            exclusions=(
                ExclusionRecord(
                    task_id="b",
                    primary_reason_code="NOT_READY_NEGATIVE_CONTROL_INVALID",
                    secondary_reason_codes=(),
                    evidence_locator="readiness",
                    deterministic_rule_id="future-rule",
                ),
            ),
            selection_rule=_rule(),
            output_artifact_path="future/out.json",
            output_artifact_sha256="2" * 64,
        ),
        evidence_map={"b": ("evidence/b.json", "3" * 64)},
    )
    assert rec.stage_id == "DSR_U06_READY"
    assert rec.conservation is not None and rec.conservation.passed
    assert rec.selector_blind.verified  # READY requires blind proof


def test_readable_future_stage_does_not_require_blind():
    rec = build_future_stage(
        config=_config("DSR_U04_ENV_EXECUTABLE"),
        input_ids=["a"],
        rule_result=RuleResult(
            included_ids=("a",),
            exclusions=(),
            selection_rule=_rule(),
            output_artifact_path="future/out.json",
            output_artifact_sha256="2" * 64,
        ),
        evidence_map={},
    )
    assert rec.stage_id == "DSR_U04_ENV_EXECUTABLE"


def test_prohibited_v1_outcome_path_fails_closed():
    with pytest.raises(FutureDsrError):
        assert_no_prohibited_outcome_input(["research/wp2/m15r_v1/opws/opws.json"])


def test_prohibited_selector_path_fails_closed():
    with pytest.raises(FutureDsrError):
        assert_no_prohibited_outcome_input(["research/wp1a/sip_rmcss_per_task_predictions.json"])


def test_build_future_rejects_non_future_stage():
    with pytest.raises(FutureDsrError):
        build_future_stage(
            config=_config("DSR_U02_MAIN_TO_TEST_EVIDENCE_FRAME"),
            input_ids=["a"],
            rule_result=RuleResult(
                included_ids=("a",),
                exclusions=(),
                selection_rule=_rule(),
                output_artifact_path="x.json",
                output_artifact_sha256="2" * 64,
            ),
            evidence_map={},
        )


def test_future_stage_rejects_prohibited_input_path():
    with pytest.raises(FutureDsrError):
        build_future_stage(
            config=_config("DSR_U06_READY", input_artifact_path="research/wp2/m15r_v1/opws/x.json"),
            input_ids=["a"],
            rule_result=RuleResult(
                included_ids=("a",),
                exclusions=(),
                selection_rule=_rule(),
                output_artifact_path="x.json",
                output_artifact_sha256="2" * 64,
            ),
            evidence_map={},
        )


def test_membership_hash_deterministic():
    from benchmark.posteligibility.dsr_factories import expected_membership_sha

    assert expected_membership_sha(["b", "a"]) == expected_membership_sha(["a", "b"])
