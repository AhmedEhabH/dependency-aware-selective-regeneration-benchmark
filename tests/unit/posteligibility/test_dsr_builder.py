"""Tests for the generic deterministic DSR builder (D08)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.dsr_builder import (
    RuleResult,
    StageConfig,
    build_stage_dsr,
    write_dsr_json,
)
from benchmark.posteligibility.dsr_reason_codes import STAGE_U02
from benchmark.posteligibility.dsr_schema import (
    ExclusionRecord,
    ReproductionSpec,
    SelectionRuleRef,
    SelectorBlindProof,
)
from benchmark.posteligibility.dsr_validate import ConservationError


def _rule() -> SelectionRuleRef:
    return SelectionRuleRef(
        rule_kind="PREDICATE_FILTER",
        code_path="benchmark/posteligibility/adapters/frozen_u02_rule.py",
        code_sha256="1" * 64,
        function="apply",
        parameters={"keep": "candidate"},
        rule_text_or_canonical_spec="keep candidate tasks",
        frozen_commit="629eb900",
        frozen_tag="wp2-m17-v1-real-oracle-kit-2026-10-03",
        frozen_at="2026-10-03",
        chronology_status="PRE_OUTCOME",
    )


def _excl(task_id: str) -> ExclusionRecord:
    return ExclusionRecord(
        task_id=task_id,
        primary_reason_code="NO_CHANGED_TEST_EVIDENCE",
        secondary_reason_codes=(),
        evidence_locator="census",
        deterministic_rule_id="frozen-u02-rule",
    )


def _config() -> StageConfig:
    return StageConfig(
        stage_id=STAGE_U02,
        stage_role="TEST_EVIDENCE_FRAME",
        stage_title="Main to test-evidence frame",
        scientific_purpose="select tasks with changed test evidence",
        scientific_basis_source="research/wp2/wp2_saleor_main297_census_2026-09-22.json",
        input_artifact_path="research/wp1b/wp1b_main_297_manifest.json",
        input_artifact_sha256="0" * 64,
        reproduction=ReproductionSpec(
            command="python -m benchmark.posteligibility.cli build-u02",
            expected_output_sha256="",
            software_identity="selective-regen-benchmark",
            source_commit="186ca7cc",
        ),
    )


def test_builds_valid_stage_dsr():
    rec = build_stage_dsr(
        config=_config(),
        input_ids=["a", "b", "c", "d"],
        rule_result=RuleResult(
            included_ids=("a", "c", "d"),
            exclusions=(_excl("b"),),
            selection_rule=_rule(),
            output_artifact_path="research/wp2/m17_v1/dsr/out.json",
            output_artifact_sha256="2" * 64,
        ),
        evidence_map={"b": ("evidence/b.json", "3" * 64)},
    )
    assert rec.stage_id == STAGE_U02
    assert rec.conservation is not None
    assert rec.conservation.passed
    assert rec.input_population.n == 4
    assert rec.output_population.n == 3
    assert rec.artifact_sha256 == rec.compute_self_hash()


def test_builder_is_deterministic():
    kwargs = dict(
        config=_config(),
        input_ids=["a", "b", "c", "d"],
        rule_result=RuleResult(
            included_ids=("a", "c", "d"),
            exclusions=(_excl("b"),),
            selection_rule=_rule(),
            output_artifact_path="research/wp2/m17_v1/dsr/out.json",
            output_artifact_sha256="2" * 64,
        ),
        evidence_map={"b": ("evidence/b.json", "3" * 64)},
    )
    a = build_stage_dsr(**kwargs)  # type: ignore[arg-type]
    b = build_stage_dsr(**kwargs)  # type: ignore[arg-type]
    assert a.to_json() == b.to_json()
    assert a.artifact_sha256 == b.artifact_sha256


def test_conservation_mismatch_fails_closed():
    from benchmark.posteligibility.dsr_reason_codes import (
        DsrReasonCodeError,
    )

    # excluded task not in input -> conservation error (unknown id) or reason error
    with pytest.raises((ConservationError, DsrReasonCodeError)):
        build_stage_dsr(
            config=_config(),
            input_ids=["a", "c"],
            rule_result=RuleResult(
                included_ids=("a",),
                exclusions=(_excl("b"),),
                selection_rule=_rule(),
                output_artifact_path="out.json",
                output_artifact_sha256="2" * 64,
            ),
            evidence_map={"b": ("evidence/b.json", "3" * 64)},
        )


def test_evidence_map_enriches_exclusion(tmp_path):
    rec = build_stage_dsr(
        config=_config(),
        input_ids=["a", "b"],
        rule_result=RuleResult(
            included_ids=("a",),
            exclusions=(_excl("b"),),
            selection_rule=_rule(),
            output_artifact_path="out.json",
            output_artifact_sha256="2" * 64,
        ),
        evidence_map={"b": ("evidence/b.json", "3" * 64)},
    )
    ex = rec.exclusions[0]
    assert ex.evidence_path == "evidence/b.json"
    assert ex.evidence_sha256 == "3" * 64


def test_selector_leak_fails_closed():
    from benchmark.posteligibility.dsr_firewall import SelectorLeakageError

    cfg = _config()
    cfg = StageConfig(
        stage_id=cfg.stage_id,
        stage_role=cfg.stage_role,
        stage_title=cfg.stage_title,
        scientific_purpose=cfg.scientific_purpose,
        scientific_basis_source=cfg.scientific_basis_source,
        input_artifact_path="research/wp1a/sip_rmcss_per_task_predictions.json",
        input_artifact_sha256=cfg.input_artifact_sha256,
        reproduction=cfg.reproduction,
    )
    with pytest.raises(SelectorLeakageError):
        build_stage_dsr(
            config=cfg,
            input_ids=["a"],
            rule_result=RuleResult(
                included_ids=("a",),
                exclusions=(),
                selection_rule=_rule(),
                output_artifact_path="out.json",
                output_artifact_sha256="2" * 64,
            ),
            evidence_map={},
        )


def test_write_dsr_json_is_deterministic(tmp_path):
    rec = build_stage_dsr(
        config=_config(),
        input_ids=["a", "b", "c"],
        rule_result=RuleResult(
            included_ids=("a", "c"),
            exclusions=(_excl("b"),),
            selection_rule=_rule(),
            output_artifact_path="out.json",
            output_artifact_sha256="2" * 64,
        ),
        evidence_map={"b": ("evidence/b.json", "3" * 64)},
    )
    p = tmp_path / "dsr.json"
    h1 = write_dsr_json(rec, str(p))
    h2 = write_dsr_json(rec, str(p))
    assert h1 == h2
    assert h1 == rec.artifact_sha256


def test_builder_requires_selector_blind_when_configured():
    from benchmark.posteligibility.dsr_schema import DsrSchemaError

    cfg = _config()
    cfg = StageConfig(
        stage_id=cfg.stage_id,
        stage_role=cfg.stage_role,
        stage_title=cfg.stage_title,
        scientific_purpose=cfg.scientific_purpose,
        scientific_basis_source=cfg.scientific_basis_source,
        input_artifact_path=cfg.input_artifact_path,
        input_artifact_sha256=cfg.input_artifact_sha256,
        require_selector_blind=True,
        selector_blind=SelectorBlindProof(required=True, verified=False),
        reproduction=cfg.reproduction,
    )
    with pytest.raises(DsrSchemaError):
        build_stage_dsr(
            config=cfg,
            input_ids=["a", "b"],
            rule_result=RuleResult(
                included_ids=("a",),
                exclusions=(_excl("b"),),
                selection_rule=_rule(),
                output_artifact_path="out.json",
                output_artifact_sha256="2" * 64,
            ),
            evidence_map={"b": ("evidence/b.json", "3" * 64)},
        )


def test_source_registry_hash_drift_fails_closed():
    from benchmark.posteligibility.errors import PostEligibilityStopError

    registry = {
        "topics": {
            "main_297_membership": {
                "sha256": {
                    "research/wp1b/wp1b_main_297_manifest.json": "deadbeef" * 8
                }
            }
        }
    }
    with pytest.raises(PostEligibilityStopError) as exc:
        build_stage_dsr(
            config=_config(),
            input_ids=["a", "b"],
            rule_result=RuleResult(
                included_ids=("a",),
                exclusions=(_excl("b"),),
                selection_rule=_rule(),
                output_artifact_path="out.json",
                output_artifact_sha256="2" * 64,
            ),
            evidence_map={"b": ("evidence/b.json", "3" * 64)},
            source_registry=registry,  # type: ignore[arg-type]
        )
    assert "STOP_DSR_SOURCE_HASH_DRIFT" in str(exc.value)


def test_source_registry_matching_hash_passes():
    registry = {
        "topics": {
            "main_297_membership": {
                "sha256": {
                    "research/wp1b/wp1b_main_297_manifest.json": "0" * 64
                }
            }
        }
    }
    rec = build_stage_dsr(
        config=_config(),
        input_ids=["a", "b", "c"],
        rule_result=RuleResult(
            included_ids=("a", "c"),
            exclusions=(_excl("b"),),
            selection_rule=_rule(),
            output_artifact_path="out.json",
            output_artifact_sha256="2" * 64,
        ),
        evidence_map={"b": ("evidence/b.json", "3" * 64)},
        source_registry=registry,  # type: ignore[arg-type]
    )
    assert rec.conservation is not None and rec.conservation.passed
