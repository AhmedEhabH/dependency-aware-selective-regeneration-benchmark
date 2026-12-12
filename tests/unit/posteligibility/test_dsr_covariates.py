"""Tests for the covariate / attrition summarizer (D07)."""
from __future__ import annotations

from benchmark.posteligibility.dsr_covariates import (
    build_attrition_block,
    summarize_categorical,
    summarize_covariate,
    summarize_numeric,
    verify_categorical_counts_conserve,
)


def test_numeric_summary_stable():
    a = summarize_numeric([1, 2, 3, 4, 100])
    b = summarize_numeric([1, 2, 3, 4, 100])
    assert a.to_dict() == b.to_dict()
    assert a.n == 5
    assert a.median == 3.0
    assert a.min == 1.0
    assert a.max == 100.0


def test_numeric_summary_ignores_none():
    s = summarize_numeric([1, None, 2, None])
    assert s.n == 2
    assert s.min == 1.0
    assert s.max == 2.0


def test_empty_numeric_summary():
    s = summarize_numeric([])
    assert s.n == 0
    assert s.median is None and s.mean is None


def test_categorical_counts_conserve_n():
    s = summarize_categorical(["a", "b", "a", "c", "b", "a"])
    assert s.n == 6
    assert s.counts == {"a": 3, "b": 2, "c": 1}
    assert verify_categorical_counts_conserve(s.to_dict(), 6)


def test_categorical_missing_reported_not_imputed():
    s = summarize_categorical(["a", None, "a"])
    assert s.counts.get("<missing>") == 1
    assert s.n == 3


def test_missing_optional_covariate_is_reported():
    block = build_attrition_block(
        covariates={"era": ["py39", "py312"]},
        included={"era": ["py39"]},
        excluded={"era": ["py312"]},
        covariate_keys=["era", "installer_mechanism", "changed_file_count"],
    )
    miss = block["representativeness"]["missing_covariates_reported"]
    assert "installer_mechanism" in miss
    assert "changed_file_count" in miss


def test_deterministic_ordering():
    a = build_attrition_block(
        covariates={"era": ["b", "a"], "n_files": [1, 2]},
        included={"era": ["a"], "n_files": [1]},
        excluded={"era": ["b"], "n_files": [2]},
    )
    b = build_attrition_block(
        covariates={"n_files": [2, 1], "era": ["a", "b"]},
        included={"n_files": [1], "era": ["a"]},
        excluded={"n_files": [2], "era": ["b"]},
    )
    assert a == b


def test_categorical_covariate_summary():
    s = summarize_covariate(
        "era",
        before=["py39", "py312", "py38"],
        included=["py39"],
        excluded=["py312", "py38"],
    )
    assert s.kind == "categorical"
    assert s.before["counts"]["py39"] == 1
    assert s.excluded["counts"]["py312"] == 1


def test_numeric_covariate_summary():
    s = summarize_covariate(
        "changed_file_count",
        before=[1, 2, 3],
        included=[1],
        excluded=[2, 3],
    )
    assert s.kind == "numeric"
    assert s.before["n"] == 3
    assert s.included["min"] == 1.0


def test_build_attrition_block_has_no_outcome_covariate():
    block = build_attrition_block(
        covariates={"era": ["py39"]},
        included={"era": ["py39"]},
        excluded={"era": []},
    )
    used = block["representativeness"]["covariates_used"]
    assert not any("score" in u or "pass" in u or "result" in u for u in used)
