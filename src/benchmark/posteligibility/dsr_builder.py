"""Generic deterministic DSR builder (D08).

The builder assembles a strict DSR (Dataset Selection Record) artifact from:

- a stage config (id, role, title, purpose, scientific basis)
- ordered input ids
- a deterministic rule result (included ids + exclusions + rule provenance)
- an evidence map (per-exclusion evidence paths/hashes)
- a source registry (authoritative source hashes)

The builder deliberately contains NO stage-specific scientific logic. Scientific
rules live in frozen rule adapters; this module only assembles and validates.

Fail-to-stop behaviour: conservation violations, reason-code violations,
schema violations, and selector-leakage all raise through the respective
validators (STOP tokens preserved).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from benchmark.posteligibility.dsr_covariates import build_attrition_block
from benchmark.posteligibility.dsr_firewall import assert_path_allowed
from benchmark.posteligibility.dsr_reason_codes import validate_exclusion
from benchmark.posteligibility.dsr_schema import (
    DeviationRecord,
    DsrRecord,
    ExclusionRecord,
    PopulationRef,
    Representativeness,
    ReproductionSpec,
    SelectionRuleRef,
    SelectorBlindProof,
    build_dsr,
)
from benchmark.posteligibility.dsr_validate import validate_conservation
from benchmark.posteligibility.hashing import membership_sha256


def _verify_source_registry_hash(
    source_registry: Mapping[str, Any] | None,
    config: StageConfig,
) -> None:
    """Fail closed when the source registry records a different hash for the
    stage's input artifact (source hash drift, F2P-DSR-06).
    """
    if not source_registry:
        return
    topics = source_registry.get("topics", {}) if isinstance(source_registry, dict) else {}
    for topic in topics.values():
        if not isinstance(topic, dict):
            continue
        sha_map = topic.get("sha256")
        if not isinstance(sha_map, dict):
            continue
        recorded = sha_map.get(config.input_artifact_path)
        if recorded is None:
            continue
        if recorded != config.input_artifact_sha256:
            from benchmark.posteligibility.errors import raise_stop

            raise_stop(
                "STOP_DSR_SOURCE_HASH_DRIFT",
                f"source hash drift for {config.input_artifact_path}: "
                f"registry {recorded} != config {config.input_artifact_sha256}",
            )


@dataclass(frozen=True)
class RuleResult:
    """Output of a deterministic frozen rule adapter."""

    included_ids: tuple[str, ...]
    exclusions: tuple[ExclusionRecord, ...]
    selection_rule: SelectionRuleRef
    output_artifact_path: str
    output_artifact_sha256: str


@dataclass(frozen=True)
class StageConfig:
    stage_id: str
    stage_role: str
    stage_title: str
    scientific_purpose: str
    scientific_basis_source: str
    input_artifact_path: str
    input_artifact_sha256: str
    require_selector_blind: bool = False
    selector_blind: SelectorBlindProof = field(default_factory=SelectorBlindProof)
    reproduction: ReproductionSpec | None = None
    deviation: DeviationRecord | None = None


def build_stage_dsr(
    *,
    config: StageConfig,
    input_ids: Iterable[str],
    rule_result: RuleResult,
    evidence_map: Mapping[str, tuple[str, str]],
    source_registry: Mapping[str, Any] | None = None,
    covariates: Mapping[str, list[Any]] | None = None,
    included_covariates: Mapping[str, list[Any]] | None = None,
    excluded_covariates: Mapping[str, list[Any]] | None = None,
) -> DsrRecord:
    """Assemble and validate a strict DSR for one stage.

    Steps
    -----
    1. Validate every exclusion against the reason-code registry (stage-scoped).
    2. Attach per-exclusion evidence from ``evidence_map`` (task_id -> (path, sha)).
    3. Verify conservation (N_input = N_included + N_excluded).
    4. Build attrition/representativeness block from covariates (if supplied).
    5. Fail closed if any source path is a selector artifact in a pre-READY stage.
    6. Assemble the strict DSR with a deterministic self-hash.
    """
    input_list = list(input_ids)
    included_list = list(rule_result.included_ids)
    exclusions = list(rule_result.exclusions)

    # Source-registry hash consistency check (fail closed on drift).
    _verify_source_registry_hash(source_registry, config)

    # Evidence + reason-code validation (fail closed).
    enriched_exclusions: list[ExclusionRecord] = []
    for ex in exclusions:
        validate_exclusion(ex, config.stage_id)
        path, sha = evidence_map.get(ex.task_id, ("", ""))
        enriched_exclusions.append(
            ExclusionRecord(
                task_id=ex.task_id,
                primary_reason_code=ex.primary_reason_code,
                secondary_reason_codes=ex.secondary_reason_codes,
                evidence_path=path,
                evidence_sha256=sha,
                evidence_locator=ex.evidence_locator,
                deterministic_rule_id=ex.deterministic_rule_id,
            )
        )

    # Conservation (fail closed).
    conservation = validate_conservation(
        input_ids=input_list,
        included_ids=included_list,
        excluded=enriched_exclusions,
    )

    # Selector firewall on input artifact and rule code path (fail closed).
    assert_path_allowed(config.input_artifact_path, stage_id=config.stage_id)
    if rule_result.selection_rule.code_path:
        assert_path_allowed(
            rule_result.selection_rule.code_path, stage_id=config.stage_id
        )

    # Ordered memberships + population refs.
    input_ordered = sorted(set(input_list))
    output_ordered = sorted(set(included_list))
    input_pop = PopulationRef(
        artifact_path=config.input_artifact_path,
        artifact_sha256=config.input_artifact_sha256,
        ordered_ids_sha256=membership_sha256(input_ordered),
        n=len(input_ordered),
    )
    output_pop = PopulationRef(
        artifact_path=rule_result.output_artifact_path,
        artifact_sha256=rule_result.output_artifact_sha256,
        ordered_ids_sha256=membership_sha256(output_ordered),
        n=len(output_ordered),
    )

    # Attrition / representativeness block (descriptive only).
    strata: dict[str, Any] = {}
    repr_block: Representativeness | None = None
    if covariates is not None:
        attrition = build_attrition_block(
            covariates=covariates,
            included=included_covariates or {},
            excluded=excluded_covariates or {},
        )
        strata = attrition["strata"]
        repr_block = Representativeness(
            covariates_used=attrition["representativeness"]["covariates_used"],
            included_summary={},
            excluded_summary={},
            descriptive_difference=attrition["representativeness"][
                "descriptive_difference"
            ],
            limitations=attrition["representativeness"]["limitations"],
        )

    record = build_dsr(
        stage_id=config.stage_id,
        stage_role=config.stage_role,
        stage_title=config.stage_title,
        scientific_purpose=config.scientific_purpose,
        scientific_basis_source=config.scientific_basis_source,
        input_population=input_pop,
        selection_rule=rule_result.selection_rule,
        selector_blind=config.selector_blind,
        output_population=output_pop,
        exclusions=enriched_exclusions,
        conservation=conservation,
        strata=strata,
        representativeness=repr_block,
        reproduction=config.reproduction or ReproductionSpec(),
        deviation=config.deviation or DeviationRecord(),
        require_selector_blind=config.require_selector_blind,
    )
    return record


def write_dsr_json(record: DsrRecord, path: str) -> str:
    """Deterministically serialize a DSR to ``path``; returns the self-hash."""
    blob = record.to_json()
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(blob + "\n")
    return record.artifact_sha256


def recompute_artifact_sha256(payload: Any) -> str:
    """Canonical sha256 of a JSON-serializable payload (source hash helper)."""
    from benchmark.posteligibility.hashing import canonical_sha256

    return canonical_sha256(payload)


__all__ = [
    "StageConfig",
    "RuleResult",
    "build_stage_dsr",
    "write_dsr_json",
    "recompute_artifact_sha256",
]
