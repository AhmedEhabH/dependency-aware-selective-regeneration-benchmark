from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent.parent.parent / "scripts"
_SPEC = importlib.util.spec_from_file_location(
    "env_canon_receipts", SCRIPTS_DIR / "env_canon_receipts.py"
)
_MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["env_canon_receipts"] = _MOD
assert _SPEC.loader is not None
_spec = _SPEC
_spec.loader.exec_module(_MOD)

RECEIPT_NAMES = [
    "RECEIPT_WHEELHOUSE", "RECEIPT_DIGESTS", "RECEIPT_NATIVE",
    "RECEIPT_SMOKE", "RECEIPT_OFFLINE", "RECEIPT_STORAGE_MIGRATION",
]


def _valid_payload(name: str) -> dict:
    extras = {
        "RECEIPT_WHEELHOUSE": {
            "n_closures_planned": 1, "n_closures_complete": 1,
            "wheelhouse_profile_ids": ["wh-py312-linux-amd64"],
            "packages_requested": 2, "packages_downloaded": 2,
            "marker_excluded_skipped": ["pywin32"],
            "wheelhouse_dirs": [], "hashes_manifest_path": "",
        },
        "RECEIPT_DIGESTS": {"images": {}, "all_digests_frozen": True},
        "RECEIPT_NATIVE": {
            "native_profiles": {}, "all_native_profiles_validated": True,
            "checked_executables": [], "checked_shared_libraries": [],
        },
        "RECEIPT_SMOKE": {
            "n_validation_units": 1, "validation_units": {},
            "all_units_pass": True, "task_to_unit_mapping_count": 1,
            "unit_matrix_path": "",
        },
        "RECEIPT_OFFLINE": {
            "n_tasks": 1, "task_results": {}, "all_offline_installs_pass": True,
            "no_network_bytes": True, "network_guard": {},
        },
        "RECEIPT_STORAGE_MIGRATION": {
            "old_docker_root": "", "new_docker_root": "",
            "pre_migration_images": {}, "post_migration_images": {},
            "verification": {}, "rollback_status": "",
        },
    }
    return _MOD.make_receipt_base(
        artifact=name, manifest_dir=str(SCRIPTS_DIR.parent / "nonexistent"),
        status="PASS", source_tool_versions={"python": "3.11", "tool": "env_canon"},
        network_policy={"policy": "OFFLINE_OR_CAPPED"},
        resource_summary={"disk_gib": 1.0},
        extra=extras[name],
    )


@pytest.mark.parametrize("name", RECEIPT_NAMES)
def test_receipt_valid_payload_passes(name):
    _MOD.validate_receipt(name, _valid_payload(name))


@pytest.mark.parametrize("name", RECEIPT_NAMES)
def test_receipt_missing_required_field_fails(name):
    payload = _valid_payload(name)
    payload.pop("population_reference")
    with pytest.raises(ValueError, match="population_reference"):
        _MOD.validate_receipt(name, payload)


@pytest.mark.parametrize("name", RECEIPT_NAMES)
def test_receipt_missing_specific_field_fails(name):
    payload = _valid_payload(name)
    specific = _MOD.RECEIPT_REQUIRED[name][0]
    payload.pop(specific)
    with pytest.raises(ValueError, match=specific):
        _MOD.validate_receipt(name, payload)


@pytest.mark.parametrize("name", RECEIPT_NAMES)
def test_receipt_illegal_status_fails(name):
    payload = _valid_payload(name)
    payload["status"] = "WARNING"
    with pytest.raises(ValueError, match="illegal status"):
        _MOD.validate_receipt(name, payload)


@pytest.mark.parametrize("name", RECEIPT_NAMES)
def test_receipt_fail_requires_reason(name):
    payload = _valid_payload(name)
    payload["status"] = "FAIL"
    with pytest.raises(ValueError, match="failure_reason"):
        _MOD.validate_receipt(name, payload)


@pytest.mark.parametrize("name", RECEIPT_NAMES)
def test_receipt_non_fail_forbids_reason(name):
    payload = _valid_payload(name)
    payload["failure_reason"] = "unexpected"
    with pytest.raises(ValueError, match="must not carry"):
        _MOD.validate_receipt(name, payload)


def test_unknown_receipt_contract_rejected():
    with pytest.raises(ValueError, match="unknown receipt contract"):
        _MOD.validate_receipt("RECEIPT_UNKNOWN", {})


def test_deterministic_serialization():
    p1 = _valid_payload("RECEIPT_SMOKE")
    import json
    a = json.dumps(p1, indent=2, sort_keys=True)
    b = json.dumps(p1, indent=2, sort_keys=True)
    assert a == b
