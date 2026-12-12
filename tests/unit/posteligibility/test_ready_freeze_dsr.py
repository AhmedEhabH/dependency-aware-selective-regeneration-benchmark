"""Tests for READY freeze DSR wiring (D17)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.dsr_builder import RuleResult, build_stage_dsr
from benchmark.posteligibility.dsr_factories import FutureStageConfig, build_future_stage
from benchmark.posteligibility.dsr_schema import (
    SelectionRuleRef,
    SelectorBlindProof,
)
from benchmark.posteligibility.errors import PostEligibilityStopError
from benchmark.posteligibility.hashing import membership_sha256
from benchmark.posteligibility.ready_freeze import (
    build_ready_manifest,
    freeze_manifest,
    require_dsr_u06,
)
from benchmark.posteligibility.schemas import ReadinessRecord


def _ready_record(task_id: str) -> ReadinessRecord:
    return ReadinessRecord(
        task_id=task_id,
        decision="READY",
        negative_control_valid=True,
        positive_control_resolved=True,
    )


def _not_ready_record(task_id: str) -> ReadinessRecord:
    return ReadinessRecord(
        task_id=task_id,
        decision="NOT_READY_NEGATIVE_CONTROL_INVALID",
        negative_control_valid=False,
        positive_control_resolved=None,
    )


def _rule() -> SelectionRuleRef:
    return SelectionRuleRef(
        rule_kind="READINESS_RULE",
        code_path="benchmark/posteligibility/future_readiness_rule.py",
        code_sha256="1" * 64,
        function="apply",
        parameters={},
        rule_text_or_canonical_spec="selector-blind readiness",
        frozen_commit="future",
        frozen_at="",
        chronology_status="OUTCOME_INDEPENDENT",
    )


def _dsr_u06(members: list[str], verified: bool = True) -> object:
    return build_future_stage(
        config=FutureStageConfig(
            stage_id="DSR_U06_READY",
            stage_role="READY",
            stage_title="READY",
            scientific_purpose="p",
            scientific_basis_source="basis",
            input_artifact_path="future/eligibility.json",
            input_artifact_sha256="0" * 64,
            require_selector_blind=True,
        ),
        input_ids=members,
        rule_result=RuleResult(
            included_ids=tuple(members),
            exclusions=(),
            selection_rule=_rule(),
            output_artifact_path="future/ready.json",
            output_artifact_sha256=membership_sha256(members),
        ),
        evidence_map={},
    )


def test_freeze_with_valid_dsr_u06_passes():
    members = ["a", "c"]
    manifest = build_ready_manifest(
        [_ready_record("a"), _ready_record("c"), _not_ready_record("b")]
    )
    dsr = _dsr_u06(members)
    frozen = freeze_manifest(manifest, dsr_u06=dsr)  # type: ignore[arg-type]
    assert frozen.frozen
    assert frozen.members == ("a", "c")


def test_require_dsr_u06_passes():
    manifest = build_ready_manifest([_ready_record("a")])
    require_dsr_u06(_dsr_u06(["a"]), manifest)  # type: ignore[arg-type]


def test_freeze_missing_dsr_still_allowed_for_legacy():
    # Legacy callers (no DSR) may still freeze; the DSR gate applies when a DSR
    # is supplied. Future wiring must use require_dsr_u06.
    manifest = build_ready_manifest([_ready_record("a")])
    frozen = freeze_manifest(manifest)
    assert frozen.frozen


def test_freeze_wrong_stage_id_fails():
    from benchmark.posteligibility.dsr_builder import StageConfig

    manifest = build_ready_manifest([_ready_record("a")])
    rec = build_stage_dsr(
        config=StageConfig(
            stage_id="DSR_U05_PRIMARY_ELIGIBLE",
            stage_role="PRIMARY_ELIGIBLE",
            stage_title="x",
            scientific_purpose="p",
            scientific_basis_source="b",
            input_artifact_path="i.json",
            input_artifact_sha256="0" * 64,
        ),
        input_ids=["a"],
        rule_result=RuleResult(
            included_ids=("a",),
            exclusions=(),
            selection_rule=_rule(),
            output_artifact_path="o.json",
            output_artifact_sha256="2" * 64,
        ),
        evidence_map={},
    )
    with pytest.raises(PostEligibilityStopError) as exc:
        freeze_manifest(manifest, dsr_u06=rec)
    assert "STOP_DSR_SCHEMA_INVALID" in str(exc.value)


def test_freeze_unverified_selector_blind_fails():
    manifest = build_ready_manifest([_ready_record("a")])
    rec = build_future_stage(
        config=FutureStageConfig(
            stage_id="DSR_U06_READY",
            stage_role="READY",
            stage_title="x",
            scientific_purpose="p",
            scientific_basis_source="b",
            input_artifact_path="i.json",
            input_artifact_sha256="0" * 64,
            require_selector_blind=True,
        ),
        input_ids=["a"],
        rule_result=RuleResult(
            included_ids=("a",),
            exclusions=(),
            selection_rule=_rule(),
            output_artifact_path="o.json",
            output_artifact_sha256="2" * 64,
        ),
        evidence_map={},
    )
    # force unverified proof
    rec = rec.__class__.from_dict(
        {
            **rec.to_dict(),
            "selector_blind": SelectorBlindProof(
                required=True, verified=False
            ).to_dict(),
            "artifact_sha256": "",
        }
    )
    with pytest.raises(PostEligibilityStopError) as exc:
        freeze_manifest(manifest, dsr_u06=rec)
    assert "STOP_DSR_SELECTOR_LEAKAGE" in str(exc.value) or "STOP_DSR_SCHEMA_INVALID" in str(exc.value)


def test_freeze_membership_hash_mismatch_fails():
    manifest = build_ready_manifest([_ready_record("a")])
    dsr = _dsr_u06(["a", "z"])  # manifest members = {"a"}, dsr output = {"a","z"}
    with pytest.raises(PostEligibilityStopError) as exc:
        freeze_manifest(manifest, dsr_u06=dsr)  # type: ignore[arg-type]
    assert "STOP_HASH_DRIFT" in str(exc.value)


def test_freeze_conservation_fail_fails():
    from benchmark.posteligibility.dsr_builder import StageConfig

    with pytest.raises(PostEligibilityStopError):
        build_stage_dsr(
            config=StageConfig(
                stage_id="DSR_U06_READY",
                stage_role="READY",
                stage_title="x",
                scientific_purpose="p",
                scientific_basis_source="b",
                input_artifact_path="i.json",
                input_artifact_sha256="0" * 64,
                require_selector_blind=True,
            ),
            input_ids=["a", "b"],
            rule_result=RuleResult(
                included_ids=("a",),
                exclusions=(),
                selection_rule=_rule(),
                output_artifact_path="o.json",
                output_artifact_sha256="2" * 64,
            ),
            evidence_map={},
        )
