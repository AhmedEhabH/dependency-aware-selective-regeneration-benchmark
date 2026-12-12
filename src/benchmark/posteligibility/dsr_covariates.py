"""Covariate / attrition summarizer (D07).

Produces DESCRIPTIVE-ONLY summaries for each transition by known pre-outcome
covariates. Requirements:

- No outcome-derived covariate is allowed. Covariates are supplied by the caller
  from pre-outcome frozen sources only; this module never reads selector output.
- Missing optional covariates are REPORTED, never silently imputed.
- Deterministic ordering of all outputs.
- Numeric summaries are stable: n, median, IQR, mean, min, max.
- Categorical counts conserve N (sum of counts == N).
- Standardized difference may be reported numerically but NO pass/fail cutoff is
  imposed (Section 10 of the mission).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from statistics import median
from typing import Any

import numpy as np

# Covariates expected from the frozen frame/census sources (pre-outcome).
DEFAULT_COVARIATE_KEYS: tuple[str, ...] = (
    "era",
    "installer_mechanism",
    "changed_file_count",
    "patch_change_size",
    "test_file_count",
    "gold_impacted_file_count",
    "commit_year",
    "task_stratum",
)


@dataclass(frozen=True)
class NumericSummary:
    n: int
    median: float | None
    iqr: tuple[float | None, float | None]
    mean: float | None
    min: float | None
    max: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "n": self.n,
            "median": self.median,
            "iqr": [self.iqr[0], self.iqr[1]],
            "mean": self.mean,
            "min": self.min,
            "max": self.max,
        }


@dataclass(frozen=True)
class CategoricalSummary:
    counts: dict[str, int] = field(default_factory=dict)
    n: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "counts": dict(sorted(self.counts.items())),
            "n": self.n,
            "percentages": {
                k: round(100.0 * v / self.n, 4) if self.n else 0.0
                for k, v in sorted(self.counts.items())
            },
        }


def summarize_numeric(values: Sequence[float | int]) -> NumericSummary:
    """Descriptive numeric summary; missing values are dropped and reported by caller."""
    nums = [float(v) for v in values if v is not None]
    n = len(nums)
    if n == 0:
        return NumericSummary(n=0, median=None, iqr=(None, None), mean=None, min=None, max=None)
    arr = np.asarray(nums, dtype=float)
    q1, q3 = np.percentile(arr, [25, 75])
    return NumericSummary(
        n=n,
        median=float(median(nums)),
        iqr=(float(q1), float(q3)),
        mean=float(np.mean(arr)),
        min=float(np.min(arr)),
        max=float(np.max(arr)),
    )


def summarize_categorical(values: Iterable[str]) -> CategoricalSummary:
    """Categorical counts. Conserves N: sum(counts) == n (no missing imputed)."""
    counted: dict[str, int] = {}
    n = 0
    for v in values:
        # missing category reported as a sentinel, never imputed
        key = "<missing>" if v is None else str(v)
        counted[key] = counted.get(key, 0) + 1
        n += 1
    return CategoricalSummary(counts=counted, n=n)


@dataclass(frozen=True)
class AttritionSummary:
    """Covariate summary for a transition (before / included / excluded)."""

    covariate: str
    kind: str  # "numeric" | "categorical"
    before: dict[str, Any]
    included: dict[str, Any]
    excluded: dict[str, Any]
    missing_reported: list[str] = field(default_factory=list)
    present_n: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "covariate": self.covariate,
            "kind": self.kind,
            "before": self.before,
            "included": self.included,
            "excluded": self.excluded,
            "missing_reported": self.missing_reported,
            "present_n": self.present_n,
        }


def summarize_covariate(
    covariate: str,
    before: Sequence[Any],
    included: Sequence[Any],
    excluded: Sequence[Any],
) -> AttritionSummary:
    """Summarize one covariate across before/included/excluded.

    Numeric covariates -> NumericSummary; categorical -> CategoricalSummary.
    Missing values are reported via ``missing_reported`` (list of counts), never
    imputed. ``present_n`` is the count of non-missing before-values.
    """
    is_numeric = all(
        isinstance(v, (int, float)) for v in before if v is not None
    ) and any(v is not None for v in before)
    kind = "numeric" if is_numeric else "categorical"

    if kind == "numeric":
        before_sum: dict[str, Any] = summarize_numeric([v for v in before]).to_dict()
        included_sum: dict[str, Any] = summarize_numeric([v for v in included]).to_dict()
        excluded_sum: dict[str, Any] = summarize_numeric([v for v in excluded]).to_dict()
    else:
        before_sum = summarize_categorical(before).to_dict()
        included_sum = summarize_categorical(included).to_dict()
        excluded_sum = summarize_categorical(excluded).to_dict()

    missing_before = sum(1 for v in before if v is None)
    missing_included = sum(1 for v in included if v is None)
    missing_excluded = sum(1 for v in excluded if v is None)

    return AttritionSummary(
        covariate=covariate,
        kind=kind,
        before=before_sum,
        included=included_sum,
        excluded=excluded_sum,
        missing_reported=[
            f"before={missing_before}",
            f"included={missing_included}",
            f"excluded={missing_excluded}",
        ],
        present_n=len(before) - missing_before,
    )


def build_attrition_block(
    covariates: Mapping[str, Sequence[Any]],
    included: Mapping[str, Sequence[Any]],
    excluded: Mapping[str, Sequence[Any]],
    *,
    covariate_keys: Iterable[str] = DEFAULT_COVARIATE_KEYS,
) -> dict[str, Any]:
    """Build the DSR ``strata`` + ``representativeness`` block.

    Deterministic: summary order follows ``covariate_keys`` then sorted names.
    Missing covariates are listed in ``representativeness.limitations``.
    """
    keys = list(dict.fromkeys([*covariate_keys, *sorted(set(covariates) - set(covariate_keys))]))
    missing_covariates = [k for k in keys if k not in covariates]
    present = [k for k in keys if k in covariates]

    strata: dict[str, Any] = {}
    for k in present:
        strata[k] = summarize_covariate(
            k,
            list(covariates[k]),
            list(included.get(k, [])),
            list(excluded.get(k, [])),
        ).to_dict()

    limitations = (
        "Missing optional covariates reported, not imputed: "
        + (", ".join(sorted(missing_covariates)) if missing_covariates else "none")
        + ". Descriptive-only; no pass/fail cutoff applied to any difference."
    )

    return {
        "strata": strata,
        "representativeness": {
            "covariates_used": present,
            "descriptive_difference": (
                "Observed covariate balance / attrition profile. Descriptive only."
            ),
            "limitations": limitations,
            "missing_covariates_reported": sorted(missing_covariates),
        },
    }


def verify_categorical_counts_conserve(
    summary: dict[str, Any], total_n: int
) -> bool:
    """Conservation check for categorical summaries: sum(counts) == N."""
    counts = summary["counts"]
    return int(sum(int(v) for v in counts.values())) == int(total_n)


__all__ = [
    "NumericSummary",
    "CategoricalSummary",
    "AttritionSummary",
    "summarize_numeric",
    "summarize_categorical",
    "summarize_covariate",
    "build_attrition_block",
    "verify_categorical_counts_conserve",
    "DEFAULT_COVARIATE_KEYS",
]
