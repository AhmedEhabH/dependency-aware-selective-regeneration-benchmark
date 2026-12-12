"""Tests for the DSR flow aggregator + lineage manifest (D09)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.dataset_flow import (
    FlowChainError,
    build_flow_manifest,
    validate_linear_chain,
    write_flow_manifest,
)
from benchmark.posteligibility.dsr_builder import (
    RuleResult,
    StageConfig,
    build_stage_dsr,
)
from benchmark.posteligibility.dsr_schema import (
    ExclusionRecord,
    ReproductionSpec,
    SelectionRuleRef,
)


def _rule() -> SelectionRuleRef:
    return SelectionRuleRef(
        rule_kind="PREDICATE_FILTER",
        code_path="benchmark/posteligibility/adapters/frozen_rule.py",
        code_sha256="1" * 64,
        function="apply",
        parameters={},
        rule_text_or_canonical_spec="keep candidates",
        frozen_commit="629eb900",
        frozen_at="2026-10-03",
        chronology_status="PRE_OUTCOME",
    )


def _config(stage_id: str, role: str, input_path: str) -> StageConfig:
    return StageConfig(
        stage_id=stage_id,
        stage_role=role,
        stage_title=stage_id,
        scientific_purpose="purpose",
        scientific_basis_source="basis",
        input_artifact_path=input_path,
        input_artifact_sha256="0" * 64,
        reproduction=ReproductionSpec(
            command="repro", expected_output_sha256="", software_identity="x", source_commit="c"
        ),
    )


def _excl(task_id: str, reason: str = "NO_CHANGED_TEST_EVIDENCE") -> ExclusionRecord:
    return ExclusionRecord(
        task_id=task_id,
        primary_reason_code=reason,
        secondary_reason_codes=(),
        evidence_locator="census",
        deterministic_rule_id="rule-1",
    )


def _stage(
    stage_id: str,
    role: str,
    input_ids: list[str],
    included: list[str],
    excluded: list[str],
    reason: str = "NO_CHANGED_TEST_EVIDENCE",
) -> object:
    cfg = _config(stage_id, role, f"input_{stage_id}.json")
    # ensure conservation: input_ids == included + excluded
    return build_stage_dsr(
        config=cfg,
        input_ids=input_ids,
        rule_result=RuleResult(
            included_ids=tuple(included),
            exclusions=tuple(_excl(e, reason) for e in excluded),
            selection_rule=_rule(),
            output_artifact_path=f"out_{stage_id}.json",
            output_artifact_sha256="2" * 64,
        ),
        evidence_map={e: (f"ev/{e}.json", "3" * 64) for e in excluded},
    )


def test_linear_chain_validates():
    r1 = _stage("DSR_U01_MAIN_RESERVE_SPLIT", "MAIN_RESERVE_SPLIT", ["a", "b", "c"], ["a", "b", "c"], [])
    r2 = _stage(
        "DSR_U02_MAIN_TO_TEST_EVIDENCE_FRAME",
        "TEST_EVIDENCE_FRAME",
        ["a", "b", "c"],
        ["a", "b"],
        ["c"],
    )
    refs = validate_linear_chain({"DSR_U01_MAIN_RESERVE_SPLIT": r1, "DSR_U02_MAIN_TO_TEST_EVIDENCE_FRAME": r2})
    assert len(refs) == 2
    assert refs["DSR_U02_MAIN_TO_TEST_EVIDENCE_FRAME"].n == 2


def test_chain_mismatch_fails_closed():
    r1 = _stage("DSR_U01_MAIN_RESERVE_SPLIT", "MAIN_RESERVE_SPLIT", ["a", "b", "c"], ["a", "b", "c"], [])
    # DSR_U02 input is ["a","b","x"] -> its input hash differs from r1 output
    r2 = _stage(
        "DSR_U02_MAIN_TO_TEST_EVIDENCE_FRAME",
        "TEST_EVIDENCE_FRAME",
        ["a", "b", "x"],
        ["a", "b"],
        ["x"],
    )
    with pytest.raises(FlowChainError):
        validate_linear_chain({"DSR_U01_MAIN_RESERVE_SPLIT": r1, "DSR_U02_MAIN_TO_TEST_EVIDENCE_FRAME": r2})


def test_manifest_deterministic_and_written(tmp_path):
    r1 = _stage("DSR_U01_MAIN_RESERVE_SPLIT", "MAIN_RESERVE_SPLIT", ["a", "b", "c"], ["a", "b", "c"], [])
    r2 = _stage("DSR_U02_MAIN_TO_TEST_EVIDENCE_FRAME", "TEST_EVIDENCE_FRAME", ["a", "b", "c"], ["a", "b"], ["c"])
    m1 = build_flow_manifest({"DSR_U01_MAIN_RESERVE_SPLIT": r1, "DSR_U02_MAIN_TO_TEST_EVIDENCE_FRAME": r2})
    m2 = build_flow_manifest({"DSR_U01_MAIN_RESERVE_SPLIT": r1, "DSR_U02_MAIN_TO_TEST_EVIDENCE_FRAME": r2})
    assert m1.manifest_sha256 == m2.manifest_sha256
    p = tmp_path / "manifest.json"
    h = write_flow_manifest(m1, str(p))
    assert h == m1.manifest_sha256


def test_future_stages_listed_unresolved():
    r1 = _stage("DSR_U01_MAIN_RESERVE_SPLIT", "MAIN_RESERVE_SPLIT", ["a", "b"], ["a", "b"], [])
    m = build_flow_manifest({"DSR_U01_MAIN_RESERVE_SPLIT": r1})
    assert "DSR_U06_READY" in m.unresolved_stages
    assert "DSR_U05_PRIMARY_ELIGIBLE" in m.unresolved_stages


def test_auxiliary_and_secondary_edge_types():
    from benchmark.posteligibility.dsr_reason_codes import (
        ADAPTER_UNRESOLVED,
        NOT_PRIMARY_QUALIFICATION12,
    )

    q00 = _stage(
        "DSR_Q00_QUALIFICATION_12",
        "INSTRUMENT_QUALIFICATION_AUXILIARY",
        ["a", "b", "c", "d"],
        ["a", "b", "c"],
        ["d"],
        reason=ADAPTER_UNRESOLVED.code,
    )
    s01 = _stage(
        "DSR_S01_READY_EXCLUDING_QUALIFICATION12",
        "SECONDARY_SENSITIVITY",
        ["a", "b", "c"],
        ["a", "b"],
        ["c"],
        reason=NOT_PRIMARY_QUALIFICATION12.code,
    )
    r1 = _stage(
        "DSR_U01_MAIN_RESERVE_SPLIT",
        "MAIN_RESERVE_SPLIT",
        ["a", "b", "c", "d"],
        ["a", "b", "c", "d"],
        [],
    )
    m = build_flow_manifest(
        {
            "DSR_U01_MAIN_RESERVE_SPLIT": r1,
            "DSR_Q00_QUALIFICATION_12": q00,
            "DSR_S01_READY_EXCLUDING_QUALIFICATION12": s01,
        }
    )
    edges = {s.stage_id: s.edge_type for s in m.stages}
    assert edges["DSR_Q00_QUALIFICATION_12"] == "auxiliary"
    assert edges["DSR_S01_READY_EXCLUDING_QUALIFICATION12"] == "secondary"


def test_manifest_contains_no_result_metrics():
    r1 = _stage("DSR_U01_MAIN_RESERVE_SPLIT", "MAIN_RESERVE_SPLIT", ["a", "b"], ["a", "b"], [])
    m = build_flow_manifest({"DSR_U01_MAIN_RESERVE_SPLIT": r1})
    d = m.to_dict()
    assert "score" not in d and "metric" not in d and "f1" not in d
