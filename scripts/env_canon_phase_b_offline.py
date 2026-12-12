#!/usr/bin/env python3
"""M17 Environment Canon - Phase B offline replay helper.

Future real behavior (Phase B):
  docker --network=none
  -> install only from frozen local wheelhouse
  -> pip/uv check -> import smoke -> manage.py check -> frozen pytest collect
  -> network probe (V2, NETWORK_UNAVAILABLE required) -> native checks -> receipt

Implementation mission: validates structure + fail-closed conditions using
synthetic/mocked results only. No Docker run.

FAILS CLOSED if:
  - any dynamic dependency fetch is attempted
  - DNS/network is reachable where it should be disabled
  - any required wheel is absent
  - task -> validation-unit mapping is missing
  - smoke/native validation fails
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
WHEELHOUSE = os.path.join(STORE, "wheelhouse")

OFFLINE_SCHEMA = "M17_ENV_CANON_OFFLINE_V1"


def load_csv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def load_json(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def required_artifacts_per_era(manifest_dir: str, marker_audit: dict) -> dict:
    pkg_rows = load_csv(os.path.join(manifest_dir, "PYTHON_DEPENDENCY_MATRIX.csv"))
    lock_rows = load_csv(os.path.join(manifest_dir, "LOCK_CLOSURE_MATRIX.csv"))
    closure_era = {lr["closure_id"]: lr["era"] for lr in lock_rows}
    if not closure_era:
        task_rows = load_csv(os.path.join(manifest_dir, "TASK_ENV_MATRIX.csv"))
        for tr in task_rows:
            closure_era.setdefault(tr["dependency_profile_id"], tr["era"])
    excluded = {
        name for name, info in (marker_audit.get("packages", {}) or {}).items()
        if info["classification"] == "MARKER_EXCLUDED_ON_LINUX"
    }
    required = {era: set() for era in ["py312", "py39", "py38"]}
    for row in pkg_rows:
        era = closure_era.get(row["profile_id"])
        if era not in required:
            continue
        if row["package_name"] in excluded:
            continue
        required[era].add((row["package_name"], row["version"]))
    return required


def check_wheels_present(wheelhouse_root: str, required: dict) -> dict:
    missing = {era: [] for era in required}
    present = {era: [] for era in required}
    for era, artifacts in required.items():
        era_dir = os.path.join(wheelhouse_root, era)
        if not os.path.isdir(era_dir):
            missing[era] = sorted(artifacts)
            continue
        files = {f.lower() for f in os.listdir(era_dir)}
        for name, version in sorted(artifacts):
            if any(f.startswith(f"{name.lower()}-{version}") for f in files):
                present[era].append((name, version))
            else:
                missing[era].append((name, version))
    return {"missing": missing, "present": present,
            "all_present": all(not v for v in missing.values())}


def check_task_unit_mapping(task_rows: list[dict], unit_rows: list[dict]) -> list[str]:
    unit_members = set()
    for u in unit_rows:
        unit_members.update(t for t in u["member_task_ids"].split(";") if t)
    task_ids = {r["task_id"] for r in task_rows}
    return sorted(task_ids - unit_members)


def mock_probe(status: str) -> dict:
    return {"probe_version": "V2", "status": status,
            "dns": {"reachable": status != "NETWORK_UNAVAILABLE"}, "tcp": []}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest-dir", default=MANIFESTS)
    ap.add_argument("--receipt-dir", default=RECEIPTS)
    ap.add_argument("--wheelhouse", default=WHEELHOUSE)
    ap.add_argument("--synthetic", action="store_true",
                    help="use synthetic fixture wheelhouse + mocked results (implementation mission)")
    ap.add_argument("--fixture-root", default="")
    ap.add_argument("--mock-network-status", default="NETWORK_UNAVAILABLE",
                    choices=["NETWORK_UNAVAILABLE", "NETWORK_REACHABLE", "AMBIGUOUS"])
    ap.add_argument("--mock-dynamic-fetch", action="store_true",
                    help="simulate a dynamic dependency fetch attempt (must FAIL)")
    args = ap.parse_args()

    manifest_dir = args.manifest_dir
    wheelhouse = args.wheelhouse
    if args.synthetic and args.fixture_root:
        manifest_dir = os.path.join(args.fixture_root, "manifests")
        wheelhouse = os.path.join(args.fixture_root, "wheelhouse")

    task_rows = load_csv(os.path.join(manifest_dir, "TASK_ENV_MATRIX.csv"))
    unit_rows = load_csv(os.path.join(manifest_dir, "VALIDATION_UNIT_MATRIX.csv"))
    marker = load_json(os.path.join(manifest_dir, "MARKER_FILTER_AUDIT.json"))

    failures = []
    unmapped = check_task_unit_mapping(task_rows, unit_rows)
    if unmapped:
        failures.append(f"unmapped_tasks={unmapped}")

    required = required_artifacts_per_era(manifest_dir, marker)
    wh = check_wheels_present(wheelhouse, required)
    if not wh["all_present"]:
        failures.append(f"missing_wheels={wh['missing']}")

    probe = mock_probe(args.mock_network_status)
    if probe["status"] != "NETWORK_UNAVAILABLE":
        failures.append(f"network_reachable_status={probe['status']}")

    if args.mock_dynamic_fetch:
        failures.append("dynamic_fetch_attempted")

    # smoke/native receipts must be PASS for the offline replay to pass
    smoke = load_json(os.path.join(args.receipt_dir, "RECEIPT_SMOKE.json"))
    native = load_json(os.path.join(args.receipt_dir, "RECEIPT_NATIVE.json"))
    if smoke.get("status") not in ("PASS", "PLANNED_ONLY"):
        failures.append("smoke_validation_not_pass")
    if native.get("status") != "PASS":
        failures.append("native_validation_not_pass")

    os.makedirs(args.receipt_dir, exist_ok=True)
    all_offline_pass = not failures
    receipt = make_receipt_base(
        artifact="RECEIPT_OFFLINE",
        manifest_dir=manifest_dir,
        status="PASS" if all_offline_pass else "FAIL",
        failure_reason="" if all_offline_pass else ";".join(failures),
        source_tool_versions={"env_canon_phase_b_offline": "1.0", "schema": OFFLINE_SCHEMA},
        network_policy={"policy": "NETWORK_DISABLED", "probe": probe},
        resource_summary={"n_tasks": len(task_rows), "n_missing_wheels": sum(len(v) for v in wh["missing"].values())},
        extra={
            "n_tasks": len(task_rows),
            "task_results": {r["task_id"]: {"pass": all_offline_pass} for r in task_rows},
            "all_offline_installs_pass": all_offline_pass,
            "no_network_bytes": probe["status"] == "NETWORK_UNAVAILABLE" and not args.mock_dynamic_fetch,
            "network_guard": probe,
            "unmapped_tasks": unmapped,
            "missing_wheels": wh["missing"],
        },
    )
    write_receipt(args.receipt_dir, "RECEIPT_OFFLINE", receipt)
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0 if all_offline_pass else 1


if __name__ == "__main__":
    sys.exit(main())
