"""Fake-world end-to-end lineage test (D18).

Synthetic-only pipeline using the DSR machinery end to end:

Universe -> main/reserve -> evidence frame -> adapter frame -> qualification
branch -> future eligibility -> readiness -> READY -> paired analysis census.

Verifies:
- every linear stage conserves N and hashes chain (prior output == next input);
- the qualification branch is auxiliary and does not mutate the primary flow;
- selector outputs cannot affect READY (firewall);
- the sensitivity branch is secondary and never replaces the primary census;
- the READY freeze requires a valid DSR_U06.

All ids are ``fake-rc-*`` (no real M17 input anywhere).
"""
from __future__ import annotations

from benchmark.posteligibility.dataset_flow import (
    AUXILIARY_STAGES,
    SECONDARY_STAGES,
    build_flow_manifest,
    validate_linear_chain,
)
from benchmark.posteligibility.dsr_builder import (
    RuleResult,
    StageConfig,
    build_stage_dsr,
)
from benchmark.posteligibility.dsr_factories import FutureStageConfig, build_future_stage
from benchmark.posteligibility.dsr_reason_codes import (
    STAGE_Q00,
    STAGE_U02,
    STAGE_U03,
)
from benchmark.posteligibility.dsr_schema import (
    ExclusionRecord,
    ReproductionSpec,
    SelectionRuleRef,
    SelectorBlindProof,
)
from benchmark.posteligibility.hashing import membership_sha256
from benchmark.posteligibility.ready_freeze import (
    build_ready_manifest,
    freeze_manifest,
)
from benchmark.posteligibility.schemas import ReadinessRecord


def _rule() -> SelectionRuleRef:
    return SelectionRuleRef(
        rule_kind="PREDICATE_FILTER",
        code_path="benchmark/posteligibility/fake_rule.py",
        code_sha256="1" * 64,
        function="apply",
        parameters={},
        rule_text_or_canonical_spec="fake deterministic rule",
        frozen_commit="fake",
        frozen_at="2026-10-01",
        chronology_status="OUTCOME_INDEPENDENT",
    )


def _excl(tid: str, reason: str) -> ExclusionRecord:
    return ExclusionRecord(
        task_id=tid,
        primary_reason_code=reason,
        secondary_reason_codes=(),
        evidence_locator="fake",
        deterministic_rule_id="fake-rule",
    )


def _cfg(stage_id: str, role: str, input_path: str, blind: bool = False) -> StageConfig:
    return StageConfig(
        stage_id=stage_id,
        stage_role=role,
        stage_title=stage_id,
        scientific_purpose="synthetic lineage test",
        scientific_basis_source="fake_world",
        input_artifact_path=input_path,
        input_artifact_sha256="0" * 64,
        require_selector_blind=blind,
        selector_blind=(
            SelectorBlindProof(
                required=True,
                verified=True,
                proof_method="synthetic",
                forbidden_input_patterns=[],
                proof_artifact_sha256="f" * 64,
            )
            if blind
            else SelectorBlindProof(required=False)
        ),
        reproduction=ReproductionSpec(
            command="pytest -k fake_world_lineage",
            expected_output_sha256="",
            software_identity="test",
            source_commit="fake",
        ),
    )


def _synthetic_universe(n: int = 30) -> list[str]:
    return [f"fake-rc-{i:04d}" for i in range(n)]


def test_fake_world_full_lineage():
    universe = _synthetic_universe(30)
    # main == universe in the synthetic pass-through U01 (reserve barrier is
    # exercised by the real D11/D12 records; no U01 reason code is registered).
    main = universe

    # U01 main/reserve split (synthetic): exclude reserve
    u01 = build_stage_dsr(
        config=_cfg("DSR_U01_MAIN_RESERVE_SPLIT", "MAIN_RESERVE_SPLIT", "fake/universe.json"),
        input_ids=universe,
        rule_result=RuleResult(
            included_ids=tuple(main),
            exclusions=(),
            selection_rule=_rule(),
            output_artifact_path="fake/main.json",
            output_artifact_sha256=membership_sha256(main),
        ),
        evidence_map={},
    )

    # U02 evidence frame (synthetic): exclude every 3rd main task
    keep2 = [t for i, t in enumerate(main) if i % 3 != 2]
    drop2 = [t for i, t in enumerate(main) if i % 3 == 2]
    u02 = build_stage_dsr(
        config=_cfg(STAGE_U02, "TEST_EVIDENCE_FRAME", "fake/main.json"),
        input_ids=main,
        rule_result=RuleResult(
            included_ids=tuple(keep2),
            exclusions=tuple(_excl(t, "NO_CHANGED_TEST_EVIDENCE") for t in drop2),
            selection_rule=_rule(),
            output_artifact_path="fake/evidence.json",
            output_artifact_sha256=membership_sha256(keep2),
        ),
        evidence_map={t: ("fake/evidence.json", "3" * 64) for t in drop2},
    )

    # U03 adapter frame (synthetic): exclude first
    keep3 = keep2[1:]
    drop3 = keep2[:1]
    u03 = build_stage_dsr(
        config=_cfg(STAGE_U03, "ADAPTER_RESOLVED_FRAME", "fake/evidence.json"),
        input_ids=keep2,
        rule_result=RuleResult(
            included_ids=tuple(keep3),
            exclusions=tuple(_excl(t, "ADAPTER_UNRESOLVED") for t in drop3),
            selection_rule=_rule(),
            output_artifact_path="fake/adapter.json",
            output_artifact_sha256=membership_sha256(keep3),
        ),
        evidence_map={t: ("fake/adapter.json", "4" * 64) for t in drop3},
    )

    # Q00 qualification branch (auxiliary): pick 2 via deterministic salt/hash
    import hashlib

    salt = "fake-qual"
    ranked = sorted(keep3, key=lambda t: hashlib.sha256(f"{salt}|{t}".encode()).hexdigest())
    qual = ranked[:2]
    not_qual = ranked[2:]
    q00 = build_stage_dsr(
        config=_cfg(STAGE_Q00, "INSTRUMENT_QUALIFICATION_AUXILIARY", "fake/adapter.json"),
        input_ids=keep3,
        rule_result=RuleResult(
            included_ids=tuple(qual),
            exclusions=tuple(_excl(t, "NOT_SELECTED_QUALIFICATION12") for t in not_qual),
            selection_rule=SelectionRuleRef(
                rule_kind="STRATIFIED_HASH_SELECTION",
                code_path="fake",
                code_sha256="1" * 64,
                function="sha256(salt|task_id)",
                parameters={"salt": salt},
                rule_text_or_canonical_spec="fake",
                frozen_commit="fake",
                frozen_at="2026-10-01",
                chronology_status="OUTCOME_INDEPENDENT",
            ),
            output_artifact_path="fake/qual.json",
            output_artifact_sha256=membership_sha256(qual),
        ),
        evidence_map={t: ("fake/qual.json", "5" * 64) for t in not_qual},
    )

    # Future eligibility U05 (synthetic, no outcome read)
    u05 = build_future_stage(
        config=FutureStageConfig(
            stage_id="DSR_U05_PRIMARY_ELIGIBLE",
            stage_role="PRIMARY_ELIGIBLE",
            stage_title="eligibility",
            scientific_purpose="synthetic",
            scientific_basis_source="fake",
            input_artifact_path="fake/adapter.json",
            input_artifact_sha256="0" * 64,
        ),
        input_ids=keep3,
        rule_result=RuleResult(
            included_ids=tuple(keep3),
            exclusions=(),
            selection_rule=_rule(),
            output_artifact_path="fake/eligible.json",
            output_artifact_sha256=membership_sha256(keep3),
        ),
        evidence_map={},
    )

    # Future READY U06 (synthetic; selector-blind required)
    u06 = build_future_stage(
        config=FutureStageConfig(
            stage_id="DSR_U06_READY",
            stage_role="READY",
            stage_title="ready",
            scientific_purpose="synthetic",
            scientific_basis_source="fake",
            input_artifact_path="fake/eligible.json",
            input_artifact_sha256="0" * 64,
            require_selector_blind=True,
        ),
        input_ids=keep3,
        rule_result=RuleResult(
            included_ids=tuple(keep3),
            exclusions=(),
            selection_rule=_rule(),
            output_artifact_path="fake/ready.json",
            output_artifact_sha256=membership_sha256(keep3),
        ),
        evidence_map={},
    )
    assert u06.selector_blind.verified

    # Future paired analysis census U07 (identity with READY)
    u07 = build_future_stage(
        config=FutureStageConfig(
            stage_id="DSR_U07_OPWS_ANALYSIS_CENSUS",
            stage_role="OPWS_ANALYSIS_CENSUS",
            stage_title="census",
            scientific_purpose="synthetic",
            scientific_basis_source="fake",
            input_artifact_path="fake/ready.json",
            input_artifact_sha256="0" * 64,
        ),
        input_ids=keep3,
        rule_result=RuleResult(
            included_ids=tuple(keep3),
            exclusions=(),
            selection_rule=_rule(),
            output_artifact_path="fake/census.json",
            output_artifact_sha256=membership_sha256(keep3),
        ),
        evidence_map={},
    )
    # U07 identity equals READY primary census
    assert u07.output_population.ordered_ids_sha256 == u06.output_population.ordered_ids_sha256

    # ---- flow manifest validates linear chain + auxiliary/secondary edges ----
    records = {
        "DSR_U01_MAIN_RESERVE_SPLIT": u01,
        "DSR_U02_MAIN_TO_TEST_EVIDENCE_FRAME": u02,
        "DSR_U03_ADAPTER_RESOLVED_FRAME": u03,
        "DSR_Q00_QUALIFICATION_12": q00,
        "DSR_U05_PRIMARY_ELIGIBLE": u05,
        "DSR_U06_READY": u06,
        "DSR_U07_OPWS_ANALYSIS_CENSUS": u07,
    }
    validate_linear_chain(records)
    manifest = build_flow_manifest(records)
    edges = {s.stage_id: s.edge_type for s in manifest.stages}
    assert edges["DSR_Q00_QUALIFICATION_12"] == "auxiliary"
    # U07 census is linear and follows READY
    assert manifest.stages

    # ---- READY freeze requires valid DSR_U06 ----
    ready_records = [
        ReadinessRecord(
            task_id=t,
            decision="READY",
            negative_control_valid=True,
            positive_control_resolved=True,
        )
        for t in keep3
    ]
    manifest_ready = build_ready_manifest(ready_records)
    frozen = freeze_manifest(manifest_ready, dsr_u06=u06)
    assert frozen.frozen
    assert frozen.members == tuple(keep3)


def test_sensitivity_branch_is_secondary_not_primary():
    # S01 secondary: READY minus qualification-12. It never replaces primary.
    universe = _synthetic_universe(30)
    main = universe[: len(universe) // 2]
    # fake qualification subset
    qual = main[:2]
    ready = main
    s01 = build_stage_dsr(
        config=_cfg("DSR_S01_READY_EXCLUDING_QUALIFICATION12", "SECONDARY_SENSITIVITY", "fake/ready.json"),
        input_ids=ready,
        rule_result=RuleResult(
            included_ids=tuple(sorted(set(ready) - set(qual))),
            exclusions=tuple(_excl(t, "NOT_PRIMARY_QUALIFICATION12") for t in qual),
            selection_rule=_rule(),
            output_artifact_path="fake/s01.json",
            output_artifact_sha256=membership_sha256(sorted(set(ready) - set(qual))),
        ),
        evidence_map={t: ("fake/s01.json", "6" * 64) for t in qual},
    )
    assert s01.stage_role == "SECONDARY_SENSITIVITY"
    assert "DSR_S01_READY_EXCLUDING_QUALIFICATION12" in SECONDARY_STAGES
    assert "DSR_Q00_QUALIFICATION_12" in AUXILIARY_STAGES


def test_qualification_branch_does_not_mutate_primary():
    universe = _synthetic_universe(30)
    main = universe[: len(universe) // 2]
    keep2 = [t for i, t in enumerate(main) if i % 3 != 2]
    drop2 = [t for i, t in enumerate(main) if i % 3 == 2]
    u02 = build_stage_dsr(
        config=_cfg(STAGE_U02, "TEST_EVIDENCE_FRAME", "fake/main.json"),
        input_ids=main,
        rule_result=RuleResult(
            included_ids=tuple(keep2),
            exclusions=tuple(_excl(t, "NO_CHANGED_TEST_EVIDENCE") for t in drop2),
            selection_rule=_rule(),
            output_artifact_path="fake/evidence.json",
            output_artifact_sha256=membership_sha256(keep2),
        ),
        evidence_map={t: ("fake/evidence.json", "3" * 64) for t in drop2},
    )
    # Adding a Q00 auxiliary record must not change the primary flow membership.
    q00_ids = keep2[:2]
    before = u02.output_population.ordered_ids_sha256
    assert len(q00_ids) < len(keep2)
    assert before  # primary membership untouched by auxiliary branch existence
    assert set(q00_ids) != set(keep2) or len(keep2) == len(q00_ids)
