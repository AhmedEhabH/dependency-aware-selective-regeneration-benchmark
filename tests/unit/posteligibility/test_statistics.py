"""Tests for the paired statistics engine (B10)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.errors import (
    STOP_UNREGISTERED_THRESHOLD,
    PostEligibilityStopError,
)
from benchmark.posteligibility.statistics import (
    PairedStatisticsEngine,
    ThresholdRegistry,
    mcnemar_exact,
    mcnemar_midp,
    paired_table,
    tango_ci,
    wilson,
)


def test_threshold_registry_require_unregistered_stops() -> None:
    engine = PairedStatisticsEngine(ThresholdRegistry())
    with pytest.raises(PostEligibilityStopError) as excinfo:
        engine.analyze("arm_a", "arm_b", [("t", True, False)])
    assert excinfo.value.token == STOP_UNREGISTERED_THRESHOLD


def test_threshold_registry_register_override_forbidden() -> None:
    reg = ThresholdRegistry()
    reg.register("alpha", 0.05)
    with pytest.raises(ValueError):
        reg.register("alpha", 0.10)


def test_threshold_registry_repr() -> None:
    reg = ThresholdRegistry()
    reg.register("alpha", 0.05)
    assert reg.as_dict() == {"alpha": 0.05}
    assert reg.copy().as_dict() == {"alpha": 0.05}


def test_paired_table_counts() -> None:
    rows = [
        ("t1", True, True),   # a
        ("t2", True, False),  # b
        ("t3", False, True),  # c
        ("t4", False, False),  # d
    ]
    t = paired_table(rows)
    assert t == {"a_both": 1, "b_a_only": 1, "c_b_only": 1, "d_neither": 1, "n": 4}


def test_paired_analysis_with_registered_alpha() -> None:
    reg = ThresholdRegistry()
    reg.register("alpha", 0.05)
    engine = PairedStatisticsEngine(reg)
    rows = [("t1", True, True), ("t2", True, False), ("t3", False, True), ("t4", False, False)]
    stats = engine.analyze("arm_a", "arm_b", rows)
    assert stats.n == 4
    assert stats.delta == 0.0
    assert stats.mcnemar_exact_p == 1.0
    assert stats.mcnemar_midp_p == pytest.approx(1.0, abs=1e-9)
    assert stats.stats_sha256


def test_paired_analysis_preserves_rows() -> None:
    reg = ThresholdRegistry()
    reg.register("alpha", 0.05)
    engine = PairedStatisticsEngine(reg)
    rows = [(f"t{i}", i % 2 == 0, i % 3 == 0) for i in range(12)]
    stats = engine.analyze("arm_a", "arm_b", rows)
    # Exact task identity order is preserved.
    assert [r[0] for r in stats.rows] == [f"t{i}" for i in range(12)]
    assert stats.table["n"] == 12


def test_paired_analysis_deterministic() -> None:
    reg = ThresholdRegistry()
    reg.register("alpha", 0.05)
    engine = PairedStatisticsEngine(reg)
    rows = [(f"t{i}", i % 2 == 0, i % 3 == 0) for i in range(20)]
    a = engine.analyze("arm_a", "arm_b", rows).to_dict()
    b = engine.analyze("arm_a", "arm_b", rows).to_dict()
    assert a == b


def test_mcnemar() -> None:
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_midp(0, 0) == 1.0
    p = mcnemar_exact(10, 0)
    assert 0 < p < 1


def test_wilson_interval() -> None:
    lo, hi = wilson(50, 100)
    assert lo < 0.5 < hi


def test_tango_ci_boundary() -> None:
    lo, hi = tango_ci(0, 0, 4)
    assert lo <= 0 <= hi


def test_delta_sign() -> None:
    reg = ThresholdRegistry()
    reg.register("alpha", 0.05)
    engine = PairedStatisticsEngine(reg)
    # arm_a wins 3 tasks more than arm_b => positive delta.
    rows = [(f"t{i}", i < 3, False) for i in range(10)]
    stats = engine.analyze("arm_a", "arm_b", rows)
    assert stats.delta == 0.3
    assert stats.table["b_a_only"] == 3


def test_bootstrap_mean_diff_deterministic() -> None:
    reg = ThresholdRegistry()
    reg.register("alpha", 0.05)
    engine = PairedStatisticsEngine(reg)
    a = engine.bootstrap_mean_diff([1.0, 2.0, 3.0], seed=5, reps=100)
    b = engine.bootstrap_mean_diff([1.0, 2.0, 3.0], seed=5, reps=100)
    assert a == b
    assert a["mean"] == 2.0


def test_bootstrap_empty() -> None:
    reg = ThresholdRegistry()
    reg.register("alpha", 0.05)
    engine = PairedStatisticsEngine(reg)
    out = engine.bootstrap_mean_diff([], seed=5, reps=100)
    assert out["n"] == 0


def test_no_scientific_threshold_default() -> None:
    """The statistics module must not hardcode alpha/margin values."""
    import benchmark.posteligibility.statistics as stats

    src = stats.__file__
    with open(src, encoding="utf-8") as fh:
        text = fh.read()
    assert "alpha = 0.05" not in text
    assert "margin" not in text or "Z975" in text
