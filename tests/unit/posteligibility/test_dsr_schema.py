"""Tests for the strict DSR schema (D03)."""
from __future__ import annotations

from benchmark.posteligibility.dsr_schema import (
    SCHEMA_VERSION,
    ConservationProof,
    DsrRecord,
    DsrSchemaError,
    ExclusionRecord,
    PopulationRef,
    SelectionRuleRef,
    SelectorBlindProof,
    build_dsr,
)
from benchmark.posteligibility.hashing import canonical_sha256


def _pop(n: int, prefix: str = "in") -> PopulationRef:
    ids = [f"{prefix}-{i:04d}" for i in range(n)]
    return PopulationRef(
        artifact_path=f"{prefix}/artifact.json",
        artifact_sha256="0" * 64,
        ordered_ids_sha256=canonical_sha256(ids),
        n=n,
    )


def _rule() -> SelectionRuleRef:
    return SelectionRuleRef(
        rule_kind="PREDICATE_FILTER",
        code_path="benchmark/posteligibility/fake_rule.py",
        code_sha256="1" * 64,
        function="apply_rule",
        parameters={"keep": "even"},
        rule_text_or_canonical_spec="keep even ids",
        frozen_commit="abc123",
        frozen_at="2026-10-01",
        chronology_status="PRE_OUTCOME",
    )


def _blind(verified: bool = False) -> SelectorBlindProof:
    return SelectorBlindProof(
        required=verified,
        verified=verified,
        proof_method="path-scan" if verified else "",
        forbidden_input_patterns=["**/selector*/**"] if verified else [],
        proof_artifact_sha256="2" * 64 if verified else "",
    )


def _exclusion(task_id: str, reason: str = "NO_TEST_EVIDENCE") -> ExclusionRecord:
    return ExclusionRecord(
        task_id=task_id,
        primary_reason_code=reason,
        secondary_reason_codes=(),
        evidence_path=f"evidence/{task_id}.json",
        evidence_sha256="3" * 64,
        evidence_locator="census.tasks[0].f2p_candidacy",
        deterministic_rule_id="rule-1",
    )


def _conservation(n_in: int, n_inc: int, n_exc: int, ok: bool = True) -> ConservationProof:
    return ConservationProof(
        n_input=n_in,
        n_included=n_inc,
        n_excluded=n_exc,
        no_missing=ok,
        no_duplicates=ok,
        no_overlap=ok,
        passed=ok,
    )


def _base_record(**overrides: object) -> DsrRecord:
    kwargs: dict[str, object] = dict(
        stage_id="DSR_U02_TEST",
        stage_role="TEST_EVIDENCE_FRAME",
        stage_title="Test frame",
        scientific_purpose="select tasks with changed test evidence",
        scientific_basis_source="research/wp2/wp2_saleor_main297_census_2026-09-22.json",
        input_population=_pop(4),
        selection_rule=_rule(),
        selector_blind=_blind(False),
        output_population=_pop(3, "out"),
        exclusions=[_exclusion("in-0001")],
        conservation=_conservation(4, 3, 1),
    )
    kwargs.update(overrides)
    return build_dsr(**kwargs)  # type: ignore[arg-type]


def _fail(payload: dict) -> None:
    try:
        DsrRecord.from_dict(payload).validate()
        raise AssertionError("expected DsrSchemaError")
    except DsrSchemaError:
        pass


# ---------------------------------------------------------------------------
# Canonical serialization + self-hash determinism (P2P-DSR-01, P2P-DSR-02)
# ---------------------------------------------------------------------------
def test_schema_version_is_stable():
    assert SCHEMA_VERSION == "M17_DSR_V1_2026-10-05"


def test_self_hash_deterministic():
    a = _base_record()
    b = _base_record()
    assert a.artifact_sha256 == b.artifact_sha256
    assert a.compute_self_hash() == b.compute_self_hash()


def test_canonical_serialization_is_byte_deterministic():
    a = _base_record().to_json()
    b = _base_record().to_json()
    assert a == b


def test_round_trip_preserves_fields():
    rec = _base_record()
    rebuilt = DsrRecord.from_dict(rec.to_dict())
    assert rebuilt.stage_id == rec.stage_id
    assert rebuilt.input_population.n == rec.input_population.n
    assert rebuilt.artifact_sha256 == rec.artifact_sha256
    assert rebuilt.compute_self_hash() == rec.compute_self_hash()


# ---------------------------------------------------------------------------
# Strict required fields
# ---------------------------------------------------------------------------
def test_rejects_missing_required_field():
    rec = _base_record()
    d = rec.to_dict()
    del d["scientific_purpose"]
    _fail(d)


def test_rejects_wrong_schema_version():
    rec = _base_record()
    d = rec.to_dict()
    d["schema_version"] = "WRONG"
    _fail(d)


def test_rejects_invalid_stage_role():
    rec = _base_record()
    d = rec.to_dict()
    d["stage_role"] = "NOT_A_ROLE"
    _fail(d)


def test_rejects_invalid_rule_kind():
    rec = _base_record()
    d = rec.to_dict()
    d["selection_rule"]["rule_kind"] = "NOT_A_KIND"
    _fail(d)


# ---------------------------------------------------------------------------
# Chronology
# ---------------------------------------------------------------------------
def test_rejects_invalid_chronology_value():
    rec = _base_record()
    d = rec.to_dict()
    d["selection_rule"]["chronology_status"] = "MAYBE"
    _fail(d)


def test_accepts_all_valid_chronology_values():
    for v in ("PRE_OUTCOME", "POST_OUTCOME", "OUTCOME_INDEPENDENT", "UNKNOWN"):
        _base_record(selection_rule=_rule_chronology(v))  # type: ignore[arg-type]


def _rule_chronology(v: str) -> SelectionRuleRef:
    r = _rule()
    return SelectionRuleRef(
        rule_kind=r.rule_kind,
        code_path=r.code_path,
        code_sha256=r.code_sha256,
        function=r.function,
        parameters=r.parameters,
        rule_text_or_canonical_spec=r.rule_text_or_canonical_spec,
        frozen_commit=r.frozen_commit,
        frozen_tag=r.frozen_tag,
        frozen_at=r.frozen_at,
        chronology_status=v,
    )


# ---------------------------------------------------------------------------
# Evidence
# ---------------------------------------------------------------------------
def test_rejects_exclusion_without_evidence_path():
    rec = _base_record()
    d = rec.to_dict()
    d["exclusions"][0]["evidence_path"] = ""
    _fail(d)


def test_rejects_exclusion_with_invalid_evidence_sha():
    rec = _base_record()
    d = rec.to_dict()
    d["exclusions"][0]["evidence_sha256"] = "short"
    _fail(d)


def test_rejects_exclusion_without_primary_reason():
    rec = _base_record()
    d = rec.to_dict()
    d["exclusions"][0]["primary_reason_code"] = ""
    _fail(d)


def test_rejects_exclusion_without_deterministic_rule_id():
    rec = _base_record()
    d = rec.to_dict()
    d["exclusions"][0]["deterministic_rule_id"] = ""
    _fail(d)


# ---------------------------------------------------------------------------
# Selector-blind proof
# ---------------------------------------------------------------------------
def test_rejects_missing_selector_blind_proof_when_required():
    import pytest

    with pytest.raises(DsrSchemaError):
        _base_record(  # type: ignore[call-overload]
            selector_blind=_blind(verified=False),
            require_selector_blind=True,
        )


def test_accepts_verified_selector_blind_proof():
    rec = _base_record(
        selector_blind=_blind(verified=True),  # type: ignore[arg-type]
        require_selector_blind=True,
    )
    assert rec.selector_blind.verified


def test_selector_blind_required_but_unverified_raises():
    import pytest

    with pytest.raises(DsrSchemaError):
        build_dsr(
            stage_id="DSR_U06",
            stage_role="READY",
            stage_title="READY",
            scientific_purpose="p",
            scientific_basis_source="s",
            input_population=_pop(2),
            selection_rule=_rule(),
            selector_blind=_blind(False),
            output_population=_pop(1),
            exclusions=[],
            conservation=_conservation(2, 1, 0),
            require_selector_blind=True,
        )


# ---------------------------------------------------------------------------
# Conservation
# ---------------------------------------------------------------------------
def test_rejects_inconsistent_conservation_counts():
    rec = _base_record()
    d = rec.to_dict()
    d["conservation"] = _conservation(4, 2, 3).to_dict()
    _fail(d)


def test_rejects_conservation_not_verified():
    rec = _base_record()
    d = rec.to_dict()
    d["conservation"] = _conservation(4, 2, 2, ok=False).to_dict()
    _fail(d)


def test_rejects_self_hash_drift():
    rec = _base_record()
    d = rec.to_dict()
    d["artifact_sha256"] = "f" * 64
    _fail(d)


# ---------------------------------------------------------------------------
# Builder defaults
# ---------------------------------------------------------------------------
def test_builder_defaults_are_safe():
    rec = _base_record()
    assert rec.representativeness.covariates_used == []
    assert rec.deviation.is_deviation is False
    assert rec.reproduction.expected_output_sha256 == ""
