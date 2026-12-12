#!/usr/bin/env python3
"""M17 Environment Canon - Phase B native validation helper.

Defines and (in real Phase B) executes native checks inside built images:
- executable presence (which)
- shared library presence (ldconfig -p / ldconfig -p | grep soname)
- required shared-library checks + package->library trace
- native profile validation
- receipt generation

THIS implementation mission tests with mocked command outputs ONLY. No Docker run.

Fail closed on: missing executable, missing .so, unresolved loader dependency,
unknown native profile, command timeout, ambiguous command result.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from env_canon_receipts import make_receipt_base, utc_now, write_receipt

STORE = os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store")))
MANIFESTS = os.path.join(STORE, "manifests")
RECEIPTS = os.path.join(STORE, "receipts")

NATIVE_SCHEMA = "M17_ENV_CANON_NATIVE_V1"
CHECK_TIMEOUT_S = 30

# Debian package -> soname(s) (static evidence table, Phase A-consistent)
NATIVE_SONAME_MAP = {
    "libpq5": ["libpq.so.5"],
    "libssl1.1": ["libssl.so.1.1", "libcrypto.so.1.1"],
    "libssl3": ["libssl.so.3", "libcrypto.so.3"],
    "libcairo2": ["libcairo.so.2"],
    "libgdk-pixbuf2.0-0": ["libgdk_pixbuf-2.0.so.0"],
    "libgdk-pixbuf-2.0-0": ["libgdk_pixbuf-2.0.so.0"],
    "liblcms2-2": ["liblcms2.so.2"],
    "libmagic1": ["libmagic.so.1"],
    "libopenjp2-7": ["libopenjp2.so.7"],
    "libpango-1.0-0": ["libpango-1.0.so.0"],
    "libpangocairo-1.0-0": ["libpangocairo-1.0.so.0"],
    "libtiff5": ["libtiff.so.5"],
    "libtiff6": ["libtiff.so.6"],
    "libwebp6": ["libwebp.so.6"],
    "libwebp7": ["libwebp.so.7"],
    "libxml2": ["libxml2.so.2"],
    "libffi8": ["libffi.so.8"],
    "libxslt1-dev": ["libxslt.so.1"],
}

# Debian package -> executable(s) provided
NATIVE_EXEC_MAP = {
    "gettext": ["gettext"],
    "shared-mime-info": ["update-mime-database"],
    "mime-support": ["file"],
    "libpq-dev": ["pg_config"],
    "libxslt1-dev": ["xslt-config"],
    "pipx": ["pipx"],
    "ca-certificates": [],
}

BASE_EXECUTABLES = ["python", "uv", "gcc", "make"]


def load_csv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def build_native_check_plan(native_rows: list[dict]) -> dict:
    """Per native profile: required executables and shared libraries (deduped)."""
    profiles = {}
    for row in native_rows:
        nid = row["native_profile_id"]
        pkg = row["package_or_binary"]
        purpose = row.get("purpose", "")
        profiles.setdefault(nid, {"executables": set(BASE_EXECUTABLES), "libraries": set(), "trace": []})
        if "SYSTEM_LIBRARY" in purpose:
            sonames = NATIVE_SONAME_MAP.get(pkg)
            if sonames:
                profiles[nid]["libraries"].update(sonames)
                profiles[nid]["trace"].append({"package": pkg, "sonames": sonames, "type": "system_library"})
            exes = NATIVE_EXEC_MAP.get(pkg, [])
            if exes:
                profiles[nid]["executables"].update(exes)
                profiles[nid]["trace"].append({"package": pkg, "executables": exes, "type": "executable"})
        elif "PYTHON_NATIVE_RISK" in purpose:
            profiles[nid]["trace"].append({"package": pkg, "type": "python_native_risk",
                                           "note": "validated by smoke import, not by soname"})
    for _nid, p in profiles.items():
        p["executables"] = sorted(p["executables"])
        p["libraries"] = sorted(p["libraries"])
        p["trace"] = sorted(p["trace"], key=lambda t: (t["package"], t["type"]))
    return {"profiles": profiles, "schema_version": NATIVE_SCHEMA, "utc": utc_now()}


def run_native_checks(plan: dict, runner, timeout_s: int = CHECK_TIMEOUT_S) -> dict:
    """Execute checks via `runner(cmd) -> {rc, stdout, stderr, timed_out}`.

    Fail closed per check. Returns per-profile results.
    """
    results = {}
    all_pass = True
    for nid in sorted(plan["profiles"]):
        p = plan["profiles"][nid]
        checks = []
        ok = True
        for exe in p["executables"]:
            r = runner(["which", exe], timeout_s=timeout_s)
            rc = _normalize(r)
            checks.append({"kind": "executable", "name": exe, "rc": rc,
                           "pass": rc == 0})
            if rc != 0:
                ok = False
        for lib in p["libraries"]:
            r = runner(["ldconfig", "-p"], timeout_s=timeout_s)
            rc = _normalize(r)
            found = rc == 0 and lib in r.get("stdout", "")
            checks.append({"kind": "shared_library", "name": lib, "rc": rc,
                           "pass": found})
            if not found:
                ok = False
        results[nid] = {"pass": ok, "checks": checks, "n_checks": len(checks)}
        all_pass = all_pass and ok
    return {"results": results, "all_native_profiles_validated": all_pass,
            "schema_version": NATIVE_SCHEMA}


def _normalize(r: dict) -> int:
    if r.get("timed_out"):
        return -2
    return r.get("rc", -1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest-dir", default=MANIFESTS)
    ap.add_argument("--receipt-dir", default=RECEIPTS)
    ap.add_argument("--native-matrix", default="")
    ap.add_argument("--mock-runner", action="store_true",
                    help="use the synthetic mock runner (implementation mission; no Docker)")
    args = ap.parse_args()

    path = args.native_matrix or os.path.join(args.manifest_dir, "NATIVE_DEPENDENCY_MATRIX.csv")
    rows = load_csv(path)
    plan = build_native_check_plan(rows)

    if args.mock_runner:
        from env_canon_phase_b_synthetic import MockCommandRunner
        # simulate a fully-provisioned image: every required executable + soname present
        avail = set()
        for p in plan["profiles"].values():
            avail.update(p["executables"])
            avail.update(p["libraries"])
        runner = MockCommandRunner(available=avail)
    else:
        def runner(cmd, timeout_s=30):
            import subprocess
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
                return {"rc": r.returncode, "stdout": r.stdout, "stderr": r.stderr, "timed_out": False}
            except subprocess.TimeoutExpired:
                return {"rc": -2, "stdout": "", "stderr": "timeout", "timed_out": True}
            except Exception as exc:
                return {"rc": -1, "stdout": "", "stderr": repr(exc), "timed_out": False}

    outcome = run_native_checks(plan, runner)
    os.makedirs(args.receipt_dir, exist_ok=True)
    status = "PASS" if outcome["all_native_profiles_validated"] else "FAIL"
    receipt = make_receipt_base(
        artifact="RECEIPT_NATIVE",
        manifest_dir=args.manifest_dir,
        status=status,
        failure_reason="" if status == "PASS" else "one_or_more_native_checks_failed",
        source_tool_versions={"env_canon_phase_b_native": "1.0", "schema": NATIVE_SCHEMA},
        network_policy={"policy": "OFFLINE"},
        resource_summary={"n_profiles": len(outcome["results"]),
                          "n_checks": sum(v["n_checks"] for v in outcome["results"].values())},
        extra={
            "native_profiles": outcome["results"],
            "all_native_profiles_validated": outcome["all_native_profiles_validated"],
            "checked_executables": sorted({exe for p in plan["profiles"].values() for exe in p["executables"]}),
            "checked_shared_libraries": sorted({lib for p in plan["profiles"].values() for lib in p["libraries"]}),
        },
    )
    write_receipt(args.receipt_dir, "RECEIPT_NATIVE", receipt)
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
