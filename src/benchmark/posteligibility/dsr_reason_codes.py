"""DSR reason-code registry (D04).

Every exclusion in a DSR must carry exactly one primary reason code drawn from a
versioned, stage-scoped registry. Reason codes are VERIFIED against frozen
sources; they are never invented, renamed for convenience, or merged across
distinct semantics.

Stage scoping: each code declares the stage(s) where it may be used. Using a code
in an incompatible stage, inventing an unknown code, recording multiple primary
reasons for one task, or omitting a primary reason for an exclusion all fail
closed (STOP).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from benchmark.posteligibility.dsr_schema import (
    SCHEMA_VERSION,
    ExclusionRecord,
)
from benchmark.posteligibility.errors import (
    STOP_DSR_MISSING_PRIMARY_REASON,
    STOP_DSR_MULTIPLE_PRIMARY_REASONS,
    STOP_DSR_STAGE_INCOMPATIBLE_REASON,
    STOP_DSR_UNKNOWN_REASON,
    PostEligibilityStopError,
)

REASON_CODE_VERSION = "M17_DSR_REASON_CODES_V1_2026-10-05"

# Stage ids understood by the reason-code registry.
STAGE_U00 = "DSR_U00_AVAILABLE_UNIVERSE"
STAGE_U01 = "DSR_U01_MAIN_RESERVE_SPLIT"
STAGE_U02 = "DSR_U02_MAIN_TO_TEST_EVIDENCE_FRAME"
STAGE_U03 = "DSR_U03_ADAPTER_RESOLVED_FRAME"
STAGE_Q00 = "DSR_Q00_QUALIFICATION_12"
STAGE_U04 = "DSR_U04_ENV_EXECUTABLE"
STAGE_U05 = "DSR_U05_PRIMARY_ELIGIBLE"
STAGE_U06 = "DSR_U06_READY"
STAGE_U07 = "DSR_U07_OPWS_ANALYSIS_CENSUS"
STAGE_S01 = "DSR_S01_READY_EXCLUDING_QUALIFICATION12"


@dataclass(frozen=True)
class ReasonCode:
    code: str
    description: str
    stage_ids: tuple[str, ...]
    source_path: str
    source_sha256: str = ""
    evidence_locator: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "description": self.description,
            "stage_ids": list(self.stage_ids),
            "source_path": self.source_path,
            "source_sha256": self.source_sha256,
            "evidence_locator": self.evidence_locator,
        }


# ---------------------------------------------------------------------------
# Verified frozen reason codes
# ---------------------------------------------------------------------------
NO_CHANGED_TEST_EVIDENCE = ReasonCode(
    code="NO_CHANGED_TEST_EVIDENCE",
    description=(
        "Task has no changed test evidence (census f2p_candidacy = "
        "NO_CHANGED_TEST_EVIDENCE). Excluded from the test-evidence frame."
    ),
    stage_ids=(STAGE_U02,),
    source_path="research/wp2/wp2_saleor_main297_census_2026-09-22.json",
    evidence_locator="summary.counts_by_f2p_candidacy.NO_CHANGED_TEST_EVIDENCE",
)

ADAPTER_UNRESOLVED = ReasonCode(
    code="ADAPTER_UNRESOLVED",
    description=(
        "Frozen harness cannot resolve the task's dev/test closure mechanism "
        "(e.g. DEV_GROUP_DECLARED_BUT_MECHANISM_NONE). Fail-closed; never guessed."
    ),
    stage_ids=(STAGE_U03, STAGE_Q00),
    source_path="research/wp2/m17_v1/adapter/adapter_report.json",
    evidence_locator="main_unresolved_detail",
)

ENV_INSTALL_BLOCKED = ReasonCode(
    code="ENV_INSTALL_BLOCKED",
    description=(
        "Historical environment/install failure recorded for the task "
        "(recorded_status=ENV_INSTALL_BLOCKED). FUTURE env-classification evidence."
    ),
    stage_ids=(STAGE_U04,),
    source_path="research/wp2/m17_v1/m17_m16_root_cause_map.json",
    evidence_locator="root_cause_map[*].recorded_status",
)

NOT_PRIMARY = ReasonCode(
    code="NOT_PRIMARY",
    description=(
        "v2 classification NOT_PRIMARY: task is not a primary behavioral F2P "
        "candidate in the frozen oracle frame. Used for instrument-level "
        "behavioral-eligibility classification, not a performance exclusion."
    ),
    stage_ids=(STAGE_U04, STAGE_U05),
    source_path="research/wp2/m17_v1/m17_main_frame_audit.json",
    evidence_locator="tasks[*].evaluator_evidence_identifiers.v2_classification",
)

NOT_READY_NEGATIVE_CONTROL_INVALID = ReasonCode(
    code="NOT_READY_NEGATIVE_CONTROL_INVALID",
    description=(
        "Selector-blind readiness: the empty-diff negative control is invalid. "
        "The task is not READY."
    ),
    stage_ids=(STAGE_U06,),
    source_path="src/benchmark/posteligibility/readiness.py",
    evidence_locator="NOT_READY_NEGATIVE_CONTROL_INVALID",
)

NOT_READY_POSITIVE_NOT_RESOLVED = ReasonCode(
    code="NOT_READY_POSITIVE_NOT_RESOLVED",
    description=(
        "Selector-blind readiness: the scoped-gold positive control is not "
        "resolved. The task is not READY."
    ),
    stage_ids=(STAGE_U06,),
    source_path="src/benchmark/posteligibility/readiness.py",
    evidence_locator="NOT_READY_POSITIVE_NOT_RESOLVED",
)

READINESS_POSITIVE_CONTROL_FAIL = ReasonCode(
    code="READINESS_POSITIVE_CONTROL_FAIL",
    description=(
        "Positive-control readiness gate failed (readiness evaluation_source = "
        "READINESS_POSITIVE_CONTROL with a failing outcome)."
    ),
    stage_ids=(STAGE_U06,),
    source_path="research/wp2/m15r_v1/opws/*/GOLD_HARD/opws.json",
    evidence_locator="evaluation_source=READINESS_POSITIVE_CONTROL",
)

READINESS_NEGATIVE_CONTROL_FAIL = ReasonCode(
    code="READINESS_NEGATIVE_CONTROL_FAIL",
    description=(
        "Negative-control readiness gate failed (readiness evaluation_source = "
        "READINESS_NEGATIVE_CONTROL with a failing outcome)."
    ),
    stage_ids=(STAGE_U06,),
    source_path="research/wp2/m15r_v1/opws/*/GOLD_HARD/opws.json",
    evidence_locator="evaluation_source=READINESS_NEGATIVE_CONTROL",
)

P2P_FAIL = ReasonCode(
    code="P2P_FAIL",
    description=(
        "Pass-to-pass preservation check failed (node class NOT_STABLE_P2P). "
        "Task excluded from READY."
    ),
    stage_ids=(STAGE_U06,),
    source_path="src/benchmark/posteligibility/p2p_builder.py",
    evidence_locator="NOT_STABLE_P2P",
)

NOT_PRIMARY_QUALIFICATION12 = ReasonCode(
    code="NOT_PRIMARY_QUALIFICATION12",
    description=(
        "Task belongs to the qualification-12 instrument set; excluded only from "
        "the SECONDARY sensitivity analysis, never from the primary READY census."
    ),
    stage_ids=(STAGE_S01,),
    source_path="research/wp2/m17_v1/m17_qualification_membership_v2_approved.json",
    evidence_locator="membership",
)

# Mission-specified code not found verbatim in frozen sources; used as the U00
# universe-boundary documentation code (miner source boundary), not an exclusion.
AVAILABLE_UNIVERSE = ReasonCode(
    code="AVAILABLE_UNIVERSE",
    description=(
        "Task belongs to the available universe (no exclusion at U00)."
    ),
    stage_ids=(STAGE_U00,),
    source_path="benchmark_data/real_commit_impact_saleor/split_freeze_saleor.json",
    evidence_locator="roles",
)

NOT_SELECTED_QUALIFICATION12 = ReasonCode(
    code="NOT_SELECTED_QUALIFICATION12",
    description=(
        "Task is not part of the qualification-12 membership because it was not "
        "selected by the frozen deterministic stratified salt/hash selection rule "
        "(sha256(salt|task_id) per stratum + global backfill). Mechanical complement "
        "of the frozen selection rule, not a scientific exclusion."
    ),
    stage_ids=(STAGE_Q00,),
    source_path="research/wp2/m17_v1/m17_qualification_membership_v2_approved.json",
    evidence_locator="membership / rule / derivation_transcript",
)

REGISTERED_REASON_CODES: tuple[ReasonCode, ...] = (
    NO_CHANGED_TEST_EVIDENCE,
    ADAPTER_UNRESOLVED,
    ENV_INSTALL_BLOCKED,
    NOT_PRIMARY,
    NOT_READY_NEGATIVE_CONTROL_INVALID,
    NOT_READY_POSITIVE_NOT_RESOLVED,
    READINESS_POSITIVE_CONTROL_FAIL,
    READINESS_NEGATIVE_CONTROL_FAIL,
    P2P_FAIL,
    NOT_PRIMARY_QUALIFICATION12,
    AVAILABLE_UNIVERSE,
    NOT_SELECTED_QUALIFICATION12,
)

_CODE_INDEX = {rc.code: rc for rc in REGISTERED_REASON_CODES}


class DsrReasonCodeError(PostEligibilityStopError):
    """A reason-code violation (fail-to-stop)."""


def _fail(token: str, detail: str) -> None:
    raise DsrReasonCodeError(token, detail)


def get_reason_code(code: str) -> ReasonCode:
    """Return the registered code, else fail closed (STOP_DSR_UNKNOWN_REASON)."""
    rc = _CODE_INDEX.get(code)
    if rc is None:
        _fail(STOP_DSR_UNKNOWN_REASON, f"unknown reason code: {code!r}")
        raise AssertionError("unreachable")
    return rc


def assert_stage_compatible(code: str, stage_id: str) -> None:
    """Fail closed when a code is used in a stage it is not scoped to."""
    rc = get_reason_code(code)
    if stage_id not in rc.stage_ids:
        _fail(
            STOP_DSR_STAGE_INCOMPATIBLE_REASON,
            f"reason code {code!r} not allowed in stage {stage_id!r} "
            f"(allowed: {sorted(rc.stage_ids)})",
        )


def validate_exclusion(exclusion: ExclusionRecord, stage_id: str) -> None:
    """Validate one exclusion against the registry (D04 rule set).

    Fails closed on: unknown reason, stage-incompatible reason, multiple
    primary reasons, missing primary reason.
    """
    if not exclusion.primary_reason_code:
        _fail(STOP_DSR_MISSING_PRIMARY_REASON, f"missing primary reason: {exclusion.task_id}")
    if exclusion.primary_reason_code.startswith(";") or ";" in exclusion.primary_reason_code:
        _fail(
            STOP_DSR_MULTIPLE_PRIMARY_REASONS,
            f"multiple primary reasons for {exclusion.task_id}",
        )
    rc = get_reason_code(exclusion.primary_reason_code)
    if stage_id not in rc.stage_ids:
        _fail(
            STOP_DSR_STAGE_INCOMPATIBLE_REASON,
            f"reason code {rc.code!r} not allowed in stage {stage_id!r}",
        )


def registry_to_dict() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "reason_code_version": REASON_CODE_VERSION,
        "created_at_utc": "2026-10-05T00:00:00Z",
        "reason_codes": [rc.to_dict() for rc in REGISTERED_REASON_CODES],
    }


def write_registry(path: str | Path) -> None:
    from benchmark.posteligibility.hashing import canonical_json

    Path(path).write_text(canonical_json(registry_to_dict()) + "\n", encoding="utf-8")


def load_registry(path: str | Path) -> dict[str, Any]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return dict(payload)


def _fail_if_primary_missing(exclusions: list[ExclusionRecord]) -> None:
    for ex in exclusions:
        if not ex.primary_reason_code:
            _fail(STOP_DSR_MISSING_PRIMARY_REASON, f"missing primary reason: {ex.task_id}")


def _fail_if_multiple_primary(exclusions: list[ExclusionRecord]) -> None:
    for ex in exclusions:
        primaries = [s for s in ex.secondary_reason_codes if s == ex.primary_reason_code]
        if primaries:
            _fail(
                STOP_DSR_MULTIPLE_PRIMARY_REASONS,
                f"duplicate primary reason for {ex.task_id}",
            )


__all__ = [
    "REGISTERED_REASON_CODES",
    "REASON_CODE_VERSION",
    "ReasonCode",
    "get_reason_code",
    "assert_stage_compatible",
    "validate_exclusion",
    "registry_to_dict",
    "write_registry",
    "load_registry",
    "STAGE_U00",
    "STAGE_U01",
    "STAGE_U02",
    "STAGE_U03",
    "STAGE_Q00",
    "STAGE_U04",
    "STAGE_U05",
    "STAGE_U06",
    "STAGE_U07",
    "STAGE_S01",
]
