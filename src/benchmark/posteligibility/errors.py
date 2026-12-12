"""STOP tokens and the engine-stop exception for the post-eligibility engine.

Every fail-to-pass (F2P) condition in the mission maps to exactly one STOP
token. The engine raises ``PostEligibilityStopError`` carrying the token; audit
code asserts that each F2P condition maps to its token.
"""
from __future__ import annotations

# F2P conditions (from the mission atomic map). Each maps to a STOP token.
STOP_SELECTOR_LEAKAGE_BEFORE_READY = "STOP_SELECTOR_LEAKAGE_BEFORE_READY"
STOP_MEMBERSHIP_MUTATION = "STOP_MEMBERSHIP_MUTATION"
STOP_MISSING_ARM = "STOP_MISSING_ARM"
STOP_DUPLICATE_TASK = "STOP_DUPLICATE_TASK"
STOP_MISMATCHED_TASK_IDS = "STOP_MISMATCHED_TASK_IDS"
STOP_MISSING_RAW_EVIDENCE = "STOP_MISSING_RAW_EVIDENCE"
STOP_HASH_DRIFT = "STOP_HASH_DRIFT"
STOP_UNREGISTERED_THRESHOLD = "STOP_UNREGISTERED_THRESHOLD"
STOP_REAL_M17_OUTCOME_INPUT = "STOP_REAL_M17_OUTCOME_INPUT"
# Additional engine-internal stop tokens (not part of the required F2P list).
STOP_NOT_READY = "STOP_NOT_READY"
STOP_SCOPE_NOT_FROZEN = "STOP_SCOPE_NOT_FROZEN"
STOP_ALIGNMENT_EMPTY = "STOP_ALIGNMENT_EMPTY"

# DSR (Dataset Selection Record) stop tokens (M17 DSR mission).
STOP_DSR_SCHEMA_INVALID = "STOP_DSR_SCHEMA_INVALID"
STOP_DSR_UNKNOWN_REASON = "STOP_DSR_UNKNOWN_REASON"
STOP_DSR_STAGE_INCOMPATIBLE_REASON = "STOP_DSR_STAGE_INCOMPATIBLE_REASON"
STOP_DSR_MULTIPLE_PRIMARY_REASONS = "STOP_DSR_MULTIPLE_PRIMARY_REASONS"
STOP_DSR_MISSING_PRIMARY_REASON = "STOP_DSR_MISSING_PRIMARY_REASON"
STOP_DSR_CONSERVATION_FAIL = "STOP_DSR_CONSERVATION_FAIL"
STOP_DSR_SELECTOR_LEAKAGE = "STOP_DSR_SELECTOR_LEAKAGE"
STOP_DSR_CHAIN_MISMATCH = "STOP_DSR_CHAIN_MISMATCH"
STOP_DSR_REASON_CODE_MISSING = "STOP_DSR_REASON_CODE_MISSING"
STOP_DSR_SOURCE_HASH_DRIFT = "STOP_DSR_SOURCE_HASH_DRIFT"
STOP_FUTURE_FROM_V1_OUTCOME = "STOP_FUTURE_FROM_V1_OUTCOME"

POSTELIGIBILITY_STOP_TOKENS: tuple[str, ...] = (
    STOP_SELECTOR_LEAKAGE_BEFORE_READY,
    STOP_MEMBERSHIP_MUTATION,
    STOP_MISSING_ARM,
    STOP_DUPLICATE_TASK,
    STOP_MISMATCHED_TASK_IDS,
    STOP_MISSING_RAW_EVIDENCE,
    STOP_HASH_DRIFT,
    STOP_UNREGISTERED_THRESHOLD,
    STOP_REAL_M17_OUTCOME_INPUT,
)


class PostEligibilityStopError(RuntimeError):
    """Raised when a fail-to-pass condition is detected.

    Carries a stable ``token`` from :data:`POSTELIGIBILITY_STOP_TOKENS` plus a
    human-readable ``detail`` describing the exact violation.
    """

    def __init__(self, token: str, detail: str) -> None:
        _additional = (
            STOP_NOT_READY,
            STOP_SCOPE_NOT_FROZEN,
            STOP_ALIGNMENT_EMPTY,
            STOP_DSR_SCHEMA_INVALID,
            STOP_DSR_UNKNOWN_REASON,
            STOP_DSR_STAGE_INCOMPATIBLE_REASON,
            STOP_DSR_MULTIPLE_PRIMARY_REASONS,
            STOP_DSR_MISSING_PRIMARY_REASON,
            STOP_DSR_CONSERVATION_FAIL,
            STOP_DSR_SELECTOR_LEAKAGE,
            STOP_DSR_CHAIN_MISMATCH,
            STOP_DSR_REASON_CODE_MISSING,
            STOP_DSR_SOURCE_HASH_DRIFT,
            STOP_FUTURE_FROM_V1_OUTCOME,
        )
        if token not in POSTELIGIBILITY_STOP_TOKENS and token not in _additional:
            raise ValueError(f"unregistered STOP token: {token}")
        super().__init__(f"{token}: {detail}")
        self.token = token
        self.detail = detail


def raise_stop(token: str, detail: str) -> None:
    raise PostEligibilityStopError(token, detail)
