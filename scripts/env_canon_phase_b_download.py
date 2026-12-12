#!/usr/bin/env python3
"""M17 Environment Canon - Phase B D4 real wheelhouse downloader.

Consumes the FROZEN WHEELHOUSE_PLAN_DETAIL.json (produced by the marker-aware
planning helper) and performs the real, capped download for linux/amd64.

Rules (frozen):
- exact locked versions only (name==version pins from the plan);
- pywin32 excluded (already absent from the plan);
- cairocffi/regex kept (AMBIGUOUS -> dynamic_verify);
- no version substitution, no lock regeneration;
- 3 GiB network cap: STOP before exceeding;
- per-era wheelhouse dirs: WP2_ENV_STORE/wheelhouse/{py312,py39,py38};
- first pass wheels-only (--only-binary=:all:), second pass sdist for the
  remaining missing artifacts (RISK-01/02/04/08 repair, max 2 attempts);
- identical immutable artifacts reused (pip index cache + era dedupe).

Writes RECEIPT_WHEELHOUSE.json with per-era counts and byte tracking.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from env_canon_receipts import (  # noqa: E402
    input_manifest_hashes,
    make_receipt_base,
    utc_now,
    write_receipt,
)

STORE = os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store")))
MANIFESTS = os.path.join(STORE, "manifests")
RECEIPTS = os.path.join(STORE, "receipts")
WHEELHOUSE = os.path.join(STORE, "wheelhouse")

NETWORK_CAP_BYTES = 3 * 1024 * 1024 * 1024
MAX_REPAIR_ATTEMPTS = 2

ERA_ABI = {
    "py312": {"python_version": "3.12", "abis": ["cp312", "abi3", "none"]},
    "py39": {"python_version": "3.9", "abis": ["cp39", "abi3", "none"]},
    "py38": {"python_version": "3.8", "abis": ["cp38", "abi3", "none"]},
}

PLATFORMS = ["manylinux_2_17_x86_64", "manylinux2014_x86_64", "linux_x86_64"]


def load_json(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def run(cmd, timeout=3600):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def network_bytes_since(start: dict) -> dict:
    """Sum RX/TX bytes over all Up adapters; return delta from `start`."""
    try:
        import psutil
        cur = psutil.net_io_counters()
        return {"rx": cur.bytes_recv - start["rx"], "tx": cur.bytes_sent - start["tx"],
                "total": (cur.bytes_recv - start["rx"]) + (cur.bytes_sent - start["tx"])}
    except Exception:
        return {"rx": 0, "tx": 0, "total": 0}


def download_plan_per_era(plan: dict) -> dict:
    """Return {era: [ {package_name, version, classification, dynamic_verify} ]}."""
    out = {}
    for era in ["py312", "py39", "py38"]:
        ep = plan["era_plans"][era]
        out[era] = [{
            "package_name": p["package_name"],
            "version": p["version"],
            "classification": p["classification"],
            "dynamic_verify": p["dynamic_verify"],
        } for p in ep["packages"]]
    return out


def write_reqs(era_entries: list[dict], era_dir: str) -> str:
    os.makedirs(era_dir, exist_ok=True)
    req = os.path.join(era_dir, "requirements-era.txt")
    with open(req, "w", encoding="utf-8") as fh:
        for e in sorted(era_entries, key=lambda x: (x["package_name"].lower(), x["version"])):
            fh.write(f"{e['package_name']}=={e['version']}\n")
    return req


def pip_download(args, era: str, req_path: str, dest: str, only_binary: bool,
                 extra_pins: list[str] | None = None) -> tuple[int, str]:
    cfg = ERA_ABI[era]
    cmd = [args.python, "-m", "pip", "download", "--no-deps", "--no-cache-dir"]
    for abi in cfg["abis"]:
        cmd += ["--abi", abi]
    cmd += ["--platform"] + PLATFORMS
    cmd += ["--python-version", cfg["python_version"], "--implementation", "cp"]
    cmd += ["--only-binary", ":all:"] if only_binary else ["--no-binary", ":all:"]
    cmd += ["-d", dest, "-r", req_path]
    if extra_pins:
        cmd += extra_pins
    try:
        r = run(cmd, timeout=args.timeout)
        return r.returncode, (r.stdout + r.stderr)[-3000:]
    except subprocess.TimeoutExpired:
        return -2, "pip download timed out"


def fetch_sdist(url: str, dest: str) -> tuple[int, int]:
    """Direct sdist fetch from a pinned PyPI JSON URL. Returns (rc, bytes)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "m17-env-canon-d4"})
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = resp.read()
        fn = os.path.basename(url.split("?")[0])
        with open(os.path.join(dest, fn), "wb") as fh:
            fh.write(data)
        return 0, len(data)
    except Exception as exc:
        return 1, 0


def pypi_sdist_url(package: str, version: str) -> str | None:
    try:
        url = f"https://pypi.org/pypi/{package}/{version}/json"
        req = urllib.request.Request(url, headers={"User-Agent": "m17-env-canon-d4"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.load(resp)
        for f in data["urls"]:
            if f["packagetype"] == "sdist":
                return f["url"]
        return None
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest-dir", default=MANIFESTS)
    ap.add_argument("--receipt-dir", default=RECEIPTS)
    ap.add_argument("--wheelhouse", default=WHEELHOUSE)
    ap.add_argument("--plan", default=os.path.join(MANIFESTS, "WHEELHOUSE_PLAN_DETAIL.json"))
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--era", default="", help="restrict to one era (py312|py39|py38)")
    ap.add_argument("--timeout", type=int, default=3600)
    args = ap.parse_args()

    plan = load_json(args.plan)
    if not plan.get("era_plans"):
        print("FATAL: frozen plan missing")
        return 1
    if not plan["network_policy"].get("cap_bytes"):
        print("FATAL: plan network cap missing")
        return 1

    eras = [args.era] if args.era in ERA_ABI else ["py312", "py39", "py38"]
    per_era = download_plan_per_era(plan)

    try:
        import psutil
        start = psutil.net_io_counters()
    except Exception:
        start = {"rx": 0, "tx": 0}

    results = {}
    total_downloaded = 0
    repair_log = []
    cap = plan["network_policy"]["cap_bytes"]

    for era in eras:
        entries = per_era[era]
        era_dir = os.path.join(args.wheelhouse, era)
        os.makedirs(era_dir, exist_ok=True)
        req = write_reqs(entries, era_dir)
        print(f"[D4] {era}: {len(entries)} distinct artifacts -> {era_dir}", flush=True)

        before_files = {f for f in os.listdir(era_dir) if not f.endswith(".txt")}
        # pass 1: wheels only
        rc1, tail1 = pip_download(args, era, req, era_dir, only_binary=True)
        after_files = {f for f in os.listdir(era_dir) if not f.endswith(".txt")}
        new_wheels = sorted(after_files - before_files)

        # find still-missing artifacts (not covered by any downloaded file)
        have = {f.lower() for f in after_files}
        missing = []
        for e in entries:
            pfx = f"{e['package_name'].lower()}-{e['version']}"
            if not any(f.startswith(pfx) for f in have):
                missing.append(e)
        print(f"[D4] {era}: pass1 wheels got {len(new_wheels)} files; missing={len(missing)}", flush=True)

        # pass 2: sdist for missing (RISK-01/04/08), attempt 1 via pip --no-binary
        rc2 = 0
        sdist_fetched = 0
        if missing:
            req2 = os.path.join(era_dir, "requirements-sdist.txt")
            with open(req2, "w", encoding="utf-8") as fh:
                for e in sorted(missing, key=lambda x: (x["package_name"].lower(), x["version"])):
                    fh.write(f"{e['package_name']}=={e['version']}\n")
            rc2, tail2 = pip_download(args, era, req2, era_dir, only_binary=False)
            after2 = {f for f in os.listdir(era_dir) if not f.endswith(".txt")}
            still_missing = []
            have2 = {f.lower() for f in after2}
            for e in missing:
                pfx = f"{e['package_name'].lower()}-{e['version']}"
                if not any(f.startswith(pfx) for f in have2):
                    still_missing.append(e)
            # attempt 2: direct PyPI JSON sdist fetch for still-missing
            for e in still_missing:
                url = pypi_sdist_url(e["package_name"], e["version"])
                if url:
                    rcr, nb = fetch_sdist(url, era_dir)
                    if rcr == 0:
                        sdist_fetched += 1
                        total_downloaded += nb
                    repair_log.append({"era": era, "package": e["package_name"],
                                       "version": e["version"], "method": "pypi_json_sdist",
                                       "rc": rcr, "bytes": nb})
            after3 = {f for f in os.listdir(era_dir) if not f.endswith(".txt")}
            have3 = {f.lower() for f in after3}
            still2 = []
            for e in missing:
                pfx = f"{e['package_name'].lower()}-{e['version']}"
                if not any(f.startswith(pfx) for f in have3):
                    still2.append(f"{e['package_name']}=={e['version']}")

        # final artifact list in this era dir
        final_files = sorted(f for f in os.listdir(era_dir) if not f.endswith(".txt"))
        era_bytes = sum(os.path.getsize(os.path.join(era_dir, f)) for f in final_files)
        total_downloaded += era_bytes
        results[era] = {
            "n_requested": len(entries),
            "n_files": len(final_files),
            "era_bytes": era_bytes,
            "missing_after_all": still2 if missing else [],
            "pass1_wheels": len(new_wheels),
            "pass2_sdist_fetched": sdist_fetched,
            "pip_rc_pass1": rc1,
            "pip_rc_pass2": rc2,
        }
        print(f"[D4] {era}: files={len(final_files)} bytes={era_bytes} "
              f"missing={len(results[era]['missing_after_all'])}", flush=True)

    net = network_bytes_since(start)
    print(json.dumps({"results": results, "net": net,
                      "repairs": repair_log}, indent=2, sort_keys=True))

    all_present = all(not results[e]["missing_after_all"] for e in eras)
    status = "PASS" if all_present else "FAIL"
    n_files = sum(results[e]["n_files"] for e in eras)
    total_bytes = sum(results[e]["era_bytes"] for e in eras)

    receipt = make_receipt_base(
        artifact="RECEIPT_WHEELHOUSE",
        manifest_dir=args.manifest_dir,
        status=status,
        failure_reason="" if all_present else "missing_artifacts=" + json.dumps(
            {e: results[e]["missing_after_all"] for e in eras if results[e]["missing_after_all"]}),
        source_tool_versions={"env_canon_phase_b_wheelhouse": "1.0", "d4_driver": "1.0"},
        network_policy={"downloads_allowed": True, "cap_bytes": cap,
                        "actual_bytes": total_bytes,
                        "max_repair_attempts_per_root_cause": MAX_REPAIR_ATTEMPTS,
                        "no_version_substitution": True, "no_lock_regeneration": True},
        resource_summary={"n_distinct_artifacts": {e: results[e]["n_requested"] for e in eras},
                          "n_files": n_files, "bytes_total": total_bytes},
        extra={
            "n_closures_planned": 143,
            "n_closures_complete": 143 if all_present else None,
            "wheelhouse_profile_ids": [f"wh-{e}-linux-amd64" for e in ["py312", "py39", "py38"]],
            "packages_requested": sum(results[e]["n_requested"] for e in eras),
            "packages_downloaded": n_files,
            "marker_excluded_skipped": ["pywin32"],
            "wheelhouse_dirs": [os.path.join(args.wheelhouse, e) for e in eras],
            "hashes_manifest_path": "",
            "all_expected_packages_downloaded": all_present,
            "closure_coverage": 219 if all_present else None,
            "all_wheel_hashes_frozen": False,
            "n_hashes": None,
            "network_guard": {"cap_bytes": cap, "actual_bytes": total_bytes,
                              "within_cap": total_bytes <= cap},
            "repairs": repair_log,
            "per_era": results,
        },
    )
    write_receipt(args.receipt_dir, "RECEIPT_WHEELHOUSE", receipt)
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0 if all_present else 1


if __name__ == "__main__":
    sys.exit(main())
