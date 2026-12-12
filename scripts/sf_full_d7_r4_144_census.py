#!/usr/bin/env python3
"""M17 R4 corrected zero-container 144 artifact census (G6).

Mission: M17_ENV_CANON_D7_R4_MULTI_ERA_FULL_144

Runs all 144 frozen validation units through:

  * R4 closure derivation (POETRY / UV adapter),
  * R4 era-aware artifact resolver (era wheelhouse + canon_r4b per era),

with NO Docker and NO unit execution.  Classification:

  RESOLVE_OK
  TRUE_MISSING_ARTIFACT
  TRUE_INCOMPATIBLE_ARTIFACT
  PARSER_FAIL_CLOSED
  SOURCE_IDENTITY_FAIL_CLOSED

Reports exact unique missing/incompatible artifact identities with name,
version, target era, expected source, required wheel tag, available evidence,
and affected tasks/units.

Usage:
  python scripts/sf_full_d7_r4_144_census.py
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
sys.path.insert(0, os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "harness", "d7_r3"))

from d7_r3_closure import derive_runtime_closure  # noqa: E402

from benchmark.wp2.d7_r4.closure import (  # noqa: E402
    assemble_era_wheels,
    derive_r4_closure,
    r4_resolution_classify,
    resolve_r4_artifacts,
)
from benchmark.wp2.d7_r4.era_wheeltags import (  # noqa: E402
    era_target_for_unit,
)
from benchmark.wp2.d7_r4.frozen_exclusions import (  # noqa: E402
    frozen_exclusions_for,
    load_codecov_exclusion,
)

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(REPO, "research", "source-fidelity-full-d7-r1")
MANIFEST = os.path.join(RES, "FULL_D7_POPULATION_MANIFEST.json")
MARKER_AUDIT = os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "manifests", "MARKER_FILTER_AUDIT.json")
LOCKS = os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "artifacts", "locks")
WT = os.path.join(os.path.abspath(os.environ.get("WP2_D7_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_sf_full_d7_r1_store"))), "worktrees")
STORE = os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store")))

ERA = {"3.8": "py38", "3.9": "py39", "3.12": "py312"}

ERA_WHEELHOUSE = {
    "py38": os.path.join(STORE, "wheelhouse", "py38"),
    "py39": os.path.join(STORE, "wheelhouse", "py39"),
    "py312": os.path.join(STORE, "wheelhouse", "py312"),
}
ERA_CANON = {
    "py38": os.path.join(STORE, "built_wheelhouse", "canon_r4b", "py38"),
    "py39": os.path.join(STORE, "built_wheelhouse", "canon_r4b", "py39"),
    "py312": os.path.join(STORE, "built_wheelhouse", "canon_r4b", "py312"),
}


def main() -> int:
    m = json.load(open(MANIFEST, encoding="utf-8"))
    units = m["units"]
    tasks = m["tasks"]

    # Frozen owner-authorized non-runtime exclusions (codecov 2.1.x).
    codecov_amendment = os.path.join(
        STORE, "manifests", "D4_CODECOV_NONRUNTIME_EXCLUSION_AMENDMENT_R5.json"
    )
    codecov_exclusions = load_codecov_exclusion(codecov_amendment)

    per_unit: list[dict] = []
    outcome_counter = Counter()
    missing_agg: dict[tuple[str, str, str], dict] = {}
    incompatible_agg: dict[tuple[str, str, str], dict] = {}
    fail_closed: list[dict] = []

    for unit in units:
        uid = unit["validation_unit_id"]
        era = ERA[unit["python_version"]]
        lock = os.path.join(LOCKS, f"{unit['member_task_ids'][0]}_{unit['lock_type']}.toml")
        pps = []
        for tid in unit["member_task_ids"]:
            pp = os.path.join(WT, tid, "pyproject.toml")
            if os.path.isfile(pp):
                pps.append(pp)
        wheels = assemble_era_wheels(ERA_WHEELHOUSE[era], ERA_CANON[era])
        target = era_target_for_unit(unit["python_version"], unit["docker_profile_id"])
        try:
            closure = derive_r4_closure(
                lock,
                unit["lock_type"],
                unit["python_version"],
                pps,
                MARKER_AUDIT,
                sys_platform="linux",
                frozen_derive_runtime_closure=derive_runtime_closure,
            )
        except Exception as exc:
            outcome_counter[PARSER_FAIL_CLOSED] += 1
            per_unit.append({
                "validation_unit_id": uid,
                "python_version": unit["python_version"],
                "lock_type": unit["lock_type"],
                "era": era,
                "outcome": PARSER_FAIL_CLOSED,
                "reason": f"closure derivation failed closed: {exc}",
            })
            fail_closed.append({"unit": uid, "kind": "PARSER", "error": str(exc)})
            continue

        res = resolve_r4_artifacts(closure.runtime_pins, target, wheel_file_list=wheels)
        outcome, evidence = r4_resolution_classify(res)
        frozen_excluded_pins = []
        if unit["lock_type"] == "poetry" and codecov_exclusions:
            frozen_excluded_pins = closure.apply_frozen_exclusions(
                codecov_exclusions,
                "FROZEN_NON_RUNTIME_DEV_CI_TOOL_EXCLUDED",
            )
            if frozen_excluded_pins:
                res = resolve_r4_artifacts(
                    closure.runtime_pins, target, wheel_file_list=wheels
                )
                outcome, evidence = r4_resolution_classify(res)
        outcome_counter[outcome] += 1
        per_unit.append({
            "validation_unit_id": uid,
            "ordered_full_d7_index": unit["ordered_full_d7_index"],
            "python_version": unit["python_version"],
            "lock_type": unit["lock_type"],
            "install_route": unit["install_route"],
            "docker_profile_id": unit["docker_profile_id"],
            "native_profile_id": unit["native_profile_id"],
            "era": era,
            "n_runtime_pins": len(closure.runtime_pins),
            "n_pins": len(closure.runtime_pins) + len(closure.excluded),
            "excluded": closure.excluded,
            "frozen_excluded": frozen_excluded_pins,
            "editable_self": closure.editable_self,
            "outcome": outcome,
            **evidence,
            "closure_identity_hint": (
                "source-aware identity recorded separately (G5) for the 2 "
                "source-fidelity-changed units"
            ),
        })
        # aggregate missing / incompatible by (name, version, era)
        for pin in evidence.get("missing", []):
            key = (pin, "MISSING", era)
            agg = missing_agg.setdefault((pin, "MISSING", era), {
                "name_version": pin, "kind": "MISSING", "era": era,
                "units": [], "tasks": []})
            if uid not in agg["units"]:
                agg["units"].append(uid)
            for tid in unit["member_task_ids"]:
                if tid not in agg["tasks"]:
                    agg["tasks"].append(tid)
        for pin in evidence.get("incompatible", []):
            key = (pin, "INCOMPATIBLE", era)
            agg = incompatible_agg.setdefault((pin, "INCOMPATIBLE", era), {
                "name_version": pin, "kind": "INCOMPATIBLE", "era": era,
                "units": [], "tasks": []})
            if uid not in agg["units"]:
                agg["units"].append(uid)
            for tid in unit["member_task_ids"]:
                if tid not in agg["tasks"]:
                    agg["tasks"].append(tid)

    def agg_rows(d):
        return sorted(
            (
                {
                    "name_version": v["name_version"],
                    "kind": v["kind"],
                    "target_era": v["era"],
                    "expected_source": "REGISTRY (frozen lock)",
                    "n_units_affected": len(v["units"]),
                    "units_affected": v["units"],
                    "tasks_affected": v["tasks"],
                }
                for v in d.values()
            ),
            key=lambda x: (x["name_version"], x["target_era"]),
        )

    missing_rows = agg_rows(missing_agg)
    incompatible_rows = agg_rows(incompatible_agg)

    report = {
        "artifact": "R4_144_RESOLUTION_CENSUS",
        "mission": "M17_ENV_CANON_D7_R4_MULTI_ERA_FULL_144",
        "phase": "G6_CORRECTED_ZERO_CONTAINER_144_CENSUS",
        "created_at_utc": datetime.now(UTC).isoformat(),
        "scope_banner": (
            "ZERO-CONTAINER corrected census using the R4 era-aware harness.  "
            "NO Docker, NO Full-D7 unit execution, NO git freeze.  R4 outcomes "
            "REPLACE the predecessor py312-gate failure counts as R4 outcomes."
        ),
        "population": {
            "N_VALIDATION_UNITS": len(units),
            "N_MAPPED_TASKS": len(tasks),
            "era_x_lock_counts": {
                f"{py}|{lk}": n
                for (py, lk), n in Counter(
                    (u["python_version"], u["lock_type"]) for u in units
                ).items()
            },
        },
        "outcomes": dict(outcome_counter),
        "per_unit": per_unit,
        "artifact_gaps": {
            "n_unique_missing_artifacts": len(missing_rows),
            "n_unique_incompatible_artifacts": len(incompatible_rows),
            "missing": missing_rows,
            "incompatible": incompatible_rows,
        },
        "fail_closed": fail_closed,
        "note": (
            "RESOLVE_OK = all runtime pins have a compatible era wheel under "
            "the R4 era-aware gate.  TRUE_MISSING = no wheel with matching "
            "name/version in the frozen era wheelhouse+canon.  "
            "TRUE_INCOMPATIBLE = wheels exist but are incompatible with the "
            "unit's era target (python/ABI/platform/glibc).  "
            "PARSER_FAIL_CLOSED / SOURCE_IDENTITY_FAIL_CLOSED = R4 harness "
            "could not derive or identify the closure (fail closed)."
        ),
        "next": "G7 TRUE missing-artifact decision gate",
    }
    out = os.path.join(RES, "R4_144_RESOLUTION_CENSUS.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
    print(json.dumps({
        "artifact": report["artifact"],
        "phase": report["phase"],
        "outcomes": report["outcomes"],
        "n_unique_missing": len(missing_rows),
        "n_unique_incompatible": len(incompatible_rows),
        "missing_first": missing_rows[:10],
        "incompatible_first": incompatible_rows[:10],
        "fail_closed_count": len(fail_closed),
    }, indent=2, sort_keys=True))
    print(f"WROTE={out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
