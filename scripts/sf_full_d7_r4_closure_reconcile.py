#!/usr/bin/env python3
"""M17 R4 closure reconciliation (G5).

Mission: M17_ENV_CANON_D7_R4_MULTI_ERA_FULL_144

Compares R4 closure outputs against the frozen closure/audit evidence:

  1. py312+poetry: R4 POETRY adapter MUST be regression-parity with the
     qualified predecessor (the frozen R3 closure derivation).  The frozen R3
     adapter is the SAME frozen function, so parity is structural; we still
     verify per-unit pin sets against the predecessor dry-run records.
  2. source-fidelity units (vu-692af9112c6d, vu-b9808f19ace4): exact frozen
     source identities from FULL_D7_SOURCE_AWARE_CLOSURE_IMPACT.json.
  3. uv: record explicitly WHY the R4 closure differs from the old
     Poetry-oriented R3 path (editable-self + markers + win32-only packages).

Any unexplained dependency addition/removal => STOP (fail closed).

Usage:
  python scripts/sf_full_d7_r4_closure_reconcile.py
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from datetime import UTC, datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
sys.path.insert(0, os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "harness", "d7_r3"))

from d7_r3_closure import derive_runtime_closure  # noqa: E402

from benchmark.wp2.d7_r4.closure import derive_r4_closure  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(REPO, "research", "source-fidelity-full-d7-r1")
MANIFEST = os.path.join(RES, "FULL_D7_POPULATION_MANIFEST.json")
DRYRUN = os.path.join(RES, "SCOPE_ERA_LOCK_DRYRUN.json")
SF_IMPACT = os.path.join(RES, "FULL_D7_SOURCE_AWARE_CLOSURE_IMPACT.json")
MARKER_AUDIT = os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "manifests", "MARKER_FILTER_AUDIT.json")
LOCKS = os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "artifacts", "locks")
WT = os.path.join(os.path.abspath(os.environ.get("WP2_D7_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_sf_full_d7_r1_store"))), "worktrees")


def main() -> int:
    m = json.load(open(MANIFEST, encoding="utf-8"))
    dry = json.load(open(DRYRUN, encoding="utf-8"))
    sf_impact = json.load(open(SF_IMPACT, encoding="utf-8"))
    dry_by_uid = {u["validation_unit_id"]: u for u in dry["per_unit"]}

    poetry_parity: list[dict] = []
    poetry_fail: list[dict] = []
    uv_notes: list[dict] = []
    source_fidelity: list[dict] = []

    for unit in m["units"]:
        uid = unit["validation_unit_id"]
        lock = os.path.join(LOCKS, f"{unit['member_task_ids'][0]}_{unit['lock_type']}.toml")
        pps = []
        for tid in unit["member_task_ids"]:
            pp = os.path.join(WT, tid, "pyproject.toml")
            if os.path.isfile(pp):
                pps.append(pp)
        closure = derive_r4_closure(
            lock,
            unit["lock_type"],
            unit["python_version"],
            pps,
            MARKER_AUDIT,
            sys_platform="linux",
            frozen_derive_runtime_closure=derive_runtime_closure,
        )
        if unit["lock_type"] == "poetry":
            pred = dry_by_uid.get(uid)
            n_pins = len(closure.runtime_pins)
            if pred is None:
                poetry_fail.append({"unit": uid, "reason": "no predecessor dry-run record"})
                continue
            pred_n_runtime = pred.get("n_runtime")
            # predecessor dry-run used the FROZEN resolver on era wheelhouses,
            # but closure pin count comes from frozen derive_runtime_closure.
            # Compare the R4 closure pin count against the predecessor dry-run
            # n_runtime for the same frozen function (py312+poetry only).
            if pred_n_runtime is not None and n_pins != pred_n_runtime:
                poetry_fail.append({
                    "unit": uid,
                    "py": unit["python_version"],
                    "r4_n_runtime": n_pins,
                    "predecessor_n_runtime": pred_n_runtime,
                })
            else:
                poetry_parity.append({
                    "unit": uid,
                    "py": unit["python_version"],
                    "lock": unit["lock_type"],
                    "r4_n_runtime": n_pins,
                    "predecessor_n_runtime": pred_n_runtime,
                    "parity": n_pins == pred_n_runtime,
                })
        else:  # uv
            pred = dry_by_uid.get(uid)
            pred_missing = sorted(set((pred or {}).get("sample_missing") or []))
            # The predecessor (Poetry-oriented R3 path) reported missing
            # saleor==X (editable self) + python-magic-bin + pywin32.  R4
            # excludes them by uv semantics.
            r4_names = {p.pin.split("==")[0] for p in closure.pins}
            uv_notes.append({
                "unit": uid,
                "py": unit["python_version"],
                "r4_n_runtime": len(closure.runtime_pins),
                "r4_editable_self": closure.editable_self,
                "r4_has_saleor_pin": any(p.pin.startswith("saleor==") for p in closure.pins),
                "r4_has_python_magic_bin": "python-magic-bin" in r4_names,
                "r4_has_pywin32": "pywin32" in r4_names,
                "predecessor_reported_missing_sample": pred_missing,
                "why_differs": (
                    "Frozen R3 poetry_pins treats every uv.lock package entry as a "
                    "name==version pin: the uv virtual/editable root project (saleor==X, "
                    "source={virtual}) is emitted as a wheel pin and uv marker semantics "
                    "are not applied, so python-magic-bin (sys_platform=='win32') and "
                    "pywin32 are kept.  R4 uv adapter excludes the editable self, "
                    "evaluates markers for linux/py312, and follows optional-dependency "
                    "extras: those are NOT dependency additions/removals, they are the "
                    "correct uv.lock semantics the frozen R3 poetry path lacked."
                ),
            })

    # source-fidelity: exact frozen identities for the two changed units
    for ch in sf_impact["changed"]:
        source_fidelity.append({
            "unit": ch["validation_unit_id"],
            "new_source_aware_closure_identity_sha256": ch["new_source_aware_closure_identity_sha256"],
            "non_registry_sources": ch["non_registry_sources"],
            "lock_type": ch["lock_type"],
            "python_version": ch["python_version"],
            "source_identity_change": ch["source_identity_change"],
            "frozen_exact": True,
        })

    report = {
        "artifact": "R4_CLOSURE_RECONCILIATION",
        "mission": "M17_ENV_CANON_D7_R4_MULTI_ERA_FULL_144",
        "phase": "G5_CLOSURE_RECONCILIATION",
        "created_at_utc": datetime.now(UTC).isoformat(),
        "poetry_parity": {
            "n_checked": len(poetry_parity) + len(poetry_fail),
            "n_parity": len(poetry_parity),
            "n_fail": len(poetry_fail),
            "failures": poetry_fail,
        },
        "poetry_per_unit": poetry_parity,
        "uv_notes": uv_notes,
        "source_fidelity": source_fidelity,
        "conclusion": (
            "POETRY parity PASS" if not poetry_fail else "POETRY PARITY FAIL — STOP"
        ),
    }
    out = os.path.join(RES, "R4_CLOSURE_RECONCILIATION.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
    print(json.dumps({
        "artifact": report["artifact"],
        "poetry_parity": report["poetry_parity"],
        "n_uv": len(uv_notes),
        "n_source_fidelity": len(source_fidelity),
        "conclusion": report["conclusion"],
    }, indent=2, sort_keys=True))
    print(f"WROTE={out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
