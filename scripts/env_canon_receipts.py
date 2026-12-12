#!/usr/bin/env python3
"""M17 Environment Canon - shared receipt contract module (Phase B).

Frozen receipt schemas for RECEIPT_WHEELHOUSE / RECEIPT_DIGESTS /
RECEIPT_NATIVE / RECEIPT_SMOKE / RECEIPT_OFFLINE / RECEIPT_STORAGE_MIGRATION.

Every receipt must carry the base field set defined in BASE_REQUIRED plus the
per-receipt required fields. `validate_receipt` FAILS CLOSED (raises) when a
required field is absent or an invariant is violated. Serialization is
deterministic (sort_keys, indent=2, utf-8).
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime

RECEIPT_SCHEMA_VERSION = "M17_ENV_CANON_RECEIPT_V1"

BASE_REQUIRED = [
    "artifact",
    "schema_version",
    "utc",
    "population_reference",
    "input_manifest_hashes",
    "status",
    "failure_reason",
    "attempt",
    "source_tool_versions",
    "output_hashes",
    "network_policy",
    "resource_summary",
]

RECEIPT_REQUIRED = {
    "RECEIPT_WHEELHOUSE": [
        "n_closures_planned", "n_closures_complete", "wheelhouse_profile_ids",
        "packages_requested", "packages_downloaded", "marker_excluded_skipped",
        "wheelhouse_dirs", "hashes_manifest_path",
    ],
    "RECEIPT_DIGESTS": [
        "images", "all_digests_frozen",
    ],
    "RECEIPT_NATIVE": [
        "native_profiles", "all_native_profiles_validated", "checked_executables",
        "checked_shared_libraries",
    ],
    "RECEIPT_SMOKE": [
        "n_validation_units", "validation_units", "all_units_pass",
        "task_to_unit_mapping_count", "unit_matrix_path",
    ],
    "RECEIPT_OFFLINE": [
        "n_tasks", "task_results", "all_offline_installs_pass",
        "no_network_bytes", "network_guard",
    ],
    "RECEIPT_STORAGE_MIGRATION": [
        "old_docker_root", "new_docker_root", "pre_migration_images",
        "post_migration_images", "verification", "rollback_status",
    ],
    "RECEIPT_HASH": [
        "era", "n_duplicate_content_groups",
    ],
}

STATUS_VOCAB = {"PASS", "FAIL", "PARTIAL", "NOT_EXECUTED", "PLANNED_ONLY"}


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def input_manifest_hashes(manifest_dir: str) -> dict:
    """Deterministic hashes of the Phase-A input manifests consumed by helpers."""
    names = [
        "TASK_ENV_MATRIX.csv", "LOCK_CLOSURE_MATRIX.csv", "ENV_PROFILE_MATRIX.csv",
        "PYTHON_DEPENDENCY_MATRIX.csv", "NATIVE_DEPENDENCY_MATRIX.csv",
        "WHEELHOUSE_PLAN.csv", "DOCKER_IMAGE_PLAN.csv", "MARKER_FILTER_AUDIT.json",
    ]
    out = {}
    import os
    for n in names:
        p = os.path.join(manifest_dir, n)
        out[n] = sha256_file(p) if os.path.exists(p) else "MISSING"
    return out


def make_receipt_base(artifact: str, manifest_dir: str, status: str,
                      failure_reason: str = "",
                      attempt: int = 1,
                      source_tool_versions: dict | None = None,
                      network_policy: dict | None = None,
                      resource_summary: dict | None = None,
                      extra: dict | None = None,
                      population_reference: dict | None = None) -> dict:
    base = {
        "artifact": artifact,
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "utc": utc_now(),
        "population_reference": population_reference or {
            "population_id": "ADAPTER_RESOLVED_219", "n": 219,
        },
        "input_manifest_hashes": input_manifest_hashes(manifest_dir),
        "status": status,
        "failure_reason": failure_reason,
        "attempt": attempt,
        "source_tool_versions": source_tool_versions or {},
        "output_hashes": {},
        "network_policy": network_policy or {},
        "resource_summary": resource_summary or {},
    }
    if extra:
        base.update(extra)
    return base


def validate_receipt(name: str, obj: dict) -> None:
    """Fail closed if any required field is missing or an invariant is violated."""
    if name not in RECEIPT_REQUIRED:
        raise ValueError(f"unknown receipt contract: {name}")
    missing = [f for f in BASE_REQUIRED if f not in obj]
    missing += [f for f in RECEIPT_REQUIRED[name] if f not in obj]
    if missing:
        raise ValueError(f"{name}: missing required field(s) {missing}")
    if obj.get("status", "") not in STATUS_VOCAB:
        raise ValueError(f"{name}: illegal status {obj.get('status')}")
    if obj["status"] == "FAIL" and not obj.get("failure_reason"):
        raise ValueError(f"{name}: FAIL requires failure_reason")
    if obj["status"] != "FAIL" and obj.get("failure_reason"):
        raise ValueError(f"{name}: non-FAIL must not carry failure_reason")
    return None


def write_receipt(receipt_dir: str, name: str, obj: dict) -> str:
    validate_receipt(name, obj)
    payload_bytes = json.dumps(obj, indent=2, sort_keys=True).encode("utf-8")
    obj["output_hashes"]["receipt_payload_sha256"] = hashlib.sha256(payload_bytes).hexdigest()
    path = f"{receipt_dir}/{name}.json" if "/" in receipt_dir else f"{receipt_dir}\\{name}.json"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, indent=2, sort_keys=True))
    return path
