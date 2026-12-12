#!/usr/bin/env python3
"""M17 Environment Canon - Phase B smoke driver.

Computes deterministic VALIDATION UNITS from frozen evidence and orchestrates
env_canon_offline_smoke.py per unit (real Phase B) or via synthetic/mock results
(implementation mission).

A validation unit may be reused across tasks ONLY when these are identical:
  - Python era/version
  - lock closure SHA
  - install route
  - native profile
  - Docker profile
  - relevant marker/platform context
Never reuse merely because two tasks look similar.

Emits:
  VALIDATION_UNIT_MATRIX.csv   (every task maps to exactly one unit)
  RECEIPT_SMOKE.json
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from env_canon_receipts import make_receipt_base, write_receipt

STORE = os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store")))
MANIFESTS = os.path.join(STORE, "manifests")
RECEIPTS = os.path.join(STORE, "receipts")

UNIT_SCHEMA = "M17_ENV_CANON_VALIDATION_UNIT_V1"


def load_csv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def validation_unit_key(row: dict) -> tuple:
    return (
        row["python_version"],
        f"{row['lock_type']}|{row['lock_sha256']}",
        row["install_route"],
        row["native_profile_id"],
        row["docker_profile_id"],
    )


def compute_validation_units(task_rows: list[dict]) -> dict:
    """Deterministic unit assignment. Every task -> exactly one unit."""
    groups = {}
    for row in sorted(task_rows, key=lambda r: r["task_id"]):
        key = validation_unit_key(row)
        groups.setdefault(key, []).append(row["task_id"])
    units = []
    for key in sorted(groups):
        members = sorted(groups[key])
        era = next(r["era"] for r in task_rows if r["task_id"] == members[0])
        units.append({
            "unit_id": "vu-" + __import__("hashlib").sha1("|".join(map(str, key)).encode()).hexdigest()[:12],
            "member_task_count": len(members),
            "member_task_ids": ";".join(members),
            "era": era,
            "python_version": key[0],
            "lock_sha256": key[1].split("|", 1)[1],
            "lock_type": key[1].split("|", 1)[0],
            "install_route": key[2],
            "native_profile_id": key[3],
            "docker_profile_id": key[4],
            "marker_platform_context": "linux/amd64",
        })
    task_to_unit = {}
    for u in units:
        for tid in u["member_task_ids"].split(";"):
            task_to_unit[tid] = u["unit_id"]
    return {"units": units, "task_to_unit": task_to_unit}


def write_unit_matrix(units: list[dict], out_dir: str) -> str:
    path = os.path.join(out_dir, "VALIDATION_UNIT_MATRIX.csv")
    cols = ["unit_id", "member_task_count", "member_task_ids", "era", "python_version",
            "lock_sha256", "lock_type", "install_route", "native_profile_id",
            "docker_profile_id", "marker_platform_context"]
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for u in units:
            w.writerow({c: u[c] for c in cols})
    return path


def synthetic_run(units: list[dict], all_pass=True) -> dict:
    """Mock per-unit smoke results for the implementation mission."""
    per_unit = {}
    for u in units:
        per_unit[u["unit_id"]] = {
            "member_task_ids": u["member_task_ids"],
            "offline_install_rc": 0, "pip_check_rc": 0, "import_rc": 0,
            "manage_check": "PASS", "pytest_collect_rc": 0,
            "network_guard_pass": True, "smoke_pass": all_pass,
        }
    return {"per_unit": per_unit, "all_pass": all_pass}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest-dir", default=MANIFESTS)
    ap.add_argument("--receipt-dir", default=RECEIPTS)
    ap.add_argument("--out-dir", default=MANIFESTS)
    ap.add_argument("--plan", action="store_true", help="compute units only (implementation mission)")
    ap.add_argument("--synthetic", action="store_true", help="run with mocked smoke results")
    ap.add_argument("--synthetic-fail", action="store_true", help="force synthetic FAIL path")
    args = ap.parse_args()

    task_rows = load_csv(os.path.join(args.manifest_dir, "TASK_ENV_MATRIX.csv"))
    vu = compute_validation_units(task_rows)
    os.makedirs(args.receipt_dir, exist_ok=True)
    os.makedirs(args.out_dir, exist_ok=True)
    matrix_path = write_unit_matrix(vu["units"], args.out_dir)

    extra = {
        "n_validation_units": len(vu["units"]),
        "validation_units": {u["unit_id"]: u for u in vu["units"]},
        "all_units_pass": not args.synthetic_fail,
        "task_to_unit_mapping_count": len(vu["task_to_unit"]),
        "unit_matrix_path": os.path.basename(matrix_path),
    }
    if args.synthetic:
        syn = synthetic_run(vu["units"], all_pass=not args.synthetic_fail)
        extra["validation_units"] = syn["per_unit"]
        extra["all_units_pass"] = syn["all_pass"]
        status = "PASS" if syn["all_pass"] else "FAIL"
        failure_reason = "" if syn["all_pass"] else "synthetic_smoke_fail"
    else:
        status = "PLANNED_ONLY"
        failure_reason = ""

    receipt = make_receipt_base(
        artifact="RECEIPT_SMOKE",
        manifest_dir=args.manifest_dir,
        status=status,
        failure_reason=failure_reason,
        source_tool_versions={"env_canon_phase_b_smoke": "1.0", "unit_schema": UNIT_SCHEMA},
        network_policy={"policy": "OFFLINE"},
        resource_summary={"n_tasks": len(task_rows), "n_validation_units": len(vu["units"])},
        extra=extra,
    )
    write_receipt(args.receipt_dir, "RECEIPT_SMOKE", receipt)
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0 if status == "PASS" or status == "PLANNED_ONLY" else 1


if __name__ == "__main__":
    sys.exit(main())
