#!/usr/bin/env python3
"""M17 Environment Canon - Phase B final gate (fails closed).

Reads the Phase-A manifests (WP2_ENV_STORE/manifests) plus Phase-B receipts
under WP2_ENV_STORE/receipts and emits ENV_CANON_READY = TRUE only if EVERY
check passes for EVERY task in the authoritative 219 population.

218/219 is FAIL, never "almost ready".
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys

STORE = os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store")))
MANIFESTS = os.path.join(STORE, "manifests")
RECEIPTS = os.path.join(STORE, "receipts")
GATE_OUT = os.path.join(MANIFESTS, "ENV_CANON_GATE.json")

POPULATION_COUNT = 219


def load_json(path, default=None):
    if not os.path.exists(path):
        return default
    return json.load(open(path, encoding="utf-8"))


def load_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def main() -> int:
    ap = argparse.ArgumentParser(description="M17 Environment Canon final gate")
    ap.add_argument("--population-count", type=int, default=POPULATION_COUNT)
    ap.add_argument("--manifest-dir", default=MANIFESTS)
    ap.add_argument("--receipt-dir", default=RECEIPTS)
    args = ap.parse_args()

    task = load_csv(os.path.join(args.manifest_dir, "TASK_ENV_MATRIX.csv"))
    profiles = load_csv(os.path.join(args.manifest_dir, "ENV_PROFILE_MATRIX.csv"))
    images = load_csv(os.path.join(args.manifest_dir, "DOCKER_IMAGE_PLAN.csv"))

    receipts = {}
    for name in ["RECEIPT_BUILD", "RECEIPT_WHEELHOUSE", "RECEIPT_DIGESTS",
                 "RECEIPT_SMOKE", "RECEIPT_OFFLINE", "RECEIPT_NATIVE"]:
        receipts[name] = load_json(os.path.join(args.receipt_dir, f"{name}.json"), None)

    checks = {}
    n_tasks = len(task)

    # 1. complete population mapping / no unknown profile
    unknown_prof = [r["task_id"] for r in task
                    if not r.get("env_profile_id") or r["env_profile_id"] in ("", "UNKNOWN")]
    checks["complete_population_mapping"] = {
        "pass": n_tasks == args.population_count and len(unknown_prof) == 0,
        "n_mapped": n_tasks,
        "expected": args.population_count,
        "unknown_profile_tasks": unknown_prof,
        "rule": f"{n_tasks}/{args.population_count} mapped; FAIL if any UNKNOWN",
    }

    # 2. no unknown profile ids on any task
    prof_ids = {p["profile_id"] for p in profiles}
    bad_prof = [r["task_id"] for r in task if r["env_profile_id"] not in prof_ids]
    checks["no_unknown_profile"] = {
        "pass": len(bad_prof) == 0, "bad": bad_prof,
    }

    # 3. all required python versions pinned (base image pins)
    base_pinned = all(
        ("@" in img["parent_image"] or "PHASE_B" not in img["status"])
        for img in images if img["layer_role"] == "base"
    )
    build_receipt = receipts["RECEIPT_BUILD"] or {}
    checks["all_python_versions_pinned"] = {
        "pass": base_pinned and build_receipt.get("all_base_images_built") is True,
        "built_bases": (build_receipt.get("built") or []),
    }

    # 4. python closure artifacts available (wheelhouse receipt)
    wh = receipts["RECEIPT_WHEELHOUSE"] or {}
    checks["all_python_closure_artifacts_available"] = {
        "pass": wh.get("all_expected_packages_downloaded") is True
        and wh.get("closure_coverage") == args.population_count,
        "closure_coverage": wh.get("closure_coverage"),
    }

    # 5. wheel hashes frozen
    checks["all_wheel_hashes_frozen"] = {
        "pass": wh.get("all_wheel_hashes_frozen") is True,
        "n_hashes": wh.get("n_hashes"),
    }

    # 6. native dependencies validated
    nat = receipts["RECEIPT_NATIVE"] or {}
    checks["all_native_dependencies_validated"] = {
        "pass": nat.get("all_native_profiles_validated") is True,
        "profiles": nat.get("validated_profiles"),
    }

    # 7. docker images built
    checks["all_docker_images_built"] = {
        "pass": build_receipt.get("all_planned_images_built") is True,
        "built": build_receipt.get("built"),
        "planned": build_receipt.get("planned"),
    }

    # 8. image digests frozen
    digs = receipts["RECEIPT_DIGESTS"] or {}
    checks["all_image_digests_frozen"] = {
        "pass": digs.get("all_digests_frozen") is True,
        "digests": digs.get("digests"),
    }

    # 9. profile smoke tests PASS (all 219 / all profiles)
    smoke = receipts["RECEIPT_SMOKE"] or {}
    checks["all_profile_smoke_tests_pass"] = {
        "pass": smoke.get("all_profiles_pass") is True
        and smoke.get("n_profiles") == len(profiles),
        "n_profiles_passed": smoke.get("n_profiles"),
    }

    # 10. install works with network disabled
    off = receipts["RECEIPT_OFFLINE"] or {}
    checks["install_works_network_disabled"] = {
        "pass": off.get("all_offline_installs_pass") is True
        and off.get("n_tasks") == args.population_count,
        "n_tasks": off.get("n_tasks"),
    }

    # 11. no dependency dynamically fetched during scientific execution
    checks["no_dynamic_fetch_during_scientific_execution"] = {
        "pass": off.get("no_network_bytes") is True,
        "network_guard": off.get("network_guard"),
    }

    all_pass = all(v["pass"] for v in checks.values())
    ready = bool(all_pass) and n_tasks == args.population_count

    prior = load_json(GATE_OUT, {})
    gate = {
        "artifact": "ENV_CANON_GATE",
        "ENV_CANON_READY": ready,
        "reason": "ALL_GATE_CHECKS_PASS" if ready
        else "PHASE_B_DYNAMIC_VALIDATION_NOT_YET_EXECUTED" if not build_receipt
        else "GATE_CHECK_FAILURE",
        "phase": "PHASE_B",
        "population": {"authoritative_count": args.population_count, "mapped": n_tasks},
        "fail_closed": True,
        "checks": checks,
        "phase_a": prior.get("phase_a", {}),
        "profile_counts": prior.get("profile_counts", {}),
        "phase_a_reference": prior.get("phase_a", {}),
    }
    with open(GATE_OUT, "w", encoding="utf-8") as fh:
        json.dump(gate, fh, indent=2, sort_keys=True)

    print(json.dumps(gate, indent=2, sort_keys=True))
    print("ENV_CANON_READY =", "TRUE" if ready else "FALSE")
    if not ready:
        failed = [k for k, v in checks.items() if not v["pass"]]
        print("FAILED CHECKS:", failed)
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main())
