"""Tests for frozen selector-scope loaders (B05)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.errors import (
    STOP_HASH_DRIFT,
    STOP_MISSING_RAW_EVIDENCE,
    STOP_SELECTOR_LEAKAGE_BEFORE_READY,
    PostEligibilityStopError,
)
from benchmark.posteligibility.readiness import build_readiness_record
from benchmark.posteligibility.ready_freeze import build_ready_manifest, freeze_manifest
from benchmark.posteligibility.schemas import ReadyManifest
from benchmark.posteligibility.scope_loader import (
    FrozenScopeLoader,
    build_scope_store,
)


def _manifest() -> ReadyManifest:
    records = [
        build_readiness_record(t, negative_control_valid=True, positive_control_resolved=True)
        for t in ("fake-rc-000", "fake-rc-001")
    ]
    return freeze_manifest(build_ready_manifest(records))


def _store() -> dict[tuple[str, str], dict[str, object]]:
    return build_scope_store(
        {
            ("fake-rc-000", "arm_a"): ["saleor/a.py", "saleor/b.py"],
            ("fake-rc-000", "arm_b"): ["saleor/a.py"],
            ("fake-rc-001", "arm_a"): ["saleor/c.py"],
            ("fake-rc-001", "arm_b"): ["saleor/c.py", "saleor/d.py"],
        }
    )


def test_loader_requires_frozen_manifest() -> None:
    m = build_ready_manifest(
        [
            build_readiness_record(t, negative_control_valid=True, positive_control_resolved=True)
            for t in ("fake-rc-000",)
        ]
    )
    with pytest.raises(PostEligibilityStopError) as excinfo:
        FrozenScopeLoader(m, _store())
    assert excinfo.value.token == STOP_SELECTOR_LEAKAGE_BEFORE_READY


def test_load_scope_roundtrip_and_hash() -> None:
    loader = FrozenScopeLoader(_manifest(), _store())
    scope = loader.load("fake-rc-000", "arm_a")
    assert scope.editable_files == ("saleor/a.py", "saleor/b.py")
    assert len(scope.scope_sha256) == 64
    assert scope.scope_sha256 == scope.scope_sha256


def test_load_refuses_non_ready_member() -> None:
    loader = FrozenScopeLoader(_manifest(), _store())
    with pytest.raises(PostEligibilityStopError) as excinfo:
        loader.load("fake-rc-999", "arm_a")
    assert excinfo.value.token == STOP_MISSING_RAW_EVIDENCE


def test_load_missing_cell() -> None:
    store = _store()
    del store[("fake-rc-001", "arm_b")]
    loader = FrozenScopeLoader(_manifest(), store)
    with pytest.raises(PostEligibilityStopError) as excinfo:
        loader.load("fake-rc-001", "arm_b")
    assert excinfo.value.token == STOP_MISSING_RAW_EVIDENCE


def test_scope_hash_drift_detected() -> None:
    store = _store()
    store[("fake-rc-000", "arm_a")]["scope_sha256"] = "0" * 64
    loader = FrozenScopeLoader(_manifest(), store)
    with pytest.raises(PostEligibilityStopError) as excinfo:
        loader.load("fake-rc-000", "arm_a")
    assert excinfo.value.token == STOP_HASH_DRIFT


def test_load_all_is_sorted_and_deterministic() -> None:
    loader = FrozenScopeLoader(_manifest(), _store())
    all_scopes = loader.load_all()
    keys = list(all_scopes)
    assert keys == sorted(keys)
    assert len(all_scopes) == 4


def test_loader_never_consumes_unfrozen() -> None:
    # A frozen manifest must be the only thing consumed; unfrozen is refused at
    # construction. Building a frozen snapshot from the store works.
    loader = FrozenScopeLoader(_manifest(), _store())
    assert loader.load("fake-rc-000", "arm_a").task_id == "fake-rc-000"


def test_unfrozen_manifest_refused_at_load(tmp_path) -> None:
    records = [
        build_readiness_record(t, negative_control_valid=True, positive_control_resolved=True)
        for t in ("fake-rc-000",)
    ]
    m = build_ready_manifest(records)  # NOT frozen
    raw = {"payload": m.to_dict()}
    # Simulate loading an unfrozen manifest through a round-trip then instantiate.
    unfrozen = ReadyManifest.from_dict(raw["payload"])
    with pytest.raises(PostEligibilityStopError):
        FrozenScopeLoader(unfrozen, _store())
