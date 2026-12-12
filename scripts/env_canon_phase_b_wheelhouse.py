#!/usr/bin/env python3
"""M17 Environment Canon - Phase B wheelhouse helper.

Builds the exact offline download/build plan for the 143 frozen closures on
linux/amd64 and (in real Phase B) performs the download under a capped network
budget. In THIS implementation mission only --plan-only / --dry-run execute.

Rules (frozen):
- evaluate Python/platform markers for linux/amd64;
- NEVER request a wheel for MARKER_EXCLUDED_ON_LINUX packages (pywin32);
- AMBIGUOUS packages (cairocffi, regex) are kept and flagged dynamic_verify;
- no version substitution; no lock regeneration; no unpinned relaxation;
- max two serious repair attempts per identical root cause.

Emits:
  WHEELHOUSE_PLAN_DETAIL.json (plan)
  RECEIPT_WHEELHOUSE.json (status PLANNED_ONLY in implementation mission)
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from env_canon_receipts import input_manifest_hashes, make_receipt_base, utc_now, write_receipt

STORE = os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store")))
MANIFESTS = os.path.join(STORE, "manifests")
RECEIPTS = os.path.join(STORE, "receipts")

NETWORK_CAP_BYTES = 3 * 1024 * 1024 * 1024  # planning cap: 3 GiB
MAX_REPAIR_ATTEMPTS_PER_ROOT_CAUSE = 2

PLAN_SCHEMA = "M17_ENV_CANON_WHEELHOUSE_PLAN_V1"


def load_csv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def load_json(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def build_plan(manifest_dir: str, marker_audit: dict) -> dict:
    pkg_rows = load_csv(os.path.join(manifest_dir, "PYTHON_DEPENDENCY_MATRIX.csv"))
    lock_rows = load_csv(os.path.join(manifest_dir, "LOCK_CLOSURE_MATRIX.csv"))
    task_rows = load_csv(os.path.join(manifest_dir, "TASK_ENV_MATRIX.csv"))

    closure_era = {}
    for lr in lock_rows:
        closure_era[lr["closure_id"]] = lr["era"]
    if not closure_era:
        # fallback: derive era from task mapping
        for tr in task_rows:
            closure_era.setdefault(tr["dependency_profile_id"], tr["era"])

    classification = {
        name: info["classification"]
        for name, info in (marker_audit.get("packages", {}) or {}).items()
    }

    era_plans = {}
    for era in ["py312", "py39", "py38"]:
        era_plans[era] = {"packages": {}, "n_closure_ids": 0}

    # deterministic per-(era, name, version) artifact aggregation
    for row in sorted(pkg_rows, key=lambda r: (r["profile_id"], r["package_name"], r["version"])):
        cid = row["profile_id"]
        era = closure_era.get(cid)
        if era not in era_plans:
            continue
        name = row["package_name"]
        version = row["version"]
        marker = row.get("marker", "")
        cls = classification.get(name, "AMBIGUOUS")
        if cls == "MARKER_EXCLUDED_ON_LINUX":
            continue  # never request for linux
        key = (name, version)
        entry = era_plans[era]["packages"].setdefault(key, {
            "package_name": name,
            "version": version,
            "markers": set(),
            "closure_ids": set(),
            "source_types": set(),
            "classification": cls,
            "dynamic_verify": cls == "AMBIGUOUS",
        })
        if marker:
            entry["markers"].add(marker)
        entry["closure_ids"].add(cid)
        entry["source_types"].add(row.get("source_type", ""))

    plan = {
        "artifact": "WHEELHOUSE_PLAN_DETAIL",
        "schema_version": PLAN_SCHEMA,
        "utc": utc_now(),
        "platform": "linux/amd64",
        "input_manifest_hashes": input_manifest_hashes(manifest_dir),
        "marker_excluded_skipped": sorted(
            name for name, info in (marker_audit.get("packages", {}) or {}).items()
            if info["classification"] == "MARKER_EXCLUDED_ON_LINUX"
        ),
        "ambiguous_dynamic_verify": sorted(
            name for name, info in (marker_audit.get("packages", {}) or {}).items()
            if info["classification"] == "AMBIGUOUS"
        ),
        "network_policy": {
            "downloads_allowed": False,  # implementation mission
            "cap_bytes": NETWORK_CAP_BYTES,
            "max_repair_attempts_per_root_cause": MAX_REPAIR_ATTEMPTS_PER_ROOT_CAUSE,
            "no_version_substitution": True,
            "no_lock_regeneration": True,
        },
        "era_plans": {},
    }
    for era in ["py312", "py39", "py38"]:
        ep = era_plans[era]
        entries = []
        for _key, e in sorted(ep["packages"].items()):
            entries.append({
                "package_name": e["package_name"],
                "version": e["version"],
                "markers": sorted(e["markers"]),
                "closure_ids": sorted(e["closure_ids"]),
                "source_types": sorted(x for x in e["source_types"] if x),
                "classification": e["classification"],
                "dynamic_verify": e["dynamic_verify"],
            })
        n_distinct = len(entries)
        n_closure_ids = len({cid for e in entries for cid in e["closure_ids"]})
        plan["era_plans"][era] = {
            "packages": entries,
            "n_distinct_artifacts": n_distinct,
            "n_closure_ids_covered": n_closure_ids,
        }
    return plan


def write_plan(plan: dict, out_dir: str) -> str:
    path = os.path.join(out_dir, "WHEELHOUSE_PLAN_DETAIL.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(plan, fh, indent=2, sort_keys=True)
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest-dir", default=MANIFESTS)
    ap.add_argument("--receipt-dir", default=RECEIPTS)
    ap.add_argument("--out-dir", default=MANIFESTS)
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not (args.plan_only or args.dry_run):
        # This implementation mission must never trigger a real download.
        print("FATAL: real download not permitted in implementation mission; use --plan-only")
        return 1

    os.makedirs(args.receipt_dir, exist_ok=True)
    marker_audit = load_json(os.path.join(args.manifest_dir, "MARKER_FILTER_AUDIT.json"))
    plan = build_plan(args.manifest_dir, marker_audit)
    plan_path = write_plan(plan, args.out_dir)

    n_distinct = {era: ep["n_distinct_artifacts"] for era, ep in plan["era_plans"].items()}
    n_closures = {era: ep["n_closure_ids_covered"] for era, ep in plan["era_plans"].items()}

    receipt = make_receipt_base(
        artifact="RECEIPT_WHEELHOUSE",
        manifest_dir=args.manifest_dir,
        status="PLANNED_ONLY",
        failure_reason="",
        source_tool_versions={"env_canon_phase_b_wheelhouse": "1.0", "plan_schema": PLAN_SCHEMA},
        network_policy=plan["network_policy"],
        resource_summary={"n_distinct_artifacts": n_distinct, "n_closures_covered": n_closures},
        extra={
            "n_closures_planned": sum(n_closures.values()),
            "n_closures_complete": 0,
            "wheelhouse_profile_ids": [f"wh-{e}-linux-amd64" for e in ["py312", "py39", "py38"]],
            "packages_requested": sum(n_distinct.values()),
            "packages_downloaded": 0,
            "marker_excluded_skipped": plan["marker_excluded_skipped"],
            "wheelhouse_dirs": [],
            "hashes_manifest_path": "",
            "plan_path": os.path.basename(plan_path),
        },
    )
    write_receipt(args.receipt_dir, "RECEIPT_WHEELHOUSE", receipt)
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
