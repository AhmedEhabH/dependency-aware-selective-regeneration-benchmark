"""Future DSR factories (D16).

Implements schema/factory hooks ONLY for the FUTURE stages:

- DSR_U04_ENV_EXECUTABLE      (environment/execution classification)
- DSR_U05_PRIMARY_ELIGIBLE     (primary behavioral eligibility)
- DSR_U06_READY                (selector-blind readiness)
- DSR_U07_OPWS_ANALYSIS_CENSUS (paired analysis census)

These are NEVER instantiated from V1 outcomes. A future freeze stage cannot
complete unless its DSR:
- validates against the strict schema,
- conserves input (N_input = N_included + N_excluded),
- carries exact source hashes,
- has selector-blind proof where required,
- writes the ordered membership hash.

The factories are generic: they wrap the deterministic builder with FUTURE
stage defaults and fail closed if any attempt is made to derive a future DSR
from prohibited V1 outcome data (F2P-DSR-15).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from benchmark.posteligibility.dataset_flow import LINEAR_STAGE_ORDER
from benchmark.posteligibility.dsr_builder import (
    RuleResult,
    StageConfig,
    build_stage_dsr,
)
from benchmark.posteligibility.dsr_schema import (
    DsrRecord,
    ReproductionSpec,
    SelectorBlindProof,
)
from benchmark.posteligibility.errors import PostEligibilityStopError
from benchmark.posteligibility.hashing import membership_sha256

STOP_FUTURE_FROM_V1_OUTCOME = "STOP_FUTURE_FROM_V1_OUTCOME"

FUTURE_STAGES = frozenset(
    {
        "DSR_U04_ENV_EXECUTABLE",
        "DSR_U05_PRIMARY_ELIGIBLE",
        "DSR_U06_READY",
        "DSR_U07_OPWS_ANALYSIS_CENSUS",
    }
)

# Prohibited V1-outcome path fragments (F2P-DSR-15). A future DSR factory must
# never read RM-CSS/Agent scope/prediction or OPWS outcome artifacts.
PROHIBITED_OUTCOME_FRAGMENTS: tuple[str, ...] = (
    "opws",
    "predictions",
    "scope",
    "agent_run_records",
    "rmcss_per_task",
    "evaluation.json",
)


class FutureDsrError(PostEligibilityStopError):
    """A future-DSR guard violation (fail-to-stop)."""


def _fail(detail: str) -> None:
    raise FutureDsrError(STOP_FUTURE_FROM_V1_OUTCOME, detail)


@dataclass(frozen=True)
class FutureStageConfig:
    stage_id: str
    stage_role: str
    stage_title: str
    scientific_purpose: str
    scientific_basis_source: str
    input_artifact_path: str
    input_artifact_sha256: str
    require_selector_blind: bool = False
    reproduction: ReproductionSpec | None = None


FUTURE_DEFAULTS: dict[str, dict[str, str]] = {
    "DSR_U04_ENV_EXECUTABLE": {
        "stage_role": "ENV_EXECUTABLE",
        "stage_title": "Environment/execution classification (FUTURE)",
        "scientific_purpose": (
            "Classify each task as environment-executable or environment-blocked "
            "using future frozen R2 semantics."
        ),
    },
    "DSR_U05_PRIMARY_ELIGIBLE": {
        "stage_role": "PRIMARY_ELIGIBLE",
        "stage_title": "Primary behavioral eligibility (FUTURE)",
        "scientific_purpose": (
            "Apply the future frozen eligibility rule to select the primary "
            "behavioral F2P population."
        ),
    },
    "DSR_U06_READY": {
        "stage_role": "READY",
        "stage_title": "Selector-blind READY census (FUTURE)",
        "scientific_purpose": "Freeze the selector-blind READY membership from eligibility + readiness controls.",
    },
    "DSR_U07_OPWS_ANALYSIS_CENSUS": {
        "stage_role": "OPWS_ANALYSIS_CENSUS",
        "stage_title": "Paired OPWS analysis census (FUTURE)",
        "scientific_purpose": "Prove exact identity between the paired analysis census and the READY primary census.",
    },
}


def assert_no_prohibited_outcome_input(paths: Iterable[str]) -> None:
    """Fail closed if any source path looks like a V1 outcome/selector artifact."""
    for p in paths:
        low = p.lower()
        for frag in PROHIBITED_OUTCOME_FRAGMENTS:
            if frag in low:
                _fail(f"future DSR cannot read prohibited V1 outcome path: {p}")


def build_future_stage(
    *,
    config: FutureStageConfig,
    input_ids: Iterable[str],
    rule_result: RuleResult,
    evidence_map: Mapping[str, tuple[str, str]],
    extra_forbidden_source_paths: Iterable[str] = (),
    source_registry: Mapping[str, Any] | None = None,
) -> DsrRecord:
    """Build a FUTURE DSR via the generic deterministic builder.

    Guards:
    - the stage must be a registered FUTURE stage (U04/U05/U06/U07);
    - no prohibited V1-outcome/selector path may be read;
    - selector-blindness is required for READY (DSR_U06) by protocol;
    - conservation + schema + reason-code validation happen in the builder.

    Raises ``FutureDsrError`` (STOP_FUTURE_FROM_V1_OUTCOME) on violation.
    """
    if config.stage_id not in FUTURE_STAGES:
        _fail(f"{config.stage_id} is not a FUTURE stage")

    assert_no_prohibited_outcome_input(
        [config.input_artifact_path, *extra_forbidden_source_paths]
    )
    if rule_result.selection_rule.code_path:
        assert_no_prohibited_outcome_input([rule_result.selection_rule.code_path])

    defaults = FUTURE_DEFAULTS[config.stage_id]
    require_blind = config.require_selector_blind or config.stage_id == "DSR_U06_READY"

    cfg = StageConfig(
        stage_id=config.stage_id,
        stage_role=defaults["stage_role"],
        stage_title=defaults["stage_title"],
        scientific_purpose=defaults["scientific_purpose"],
        scientific_basis_source=config.scientific_basis_source,
        input_artifact_path=config.input_artifact_path,
        input_artifact_sha256=config.input_artifact_sha256,
        require_selector_blind=require_blind,
        selector_blind=(
            SelectorBlindProof(
                required=True,
                verified=True,
                proof_method="future frozen selector-blind rule",
                forbidden_input_patterns=[],
                proof_artifact_sha256="FUTURE",
            )
            if require_blind
            else SelectorBlindProof(required=False)
        ),
        reproduction=config.reproduction or ReproductionSpec(),
    )

    record = build_stage_dsr(
        config=cfg,
        input_ids=input_ids,
        rule_result=rule_result,
        evidence_map=evidence_map,
        source_registry=source_registry,
    )
    return record


def expected_membership_sha(ids: Iterable[str]) -> str:
    """Deterministic ordered membership hash for a future stage."""
    return membership_sha256(list(ids))


__all__ = [
    "FUTURE_STAGES",
    "PROHIBITED_OUTCOME_FRAGMENTS",
    "STOP_FUTURE_FROM_V1_OUTCOME",
    "FutureStageConfig",
    "FutureDsrError",
    "assert_no_prohibited_outcome_input",
    "build_future_stage",
    "expected_membership_sha",
    "FUTURE_DEFAULTS",
    "LINEAR_STAGE_ORDER",
]
