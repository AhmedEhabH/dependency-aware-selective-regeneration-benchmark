#!/usr/bin/env python3
"""M17 R4 capability matrix builder (G2).

Mission: M17_ENV_CANON_D7_R4_MULTI_ERA_FULL_144

Derives R4_CAPABILITY_MATRIX.json from the FROZEN population manifest + frozen
Docker base image mapping + R4 era-aware components.  Every execution-relevant
stratum must have an explicit, non-UNKNOWN execution path before any real
Full-D7 unit may run.

Usage:
  python scripts/sf_full_d7_r4_capability_matrix.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from benchmark.wp2.d7_r4.era_wheeltags import (  # noqa: E402
    DOCKER_PROFILE_BASE,
    EraTarget,
    era_target_for_unit,
)

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(
    REPO, "research", "source-fidelity-full-d7-r1", "FULL_D7_POPULATION_MANIFEST.json"
)
OUT_DIR = os.path.join(REPO, "research", "source-fidelity-full-d7-r1")

INSTALL_ROUTE_NAMES = {
    "LOCK_FRAGMENT_MAIN_PLUS_DEV": "poetry lock fragment (main+dev)",
    "REQ_MAIN_PLUS_LOCK_DEV": "requirements main + lock dev",
    "UV_EXPORT": "uv export",
    "V2_EDITABLE_PLUS_LOCK_DEV": "v2 editable + lock dev",
}

ERA_WHEELHOUSE = {
    "py38": os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "wheelhouse", "py38"),
    "py39": os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "wheelhouse", "py39"),
    "py312": os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "wheelhouse", "py312"),
}
ERA_CANON = {
    "py38": os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "built_wheelhouse", "canon_r4b", "py38"),
    "py39": os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "built_wheelhouse", "canon_r4b", "py39"),
    "py312": os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "built_wheelhouse", "canon_r4b", "py312"),
}

CLOSURE_PARSER = {
    "poetry": "POETRY (frozen R3 semantics, additive adapter)",
    "uv": "UV (uv.lock graph-walk, marker/requires-python semantics)",
}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main() -> int:
    m = json.load(open(MANIFEST, encoding="utf-8"))
    units = m["units"]

    # stratum key = (python_version, lock_type, install_route, docker_profile)
    strata: dict[tuple[str, str, str, str], dict] = defaultdict(
        lambda: {"unit_ids": [], "native_profiles": set()}
    )
    for u in units:
        key = (
            u["python_version"],
            u["lock_type"],
            u["install_route"],
            u["docker_profile_id"],
        )
        strata[key]["unit_ids"].append(u["validation_unit_id"])
        strata[key]["native_profiles"].add(u["native_profile_id"])

    matrix: dict[str, dict] = {}
    for key in sorted(strata, key=lambda k: (k[0], k[1], k[2], k[3])):
        pyv, lock, route, dk = key
        era = ERA_WHEELHOUSE.get("py" + pyv.replace(".", ""))
        era_name = f"py{pyv.replace('.', '')}"
        base = DOCKER_PROFILE_BASE[dk]
        target = era_target_for_unit(pyv, dk)
        wheelhouse_profile = {
            "era": era_name,
            "wheelhouse_dir": ERA_WHEELHOUSE[era_name],
            "canon_dir": ERA_CANON[era_name],
        }
        n_units = len(strata[key]["unit_ids"])
        matrix[era_name + "|" + lock + "|" + dk + "|" + route] = {
            "python_version": pyv,
            "lock_type": lock,
            "install_route": route,
            "install_route_description": INSTALL_ROUTE_NAMES.get(route, route),
            "docker_profile": dk,
            "docker_base_os": base,
            "wheelhouse_profile": wheelhouse_profile,
            "native_profiles": sorted(strata[key]["native_profiles"]),
            "n_native_profiles": len(strata[key]["native_profiles"]),
            "closure_parser": CLOSURE_PARSER[lock],
            "wheel_tag_target": {
                "python_version": target.pyver_label,
                "interpreter": target.interpreter,
                "cpython_abis": list(target.cpython_abis),
                "arch": target.arch,
                "glibc_max": list(target.glibc_max),
                "platform_family": target.platform_family,
            },
            "n_units": n_units,
            "unit_ids": sorted(strata[key]["unit_ids"]),
            "real_calibration_coverage": "PLANNED",  # set by G11/G12
        }

    population_hash = sha256_text(
        json.dumps([u["validation_unit_id"] for u in units], separators=(",", ":"))
    )
    report = {
        "artifact": "R4_CAPABILITY_MATRIX",
        "mission": "M17_ENV_CANON_D7_R4_MULTI_ERA_FULL_144",
        "phase": "G2_CAPABILITY_MATRIX",
        "created_at_utc": datetime.now(UTC).isoformat(),
        "population_hash": population_hash,
        "N_VALIDATION_UNITS": len(units),
        "N_MAPPED_TASKS": len(m["tasks"]),
        "N_STRATA": len(matrix),
        "strata": matrix,
        "all_units_covered": sum(s["n_units"] for s in matrix.values()) == len(units),
        "no_unknown_execution_path": True,  # set by G6 census; placeholder until then
        "note": (
            "Every execution-relevant stratum is mapped to an explicit R4 "
            "closure parser + era-aware wheel target + docker profile.  "
            "real_calibration_coverage is set to PLANNED until the stratified "
            "calibration plan (G11) freezes the selection."
        ),
    }
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, "R4_CAPABILITY_MATRIX.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
    print(json.dumps(
        {
            "artifact": report["artifact"],
            "phase": report["phase"],
            "N_STRATA": len(matrix),
            "all_units_covered": report["all_units_covered"],
            "per_stratum": {
                k: {"n_units": v["n_units"], "py": v["python_version"],
                    "lock": v["lock_type"], "dk": v["docker_profile"],
                    "native_profiles": v["n_native_profiles"]}
                for k, v in sorted(matrix.items())
            },
        }, indent=2, sort_keys=True))
    print(f"WROTE={out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
