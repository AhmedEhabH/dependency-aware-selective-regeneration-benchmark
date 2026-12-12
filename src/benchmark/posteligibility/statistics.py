"""Paired statistics engine (B10).

Preserves task alignment: statistics are computed from aligned rows keyed by
the shared task identity. The engine NEVER chooses scientific thresholds on its
own: every threshold (alpha, margins) must be registered in a
:class:`ThresholdRegistry` first, and using an unregistered threshold raises
``STOP_UNREGISTERED_THRESHOLD``.

The statistics are pure, deterministic functions of the aligned rows.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any

from benchmark.posteligibility.errors import (
    STOP_UNREGISTERED_THRESHOLD,
    PostEligibilityStopError,
)
from benchmark.posteligibility.hashing import canonical_sha256

Z975 = 1.959963984540054


# ---------------------------------------------------------------------------
# Threshold registry
# ---------------------------------------------------------------------------
@dataclass
class ThresholdRegistry:
    """Registry of explicitly registered scientific thresholds.

    The engine refuses to use any threshold that is not registered, so no
    threshold is silently invented. ``register`` is idempotent (re-registering
    the same value is a no-op; a different value is an error).
    """

    _values: dict[str, float] = field(default_factory=dict)

    def register(self, name: str, value: float) -> None:
        if name in self._values and self._values[name] != value:
            raise ValueError(f"threshold {name} already registered with a different value")
        self._values[name] = float(value)

    def require(self, name: str) -> float:
        if name not in self._values:
            raise PostEligibilityStopError(
                STOP_UNREGISTERED_THRESHOLD,
                f"unregistered threshold: {name}",
            )
        return self._values[name]

    def has(self, name: str) -> bool:
        return name in self._values

    def as_dict(self) -> dict[str, float]:
        return dict(sorted(self._values.items()))

    def copy(self) -> ThresholdRegistry:
        return ThresholdRegistry(dict(self._values))


# ---------------------------------------------------------------------------
# Paired 2x2 statistics (one row per task, two arms)
# ---------------------------------------------------------------------------
def paired_table(rows: list[tuple[str, bool, bool]]) -> dict[str, Any]:
    """2x2 table over aligned rows: a=both pass, b=A only, c=B only, d=neither."""
    a = b = c = d = 0
    for _tid, va, vb in rows:
        if va and vb:
            a += 1
        elif va and not vb:
            b += 1
        elif not va and vb:
            c += 1
        else:
            d += 1
    return {"a_both": a, "b_a_only": b, "c_b_only": c, "d_neither": d, "n": len(rows)}


def _log_comb(n: int, k: int) -> float:
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def binom_pmf(k: int, n: int, p: float) -> float:
    if k < 0 or k > n:
        return 0.0
    if p <= 0.0:
        return 1.0 if k == 0 else 0.0
    if p >= 1.0:
        return 1.0 if k == n else 0.0
    return math.exp(_log_comb(n, k) + k * math.log(p) + (n - k) * math.log1p(-p))


def binom_cdf(k: int, n: int, p: float) -> float:
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    return min(1.0, sum(binom_pmf(i, n, p) for i in range(k + 1)))


def mcnemar_exact(b: int, c: int) -> float:
    m = b + c
    if m == 0:
        return 1.0
    return min(1.0, 2.0 * binom_cdf(min(b, c), m, 0.5))


def mcnemar_midp(b: int, c: int) -> float:
    m = b + c
    if m == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2.0 * (binom_cdf(k, m, 0.5) - 0.5 * binom_pmf(k, m, 0.5)))


def wilson(x: int, n: int, z: float = Z975) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 1.0)
    p = x / n
    den = 1 + z * z / n
    cen = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, cen - half), min(1.0, cen + half))


def newcombe10_ci(a: int, b: int, c: int, d: int, z: float = Z975) -> tuple[float, float]:
    """Newcombe (1998) method 10 for p1 - p2 (paired proportions)."""
    n = a + b + c + d
    if n <= 0:
        return (-1.0, 1.0)
    x1, x2 = a + b, a + c
    p1, p2 = x1 / n, x2 / n
    l1, u1 = wilson(x1, n, z)
    l2, u2 = wilson(x2, n, z)
    den = (a + b) * (c + d) * (a + c) * (b + d)
    phi = 0.0 if den == 0 else (a * d - b * c) / math.sqrt(den)
    dlt = p1 - p2
    lo = dlt - math.sqrt(max(0.0, (p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2))
    hi = dlt + math.sqrt(max(0.0, (u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2))
    return (max(-1.0, lo), min(1.0, hi))


def tango_ci(b: int, c: int, n: int, z: float = Z975) -> tuple[float, float]:
    """Tango (1998) asymptotic score interval for a paired difference."""

    def _stat(d0: float) -> float:
        a_ = 2.0 * n
        bb = -b - c + (2.0 * n - b + c) * d0
        cc = -c * d0 * (1.0 - d0)
        disc = max(0.0, bb * bb - 4.0 * a_ * cc)
        p21 = min(max((-bb + math.sqrt(disc)) / (2.0 * a_), 0.0), 1.0)
        var = n * (2.0 * p21 + d0 * (1.0 - d0))
        num = b - c - n * d0
        if var <= 0.0:
            return 0.0 if num == 0 else math.copysign(math.inf, num)
        return num / math.sqrt(var)

    if n <= 0:
        return (-1.0, 1.0)
    eps = 1e-12
    lo_end, hi_end = -1.0 + eps, 1.0 - eps

    def _bisect(f: Any, lo: float, hi: float, iters: int = 200) -> float:
        flo = f(lo)
        for _ in range(iters):
            mid = (lo + hi) / 2
            fm = f(mid)
            if (fm > 0) == (flo > 0):
                lo, flo = mid, fm
            else:
                hi = mid
        return (lo + hi) / 2

    lower = -1.0 if _stat(lo_end) <= z else _bisect(lambda d: _stat(d) - z, lo_end, (b - c) / n)
    upper = 1.0 if _stat(hi_end) >= -z else _bisect(lambda d: _stat(d) + z, (b - c) / n, hi_end)
    return (lower, upper)


# ---------------------------------------------------------------------------
# Paired analysis preserving task alignment
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class PairedStats:
    arm_a: str
    arm_b: str
    rows: tuple[tuple[str, bool, bool], ...]
    table: dict[str, Any]
    delta: float
    n: int
    mcnemar_exact_p: float
    mcnemar_midp_p: float
    tango_95: tuple[float, float]
    newcombe10_95: tuple[float, float]
    thresholds_used: dict[str, float]
    stats_sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "arm_a": self.arm_a,
            "arm_b": self.arm_b,
            "n": self.n,
            "rows": [{"task_id": t, "a": va, "b": vb} for (t, va, vb) in self.rows],
            "table": self.table,
            "delta": self.delta,
            "mcnemar_exact_p": self.mcnemar_exact_p,
            "mcnemar_midp_p": self.mcnemar_midp_p,
            "tango_95": list(self.tango_95),
            "newcombe10_95": list(self.newcombe10_95),
            "thresholds_used": dict(sorted(self.thresholds_used.items())),
            "stats_sha256": self.stats_sha256,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> PairedStats:
        return cls(
            arm_a=str(payload["arm_a"]),
            arm_b=str(payload["arm_b"]),
            rows=tuple(
                (str(r["task_id"]), bool(r["a"]), bool(r["b"])) for r in payload["rows"]
            ),
            table=payload["table"],
            delta=float(payload["delta"]),
            n=int(payload["n"]),
            mcnemar_exact_p=float(payload["mcnemar_exact_p"]),
            mcnemar_midp_p=float(payload["mcnemar_midp_p"]),
            tango_95=(float(payload["tango_95"][0]), float(payload["tango_95"][1])),
            newcombe10_95=(float(payload["newcombe10_95"][0]), float(payload["newcombe10_95"][1])),
            thresholds_used={str(k): float(v) for k, v in payload["thresholds_used"].items()},
            stats_sha256=str(payload.get("stats_sha256", "")),
        )


class PairedStatisticsEngine:
    """Paired statistics over aligned task x arm rows.

    ``alpha_name`` (default ``"alpha"``) must be registered in the
    :class:`ThresholdRegistry` before ``analyze`` is called, else
    ``STOP_UNREGISTERED_THRESHOLD``.
    """

    def __init__(self, registry: ThresholdRegistry, alpha_name: str = "alpha") -> None:
        self._registry = registry
        self._alpha_name = alpha_name

    def analyze(
        self,
        arm_a: str,
        arm_b: str,
        rows: list[tuple[str, bool, bool]],
    ) -> PairedStats:
        alpha = self._registry.require(self._alpha_name)
        z = _z_from_alpha(alpha)
        table = paired_table(rows)
        n = table["n"]
        delta = (table["b_a_only"] - table["c_b_only"]) / n if n else 0.0
        mcnemar_e = mcnemar_exact(table["b_a_only"], table["c_b_only"])
        mcnemar_m = mcnemar_midp(table["b_a_only"], table["c_b_only"])
        tg = tango_ci(table["b_a_only"], table["c_b_only"], n, z)
        nw = newcombe10_ci(
            table["a_both"], table["b_a_only"], table["c_b_only"], table["d_neither"], z
        )
        tg_pair: tuple[float, float] = (float(tg[0]), float(tg[1]))
        nw_pair: tuple[float, float] = (float(nw[0]), float(nw[1]))
        payload = {
            "arm_a": arm_a,
            "arm_b": arm_b,
            "n": n,
            "rows": [{"task_id": t, "a": va, "b": vb} for (t, va, vb) in rows],
            "table": table,
            "delta": delta,
            "mcnemar_exact_p": mcnemar_e,
            "mcnemar_midp_p": mcnemar_m,
            "tango_95": list(tg_pair),
            "newcombe10_95": list(nw_pair),
            "thresholds_used": {self._alpha_name: alpha},
        }
        return PairedStats(
            arm_a=arm_a,
            arm_b=arm_b,
            rows=tuple(rows),
            table=table,
            delta=delta,
            n=n,
            mcnemar_exact_p=mcnemar_e,
            mcnemar_midp_p=mcnemar_m,
            tango_95=tg_pair,
            newcombe10_95=nw_pair,
            thresholds_used={self._alpha_name: alpha},
            stats_sha256=canonical_sha256(payload),
        )

    def bootstrap_mean_diff(
        self, diffs: list[float], *, seed: int, reps: int
    ) -> dict[str, Any]:
        """Deterministic percentile bootstrap of the mean of per-task diffs."""
        rng = random.Random(seed)
        n = len(diffs)
        if n == 0:
            return {"n": 0, "mean": None, "percentile_95": None}
        ms = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(reps))
        return {
            "n": n,
            "mean": sum(diffs) / n,
            "percentile_95": [ms[int(0.025 * reps)], ms[int(0.975 * reps) - 1]],
            "reps": reps,
            "seed": seed,
        }


def _z_from_alpha(alpha: float) -> float:
    if not (0 < alpha < 1):
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")
    # Two-sided standard-normal quantile via the inverse error function.
    return _normal_ppf(1 - alpha / 2)


def _normal_ppf(p: float) -> float:
    # Abramowitz & Stegun 26.2.23 (rational approximation).
    if p <= 0.0:
        return -math.inf
    if p >= 1.0:
        return math.inf
    t = math.sqrt(-2.0 * math.log(min(p, 1 - p) if p > 0.5 else p))
    a0, a1, a2 = 2.515517, 0.802853, 0.010328
    b1, b2, b3 = 1.432788, 0.189269, 0.001308
    x = t - (a0 + a1 * t + a2 * t * t) / (1 + b1 * t + b2 * t * t + b3 * t * t * t)
    return x if p > 0.5 else -x
