"""Strict DSR (Dataset Selection Record) schema (D03).

A DSR is a machine-verifiable record of one population transition. This module
defines the schema vocabulary, strict validation, canonical serialization, and
self-hash. It deliberately contains NO scientific threshold and NO
stage-specific logic: scientific rules live in frozen rule adapters.

The schema mirrors the mission spec ``schema_version = M17_DSR_V1_2026-10-05``.
Every DSR must satisfy:

- all required fields present
- a matching schema version
- canonical serialization (sorted keys, compact separators)
- a deterministic self-hash
- no missing evidence on any exclusion
- valid chronology values
- a selector-blindness proof whenever one is required
"""
from __future__ import annotations

import dataclasses
import re
from dataclasses import dataclass, field
from typing import Any

from benchmark.posteligibility.errors import PostEligibilityStopError
from benchmark.posteligibility.hashing import canonical_json, canonical_sha256

SCHEMA_VERSION = "M17_DSR_V1_2026-10-05"

# Chronology values allowed by the DSR spec (G5 temporal transparency).
VALID_CHRONOLOGY = frozenset(
    {
        "PRE_OUTCOME",  # rule authored/frozen before any relevant outcome existed
        "POST_OUTCOME",  # rule authored/frozen after relevant outcome data existed
        "OUTCOME_INDEPENDENT",  # rule cannot read the outcome by construction
        "UNKNOWN",  # chronology cannot be established -> must not claim pre-outcome
    }
)

# Stage roles recognized by the DSR schema.
VALID_STAGE_ROLES = frozenset(
    {
        "AVAILABLE_UNIVERSE",
        "MAIN_RESERVE_SPLIT",
        "TEST_EVIDENCE_FRAME",
        "ADAPTER_RESOLVED_FRAME",
        "INSTRUMENT_QUALIFICATION_AUXILIARY",
        "ENV_EXECUTABLE",
        "PRIMARY_ELIGIBLE",
        "READY",
        "OPWS_ANALYSIS_CENSUS",
        "SECONDARY_SENSITIVITY",
    }
)

# Valid rule kinds. Future kinds must be registered here (schema governs).
VALID_RULE_KINDS = frozenset(
    {
        "MINER_RULE",
        "SPLIT_ALGORITHM",
        "SAMPLING_ALGORITHM",
        "PREDICATE_FILTER",
        "ADAPTER_RESOLUTION",
        "STRATIFIED_HASH_SELECTION",
        "READINESS_RULE",
        "ELIGIBILITY_RULE",
        "ENV_CLASSIFICATION_RULE",
        "SENSITIVITY_DEFINITION",
    }
)


class DsrSchemaError(PostEligibilityStopError):
    """A DSR failed strict schema validation (fail-to-stop)."""


# ---------------------------------------------------------------------------
# Field schemas
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class PopulationRef:
    artifact_path: str
    artifact_sha256: str
    ordered_ids_sha256: str
    n: int

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> PopulationRef:
        return cls(
            artifact_path=str(payload["artifact_path"]),
            artifact_sha256=str(payload["artifact_sha256"]),
            ordered_ids_sha256=str(payload["ordered_ids_sha256"]),
            n=int(payload["n"]),
        )


@dataclass(frozen=True)
class SelectionRuleRef:
    rule_kind: str
    code_path: str
    code_sha256: str
    function: str
    parameters: dict[str, Any] = field(default_factory=dict)
    rule_text_or_canonical_spec: str = ""
    frozen_commit: str = ""
    frozen_tag: str = ""
    frozen_at: str = ""
    chronology_status: str = "UNKNOWN"

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_kind": self.rule_kind,
            "code_path": self.code_path,
            "code_sha256": self.code_sha256,
            "function": self.function,
            "parameters": dict(sorted(self.parameters.items())),
            "rule_text_or_canonical_spec": self.rule_text_or_canonical_spec,
            "frozen_commit": self.frozen_commit,
            "frozen_tag": self.frozen_tag,
            "frozen_at": self.frozen_at,
            "chronology_status": self.chronology_status,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> SelectionRuleRef:
        return cls(
            rule_kind=str(payload["rule_kind"]),
            code_path=str(payload.get("code_path", "")),
            code_sha256=str(payload.get("code_sha256", "")),
            function=str(payload.get("function", "")),
            parameters=payload.get("parameters", {}),
            rule_text_or_canonical_spec=str(payload.get("rule_text_or_canonical_spec", "")),
            frozen_commit=str(payload.get("frozen_commit", "")),
            frozen_tag=str(payload.get("frozen_tag", "")),
            frozen_at=str(payload.get("frozen_at", "")),
            chronology_status=str(payload.get("chronology_status", "UNKNOWN")),
        )


@dataclass(frozen=True)
class SelectorBlindProof:
    required: bool = False
    verified: bool = False
    proof_method: str = ""
    forbidden_input_patterns: list[str] = field(default_factory=list)
    proof_artifact_sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "required": self.required,
            "verified": self.verified,
            "proof_method": self.proof_method,
            "forbidden_input_patterns": list(self.forbidden_input_patterns),
            "proof_artifact_sha256": self.proof_artifact_sha256,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> SelectorBlindProof:
        return cls(
            required=bool(payload["required"]),
            verified=bool(payload.get("verified", False)),
            proof_method=str(payload.get("proof_method", "")),
            forbidden_input_patterns=[
                str(p) for p in payload.get("forbidden_input_patterns", [])
            ],
            proof_artifact_sha256=str(payload.get("proof_artifact_sha256", "")),
        )


@dataclass(frozen=True)
class ExclusionRecord:
    task_id: str
    primary_reason_code: str
    secondary_reason_codes: tuple[str, ...] = ()
    evidence_path: str = ""
    evidence_sha256: str = ""
    evidence_locator: str = ""
    deterministic_rule_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "primary_reason_code": self.primary_reason_code,
            "secondary_reason_codes": list(self.secondary_reason_codes),
            "evidence_path": self.evidence_path,
            "evidence_sha256": self.evidence_sha256,
            "evidence_locator": self.evidence_locator,
            "deterministic_rule_id": self.deterministic_rule_id,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ExclusionRecord:
        return cls(
            task_id=str(payload["task_id"]),
            primary_reason_code=str(payload["primary_reason_code"]),
            secondary_reason_codes=tuple(
                str(s) for s in payload.get("secondary_reason_codes", [])
            ),
            evidence_path=str(payload.get("evidence_path", "")),
            evidence_sha256=str(payload.get("evidence_sha256", "")),
            evidence_locator=str(payload.get("evidence_locator", "")),
            deterministic_rule_id=str(payload.get("deterministic_rule_id", "")),
        )


@dataclass(frozen=True)
class ConservationProof:
    n_input: int
    n_included: int
    n_excluded: int
    no_missing: bool = False
    no_duplicates: bool = False
    no_overlap: bool = False
    passed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "n_input": self.n_input,
            "n_included": self.n_included,
            "n_excluded": self.n_excluded,
            "no_missing": self.no_missing,
            "no_duplicates": self.no_duplicates,
            "no_overlap": self.no_overlap,
            "pass": self.passed,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ConservationProof:
        return cls(
            n_input=int(payload["n_input"]),
            n_included=int(payload["n_included"]),
            n_excluded=int(payload["n_excluded"]),
            no_missing=bool(payload.get("no_missing", False)),
            no_duplicates=bool(payload.get("no_duplicates", False)),
            no_overlap=bool(payload.get("no_overlap", False)),
            passed=bool(payload.get("pass", False)),
        )


@dataclass(frozen=True)
class Representativeness:
    covariates_used: list[str] = field(default_factory=list)
    included_summary: dict[str, Any] = field(default_factory=dict)
    excluded_summary: dict[str, Any] = field(default_factory=dict)
    descriptive_difference: str = ""
    limitations: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "covariates_used": list(self.covariates_used),
            "included_summary": dict(sorted(self.included_summary.items())),
            "excluded_summary": dict(sorted(self.excluded_summary.items())),
            "descriptive_difference": self.descriptive_difference,
            "limitations": self.limitations,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> Representativeness:
        return cls(
            covariates_used=[str(c) for c in payload.get("covariates_used", [])],
            included_summary=payload.get("included_summary", {}),
            excluded_summary=payload.get("excluded_summary", {}),
            descriptive_difference=str(payload.get("descriptive_difference", "")),
            limitations=str(payload.get("limitations", "")),
        )


@dataclass(frozen=True)
class ReproductionSpec:
    command: str = ""
    expected_output_sha256: str = ""
    software_identity: str = ""
    source_commit: str = ""

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ReproductionSpec:
        return cls(
            command=str(payload.get("command", "")),
            expected_output_sha256=str(payload.get("expected_output_sha256", "")),
            software_identity=str(payload.get("software_identity", "")),
            source_commit=str(payload.get("source_commit", "")),
        )


@dataclass(frozen=True)
class DeviationRecord:
    is_deviation: bool = False
    deviation_id: str = ""
    reason: str = ""
    decision_time: str = ""
    outcome_seen_before_decision: bool = False
    impact_on_population_semantics: str = ""

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> DeviationRecord:
        return cls(
            is_deviation=bool(payload.get("is_deviation", False)),
            deviation_id=str(payload.get("deviation_id", "")),
            reason=str(payload.get("reason", "")),
            decision_time=str(payload.get("decision_time", "")),
            outcome_seen_before_decision=bool(
                payload.get("outcome_seen_before_decision", False)
            ),
            impact_on_population_semantics=str(
                payload.get("impact_on_population_semantics", "")
            ),
        )


# ---------------------------------------------------------------------------
# Top-level DSR
# ---------------------------------------------------------------------------
_REQUIRED_TOP_LEVEL = (
    "stage_id",
    "stage_role",
    "stage_title",
    "scientific_purpose",
    "scientific_basis_source",
    "input_population",
    "selection_rule",
    "selector_blind",
    "output_population",
    "exclusions",
    "conservation",
    "reproduction",
    "deviation",
)


@dataclass(frozen=True)
class DsrRecord:
    stage_id: str
    stage_role: str
    stage_title: str
    scientific_purpose: str
    scientific_basis_source: str
    input_population: PopulationRef
    selection_rule: SelectionRuleRef
    selector_blind: SelectorBlindProof
    output_population: PopulationRef
    exclusions: tuple[ExclusionRecord, ...] = ()
    conservation: ConservationProof | None = None
    strata: dict[str, Any] = field(default_factory=dict)
    representativeness: Representativeness = field(default_factory=Representativeness)
    reproduction: ReproductionSpec = field(default_factory=ReproductionSpec)
    deviation: DeviationRecord = field(default_factory=DeviationRecord)
    artifact_sha256: str = ""

    # ------------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "stage_id": self.stage_id,
            "stage_role": self.stage_role,
            "stage_title": self.stage_title,
            "scientific_purpose": self.scientific_purpose,
            "scientific_basis_source": self.scientific_basis_source,
            "input_population": self.input_population.to_dict(),
            "selection_rule": self.selection_rule.to_dict(),
            "selector_blind": self.selector_blind.to_dict(),
            "output_population": self.output_population.to_dict(),
            "exclusions": [e.to_dict() for e in sorted(self.exclusions, key=lambda e: e.task_id)],
            "conservation": self.conservation.to_dict() if self.conservation else None,
            "strata": dict(sorted(self.strata.items())),
            "representativeness": self.representativeness.to_dict(),
            "reproduction": self.reproduction.to_dict(),
            "deviation": self.deviation.to_dict(),
        }
        if self.artifact_sha256:
            payload["artifact_sha256"] = self.artifact_sha256
        return payload

    def canonical_payload(self) -> dict[str, Any]:
        """Payload WITHOUT the self-hash (used to compute the self-hash)."""
        d = self.to_dict()
        d.pop("artifact_sha256", None)
        return d

    def compute_self_hash(self) -> str:
        return canonical_sha256(self.canonical_payload())

    # ------------------------------------------------------------------
    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> DsrRecord:
        _validate_version(payload)
        for req in _REQUIRED_TOP_LEVEL:
            if req not in payload:
                _fail(f"missing required field: {req}")
        record = cls(
            stage_id=str(payload["stage_id"]),
            stage_role=str(payload["stage_role"]),
            stage_title=str(payload["stage_title"]),
            scientific_purpose=str(payload["scientific_purpose"]),
            scientific_basis_source=str(payload["scientific_basis_source"]),
            input_population=PopulationRef.from_dict(payload["input_population"]),
            selection_rule=SelectionRuleRef.from_dict(payload["selection_rule"]),
            selector_blind=SelectorBlindProof.from_dict(payload["selector_blind"]),
            output_population=PopulationRef.from_dict(payload["output_population"]),
            exclusions=tuple(
                ExclusionRecord.from_dict(e) for e in payload.get("exclusions", [])
            ),
            conservation=(
                ConservationProof.from_dict(payload["conservation"])
                if payload.get("conservation") is not None
                else None
            ),
            strata=payload.get("strata", {}),
            representativeness=Representativeness.from_dict(
                payload.get("representativeness", {})
            ),
            reproduction=ReproductionSpec.from_dict(payload.get("reproduction", {})),
            deviation=DeviationRecord.from_dict(payload.get("deviation", {})),
            artifact_sha256=str(payload.get("artifact_sha256", "")),
        )
        return record

    # ------------------------------------------------------------------
    def validate(self, require_selector_blind: bool = False) -> None:
        """Strict validation. Raises ``DsrSchemaError`` (fail-to-stop) on any violation.

        ``require_selector_blind`` forces a verified selector-blindness proof even
        when the record's own ``required`` flag is False (used by stages that must
        be selector-blind by protocol, e.g. READY).
        """
        for req in _REQUIRED_TOP_LEVEL:
            if req not in self.to_dict():
                _fail(f"missing required field: {req}")

        if self.stage_role not in VALID_STAGE_ROLES:
            _fail(f"invalid stage_role: {self.stage_role!r}")
        if self.selection_rule.rule_kind not in VALID_RULE_KINDS:
            _fail(f"invalid rule_kind: {self.selection_rule.rule_kind!r}")
        if self.selection_rule.chronology_status not in VALID_CHRONOLOGY:
            _fail(
                f"invalid chronology_status: {self.selection_rule.chronology_status!r}"
            )

        if self.input_population.n < 0 or self.output_population.n < 0:
            _fail("negative population count")

        # Selector-blindness proof
        required = self.selector_blind.required or require_selector_blind
        if required and not self.selector_blind.verified:
            _fail("selector-blind proof required but not verified")
        if required and not self.selector_blind.proof_artifact_sha256:
            _fail("selector-blind proof required but proof_artifact_sha256 missing")

        # Exclusions must carry evidence + one primary reason
        for ex in self.exclusions:
            if not ex.primary_reason_code:
                _fail(f"exclusion missing primary_reason_code: {ex.task_id}")
            if not ex.evidence_path:
                _fail(f"exclusion missing evidence_path: {ex.task_id}")
            if not re.fullmatch(r"[0-9a-f]{64}", ex.evidence_sha256):
                _fail(f"exclusion invalid evidence_sha256: {ex.task_id}")
            if not ex.deterministic_rule_id:
                _fail(f"exclusion missing deterministic_rule_id: {ex.task_id}")

        # Conservation block, when present, must be internally consistent
        if self.conservation is not None:
            c = self.conservation
            if c.n_included + c.n_excluded != c.n_input:
                _fail(
                    "conservation violated: n_included + n_excluded != n_input "
                    f"({c.n_included}+{c.n_excluded}!={c.n_input})"
                )
            if not (c.no_missing and c.no_duplicates and c.no_overlap):
                _fail("conservation not fully verified (missing/dup/overlap)")
            if not c.passed:
                _fail("conservation.pass is false")

        # Self-hash consistency
        if self.artifact_sha256:
            computed = self.compute_self_hash()
            if computed != self.artifact_sha256:
                _fail(
                    "self-hash drift: recorded artifact_sha256 != computed "
                    f"({self.artifact_sha256} != {computed})"
                )

    def assert_self_hash(self) -> str:
        """Return the canonical self-hash, raising on drift if one is recorded.

        Does not mutate the frozen record.
        """
        computed = self.compute_self_hash()
        if self.artifact_sha256 and self.artifact_sha256 != computed:
            _fail("self-hash drift")
        return computed

    def to_json(self) -> str:
        return canonical_json(self.to_dict())


def _validate_version(payload: dict[str, Any]) -> None:
    v = payload.get("schema_version")
    if v != SCHEMA_VERSION:
        _fail(f"schema_version mismatch: expected {SCHEMA_VERSION!r}, got {v!r}")


def _fail(detail: str) -> None:
    raise DsrSchemaError("STOP_DSR_SCHEMA_INVALID", detail)


def build_dsr(
    *,
    stage_id: str,
    stage_role: str,
    stage_title: str,
    scientific_purpose: str,
    scientific_basis_source: str,
    input_population: PopulationRef,
    selection_rule: SelectionRuleRef,
    selector_blind: SelectorBlindProof,
    output_population: PopulationRef,
    exclusions: list[ExclusionRecord],
    conservation: ConservationProof | None = None,
    strata: dict[str, Any] | None = None,
    representativeness: Representativeness | None = None,
    reproduction: ReproductionSpec | None = None,
    deviation: DeviationRecord | None = None,
    validate: bool = True,
    require_selector_blind: bool = False,
) -> DsrRecord:
    """Deterministic DSR builder (used by D08 generic builder).

    ``require_selector_blind`` is forwarded to :meth:`DsrRecord.validate`.
    """
    record = DsrRecord(
        stage_id=stage_id,
        stage_role=stage_role,
        stage_title=stage_title,
        scientific_purpose=scientific_purpose,
        scientific_basis_source=scientific_basis_source,
        input_population=input_population,
        selection_rule=selection_rule,
        selector_blind=selector_blind,
        output_population=output_population,
        exclusions=tuple(sorted(exclusions, key=lambda e: e.task_id)),
        conservation=conservation,
        strata=dict(sorted((strata or {}).items())),
        representativeness=representativeness or Representativeness(),
        reproduction=reproduction or ReproductionSpec(),
        deviation=deviation or DeviationRecord(),
    )
    record = dataclasses.replace(record, artifact_sha256=record.compute_self_hash())
    if validate:
        record.validate(require_selector_blind=require_selector_blind)
    return record
