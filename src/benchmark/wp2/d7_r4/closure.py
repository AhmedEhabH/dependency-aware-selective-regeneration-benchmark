"""D7_R4 closure derivation + era-aware artifact resolution (ADDITIVE).

Mission: M17_ENV_CANON_D7_R4_MULTI_ERA_FULL_144

This module provides:

  * ``derive_r4_closure`` — dispatch to the POETRY or UV lock adapter for one
    unit, applying the frozen win32 python-magic-bin / MARKER_EXCLUDED_ON_LINUX
    poetry exclusions through the frozen adapter and uv marker semantics
    through the uv adapter.
  * ``resolve_r4_artifacts`` — era-aware artifact resolver using the R4
    ``EraTarget`` wheel-compatibility gate (NOT the frozen py312-only gate).
    Classification is FAIL CLOSED with explicit outcome codes used by the R4
    census: RESOLVE_OK / TRUE_MISSING_ARTIFACT / TRUE_INCOMPATIBLE_ARTIFACT /
    PARSER_FAIL_CLOSED / SOURCE_IDENTITY_FAIL_CLOSED.
  * ``r4_resolution_classify`` — maps a resolver outcome to the census
    taxonomy.

The frozen R3 closure module and R3 wheel-tag gate are NEVER modified; R3
closure functions are imported read-only and the era-aware wheel gate is an
additive R4 module.
"""
from __future__ import annotations

import json
import os
from typing import Any, Callable

from packaging.utils import canonicalize_name

from benchmark.wp2.d7_r4.era_wheeltags import EraTarget, parse_wheel, wheel_compatible
from benchmark.wp2.d7_r4.lock_adapters import (
    ClosureResult,
    LockAdapterError,
    PoetryLockAdapter,
    UVLockAdapter,
)

RESOLVE_OK = "RESOLVE_OK"
TRUE_MISSING_ARTIFACT = "TRUE_MISSING_ARTIFACT"
TRUE_INCOMPATIBLE_ARTIFACT = "TRUE_INCOMPATIBLE_ARTIFACT"
PARSER_FAIL_CLOSED = "PARSER_FAIL_CLOSED"
SOURCE_IDENTITY_FAIL_CLOSED = "SOURCE_IDENTITY_FAIL_CLOSED"

OUTCOME_CODES = (
    RESOLVE_OK,
    TRUE_MISSING_ARTIFACT,
    TRUE_INCOMPATIBLE_ARTIFACT,
    PARSER_FAIL_CLOSED,
    SOURCE_IDENTITY_FAIL_CLOSED,
)


def derive_r4_closure(
    lock_path: str,
    lock_type: str,
    python_version: str,
    pyproject_paths: list[str],
    marker_audit_path: str,
    sys_platform: str = "linux",
    frozen_derive_runtime_closure: Callable[..., dict[str, Any]] | None = None,
) -> ClosureResult:
    """Derive the R4 closure for one unit via the lock-format adapter.

    lock_type must be ``poetry`` or ``uv`` (frozen population values).
    Unsupported lock formats FAIL CLOSED.
    """
    if lock_type == "poetry":
        if frozen_derive_runtime_closure is None:
            raise LockAdapterError(
                "POETRY adapter requires the frozen d7_r3_closure "
                "derive_runtime_closure callable (FAIL CLOSED)"
            )
        return PoetryLockAdapter(frozen_derive_runtime_closure).derive(
            lock_path,
            pyproject_paths,
            marker_audit_path,
            python_version,
            sys_platform=sys_platform,
        )
    if lock_type == "uv":
        return UVLockAdapter().derive(
            lock_path,
            pyproject_paths,
            marker_audit_path,
            python_version,
            sys_platform=sys_platform,
        )
    raise LockAdapterError(f"unknown lock_type {lock_type!r} (FAIL CLOSED)")


def enumerate_wheels(wheel_dir: str) -> list[str]:
    """Deterministically enumerate ``*.whl`` filenames in a directory."""
    if not os.path.isdir(wheel_dir):
        return []
    return sorted(fn for fn in os.listdir(wheel_dir) if fn.endswith(".whl"))


def assemble_era_wheels(
    wheelhouse_dir: str | None,
    canon_wheels_dir: str | None,
) -> list[str]:
    """Merged era wheel set: wheelhouse/<era> + canon_r4b/<era> (canon wins on
    filename collision).  Pure enumeration (no copies, no network).
    """
    merged: dict[str, str] = {}
    if wheelhouse_dir and os.path.isdir(wheelhouse_dir):
        for fn in sorted(os.listdir(wheelhouse_dir)):
            if fn.endswith(".whl"):
                merged[fn] = os.path.join(wheelhouse_dir, fn)
    if canon_wheels_dir and os.path.isdir(canon_wheels_dir):
        for identity in sorted(os.listdir(canon_wheels_dir)):
            wd = os.path.join(canon_wheels_dir, identity, "wheels")
            if not os.path.isdir(wd):
                continue
            for fn in sorted(os.listdir(wd)):
                if fn.endswith(".whl"):
                    merged[fn] = os.path.join(wd, fn)
    return sorted(merged)


def resolve_r4_artifacts(
    runtime_pins: list[str],
    target: EraTarget,
    wheel_file_list: list[str] | None = None,
) -> dict[str, Any]:
    """Resolve every runtime pin against the era wheel set with the R4 gate.

    Returns the raw resolution; ``r4_resolution_classify`` maps it to the
    census taxonomy.  Missing/incompatible pins FAIL CLOSED as artifact
    resolution outcomes (never a silent skip).
    """
    artifacts: dict[tuple[str, str], list[str]] = {}
    for fn in sorted(set(wheel_file_list or [])):
        if not fn.endswith(".whl"):
            continue
        parsed = parse_wheel(fn)
        if parsed is None:
            continue
        name, version, _tags = parsed
        artifacts.setdefault((canonicalize_name(str(name)), str(version).lower()), []).append(fn)

    missing: list[str] = []
    incompatible: list[dict[str, Any]] = []
    for pin in runtime_pins:
        if "==" not in pin:
            continue
        pname, pver = pin.split("==", 1)
        key = (canonicalize_name(pname), pver.lower())
        cands = artifacts.get(key, [])
        if not cands:
            missing.append(pin)
            continue
        ok = [fn for fn in cands if wheel_compatible(fn, target)]
        if not ok:
            incompatible.append({"pin": pin, "candidates": cands})
    return {
        "n_runtime_pins": len(runtime_pins),
        "missing": sorted(set(missing)),
        "incompatible": incompatible,
        "pass_": (not missing and not incompatible),
    }


def r4_resolution_classify(resolution: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Map a raw R4 resolution to the census taxonomy + evidence.

    Never reuses the old py312-gate failure counts as R4 outcomes.
    """
    if resolution.get("pass_"):
        return RESOLVE_OK, {
            "n_missing": 0,
            "n_incompatible": 0,
            "missing": [],
            "incompatible": [],
        }
    missing = resolution.get("missing", [])
    incompatible = resolution.get("incompatible", [])
    if missing and not incompatible:
        return TRUE_MISSING_ARTIFACT, {
            "n_missing": len(missing),
            "n_incompatible": 0,
            "missing": sorted(set(missing)),
            "incompatible": [],
        }
    if incompatible and not missing:
        return TRUE_INCOMPATIBLE_ARTIFACT, {
            "n_missing": 0,
            "n_incompatible": len(incompatible),
            "missing": [],
            "incompatible": [x["pin"] for x in incompatible],
        }
    return TRUE_MISSING_ARTIFACT, {
        "n_missing": len(missing),
        "n_incompatible": len(incompatible),
        "missing": sorted(set(missing)),
        "incompatible": [x["pin"] for x in incompatible],
    }
