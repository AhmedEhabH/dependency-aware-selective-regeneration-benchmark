"""Shared fixtures for the post-eligibility engine test suite.

All fixtures are synthetic/fake-world only: fake task ids under ``fake-rc-``,
deterministic evidence, and no real M17 input anywhere.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from benchmark.posteligibility.fake_world import FakeWorld
from benchmark.posteligibility.statistics import ThresholdRegistry


@pytest.fixture
def fake_world() -> FakeWorld:
    return FakeWorld(seed=7)


@pytest.fixture
def threshold_registry() -> ThresholdRegistry:
    reg = ThresholdRegistry()
    reg.register("alpha", 0.05)
    return reg


@pytest.fixture
def fake_out_dir(tmp_path: Path) -> Path:
    return tmp_path / "fake_run"
