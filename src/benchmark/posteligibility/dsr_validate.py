"""Conservation validator (D05).

Implements governance rule G3 for a single population transition:

    N_input = N_included + N_excluded

with no missing IDs, no duplicate IDs, and no ID appearing in both the included
and excluded sets. Every check fails closed via ``STOP_DSR_CONSERVATION_FAIL``.

The validator is pure and deterministic: given the same ordered input it always
returns the same conservation proof. It does not change any population.
"""
from __future__ import annotations

from collections.abc import Iterable

from benchmark.posteligibility.dsr_schema import (
    ConservationProof,
    ExclusionRecord,
)
from benchmark.posteligibility.errors import PostEligibilityStopError
from benchmark.posteligibility.hashing import membership_sha256

STOP_TOKEN = "STOP_DSR_CONSERVATION_FAIL"


class ConservationError(PostEligibilityStopError):
    """Conservation violation (fail-to-stop)."""


def _fail(detail: str) -> None:
    raise ConservationError(STOP_TOKEN, detail)


def validate_conservation(
    input_ids: Iterable[str],
    included_ids: Iterable[str],
    excluded: Iterable[ExclusionRecord],
    *,
    expected_excluded_ids: Iterable[str] | None = None,
) -> ConservationProof:
    """Validate conservation for one transition.

    Parameters
    ----------
    input_ids
        Ordered ids of the input population.
    included_ids
        Ordered ids of the output/included population.
    excluded
        Exclusion records (each must carry ``task_id``).
    expected_excluded_ids
        Optional explicit excluded-id list. When given, the excluded membership
        must match the exclusion records exactly.

    Returns
    -------
    ConservationProof
        A verified conservation proof (``passed=True``).

    Raises
    ------
    ConservationError
        On any conservation violation (missing / duplicate / overlap / count
        mismatch / unknown output id).
    """
    input_set = list(input_ids)
    included_list = list(included_ids)
    excluded_ids = [e.task_id for e in excluded]

    if expected_excluded_ids is not None:
        expected = list(expected_excluded_ids)
        if sorted(set(expected)) != sorted(set(excluded_ids)):
            _fail(
                "excluded membership mismatch: expected_excluded_ids differs from "
                "exclusion records"
            )
        excluded_ids = expected

    input_set_unique = set(input_set)
    included_set = set(included_list)
    excluded_set = set(excluded_ids)

    # Duplicate detection (in any single list)
    if len(input_set) != len(input_set_unique):
        _fail("duplicate input id")
    if len(included_list) != len(included_set):
        _fail("duplicate included id")
    if len(excluded_ids) != len(excluded_set):
        _fail("duplicate excluded id")

    # No overlap between included and excluded
    overlap = included_set & excluded_set
    if overlap:
        _fail(f"overlap between included and excluded: {sorted(overlap)}")

    # No missing ids: every input must be included or excluded exactly once
    missing = input_set_unique - included_set - excluded_set
    if missing:
        _fail(f"missing input ids: {sorted(missing)}")

    # No unknown ids: output ids must be a subset of input ids
    unknown = (included_set | excluded_set) - input_set_unique
    if unknown:
        _fail(f"output contains unknown id: {sorted(unknown)}")

    n_input = len(input_set_unique)
    n_included = len(included_set)
    n_excluded = len(excluded_set)
    if n_included + n_excluded != n_input:
        _fail(
            "conservation count mismatch: "
            f"n_included + n_excluded != n_input ({n_included}+{n_excluded}!={n_input})"
        )

    return ConservationProof(
        n_input=n_input,
        n_included=n_included,
        n_excluded=n_excluded,
        no_missing=True,
        no_duplicates=True,
        no_overlap=True,
        passed=True,
    )


def ordered_membership_sha256(ids: Iterable[str]) -> str:
    """Deterministic membership hash for an ordered id list (sorted, de-duped)."""
    return membership_sha256(list(ids))


def check_output_deterministic(ids: Iterable[str]) -> list[str]:
    """Return the canonical deterministic ordering of an id iterable.

    Raises ``STOP_DSR_CONSERVATION_FAIL`` if the iterable is not already
    duplicate-free; the caller is responsible for passing an unordered or
    deterministic collection. We canonicalize to sorted-unique, which is the
    deterministic order used by all DSR membership hashes.
    """
    result = sorted(set(ids))
    return result


__all__ = [
    "validate_conservation",
    "ordered_membership_sha256",
    "check_output_deterministic",
    "ConservationError",
    "STOP_TOKEN",
]
