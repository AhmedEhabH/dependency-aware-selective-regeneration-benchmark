"""Tests for the fake-world integration pipeline (B12) and audit (B13)."""
from __future__ import annotations

import json

import pytest

from benchmark.posteligibility.audit import F2P_CONDITIONS, run_audit
from benchmark.posteligibility.errors import (
    STOP_REAL_M17_OUTCOME_INPUT,
    PostEligibilityStopError,
)
from benchmark.posteligibility.pipeline import (
    PostEligibilityPipeline,
    assert_no_real_m17_input,
)
from benchmark.posteligibility.schemas import ReadyManifest


def test_pipeline_runs_end_to_end(fake_world, threshold_registry, fake_out_dir) -> None:
    result = PostEligibilityPipeline(fake_world, threshold_registry).run(fake_out_dir)
    assert result.ready_manifest.frozen is True
    assert len(result.ready_manifest.members) == len(fake_world.task_ids())
    assert result.frame.task_ids == fake_world.task_ids()
    assert len(result.scores) == len(fake_world.task_ids()) * len(fake_world.arms)
    assert result.stats
    for p in result.exported:
        assert p.exists() and p.stat().st_size > 0


def test_pipeline_deterministic(fake_world, threshold_registry, tmp_path) -> None:
    d1 = tmp_path / "run1"
    d2 = tmp_path / "run2"
    PostEligibilityPipeline(fake_world, threshold_registry).run(d1)
    PostEligibilityPipeline(fake_world, threshold_registry).run(d2)
    for name in ("p2p_artifact.json", "ready_manifest.json", "summary.json", "scores.csv"):
        assert (d1 / name).read_bytes() == (d2 / name).read_bytes()


def test_pipeline_never_uses_real_ids(fake_world, threshold_registry, fake_out_dir) -> None:
    PostEligibilityPipeline(fake_world, threshold_registry).run(fake_out_dir)
    summary = json.loads((fake_out_dir / "summary.json").read_text(encoding="utf-8"))
    blob = json.dumps(summary)
    assert "saleor-rc-" not in blob
    assert "research/wp2/m17_v1" not in blob


def test_pipeline_outputs_parseable(fake_world, threshold_registry, fake_out_dir) -> None:
    PostEligibilityPipeline(fake_world, threshold_registry).run(fake_out_dir)
    manifest = ReadyManifest.from_dict(
        json.loads((fake_out_dir / "ready_manifest.json").read_text(encoding="utf-8"))
    )
    assert manifest.frozen is True
    assert manifest.membership_sha256


def test_assert_no_real_m17_input_rejects_path() -> None:
    with pytest.raises(PostEligibilityStopError) as excinfo:
        assert_no_real_m17_input({}, path="research/wp2/m17_v1/outcome.json")
    assert excinfo.value.token == STOP_REAL_M17_OUTCOME_INPUT


def test_assert_no_real_m17_input_rejects_value() -> None:
    with pytest.raises(PostEligibilityStopError) as excinfo:
        assert_no_real_m17_input({"task_id": "saleor-rc-abc123def456"})
    assert excinfo.value.token == STOP_REAL_M17_OUTCOME_INPUT


def test_assert_no_real_m17_input_accepts_fake() -> None:
    assert_no_real_m17_input({"task_id": "fake-rc-000", "path": "research/fake_world"})


def test_audit_f2p_conditions_present() -> None:
    assert len(F2P_CONDITIONS) == 9
    tokens = {t for (_c, t) in F2P_CONDITIONS}
    assert tokens == {
        "STOP_SELECTOR_LEAKAGE_BEFORE_READY",
        "STOP_MEMBERSHIP_MUTATION",
        "STOP_MISSING_ARM",
        "STOP_DUPLICATE_TASK",
        "STOP_MISMATCHED_TASK_IDS",
        "STOP_MISSING_RAW_EVIDENCE",
        "STOP_HASH_DRIFT",
        "STOP_UNREGISTERED_THRESHOLD",
        "STOP_REAL_M17_OUTCOME_INPUT",
    }


def test_audit_passes_on_clean_pipeline(fake_world, threshold_registry, fake_out_dir) -> None:
    result = PostEligibilityPipeline(fake_world, threshold_registry).run(fake_out_dir)
    report = run_audit(result)
    assert report.all_pass is True
    assert all(c.passed for c in report.checks)
