#!/usr/bin/env python3
"""M17 Environment Canon - Phase B hash helper.

SHA256 every artifact under a wheelhouse dir, detect duplicate-content wheels,
reject same logical artifact with an unexpected hash, and emit a deterministic
WHEELHOUSE_HASHES_<era>.json per era. Supports synthetic fixture directories.

Fail closed (exit 1) on:
- same (name, version, platform) artifact with differing sha256 (unexpected hash)
- unreadable artifact
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from env_canon_receipts import make_receipt_base, utc_now, write_receipt

STORE = os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store")))
WHEELHOUSE = os.path.join(STORE, "wheelhouse")
MANIFESTS = os.path.join(STORE, "manifests")
RECEIPTS = os.path.join(STORE, "receipts")

HASH_SCHEMA = "M17_ENV_CANON_WHEELHOUSE_HASHES_V1"

ARTIFACT_EXT = (".whl", ".tar.gz", ".zip")
_WHEEL_RE = re.compile(r"^(?P<name>.+?)-(?P<version>\d[^-]*)-(?P<py>[^-]+)-(?P<abi>[^-]+)-(?P<plat>.+)\.whl$")
_SDIST_RE = re.compile(r"^(?P<name>.+?)-(?P<version>\d[^-]*)\.tar\.gz$")


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def classify_artifact(filename: str) -> dict | None:
    base = filename
    if base.endswith(".whl"):
        m = _WHEEL_RE.match(base)
        if m:
            return {"kind": "wheel", "name": m["name"].lower(), "version": m["version"],
                    "platform": m["plat"], "logical_key": (m["name"].lower(), m["version"], m["plat"])}
        return None
    if base.endswith(".tar.gz"):
        m = _SDIST_RE.match(base)
        if m:
            return {"kind": "sdist", "name": m["name"].lower(), "version": m["version"],
                    "platform": "sdist", "logical_key": (m["name"].lower(), m["version"], "sdist")}
    return None


def scan_dir(wheelhouse_dir: str) -> dict:
    artifacts = []
    for root, _dirs, files in os.walk(wheelhouse_dir):
        for fn in sorted(files):
            if not fn.endswith(ARTIFACT_EXT):
                continue
            path = os.path.join(root, fn)
            info = classify_artifact(fn)
            artifacts.append({
                "path": path,
                "filename": fn,
                "size": os.path.getsize(path),
                "sha256": sha256_file(path),
                "kind": info["kind"] if info else "unclassified",
                "name": info["name"] if info else None,
                "version": info["version"] if info else None,
                "platform": info["platform"] if info else None,
                "logical_key": info["logical_key"] if info else None,
            })
    artifacts.sort(key=lambda a: (a["path"], a["filename"]))

    duplicate_content = {}
    by_content = {}
    for a in artifacts:
        by_content.setdefault(a["sha256"], []).append(a["filename"])
    for sha, names in by_content.items():
        if len(names) > 1:
            duplicate_content[sha] = sorted(names)

    unexpected_hash = []
    by_logical = {}
    for a in artifacts:
        if a["logical_key"] is None:
            continue
        by_logical.setdefault(a["logical_key"], []).append(a)
    for key, group in sorted(by_logical.items()):
        shas = {a["sha256"] for a in group}
        if len(shas) > 1:
            unexpected_hash.append({
                "name": key[0], "version": key[1], "platform": key[2],
                "sha256s": sorted(shas), "files": [a["filename"] for a in group],
            })

    return {
        "artifact": "WHEELHOUSE_HASHES",
        "schema_version": HASH_SCHEMA,
        "utc": utc_now(),
        "wheelhouse_dir": wheelhouse_dir,
        "n_artifacts": len(artifacts),
        "artifacts": artifacts,
        "duplicate_content": duplicate_content,
        "unexpected_hash_artifacts": unexpected_hash,
    }


def verify_against_hashes(artifacts: list[dict], expected_hashes: dict) -> list[dict]:
    """Reject artifacts whose sha256 differs from the recorded expected hash.

    expected_hashes maps logical filename -> sha256 (as emitted by WHEELHOUSE_HASHES).
    """
    mismatches = []
    by_filename = {a["filename"]: a for a in artifacts}
    for filename, expected in expected_hashes.items():
        artifact = by_filename.get(filename)
        if artifact is None:
            mismatches.append({"filename": filename, "problem": "missing", "expected": expected})
        elif artifact["sha256"] != expected:
            mismatches.append({"filename": filename, "problem": "unexpected_hash",
                               "expected": expected, "actual": artifact["sha256"]})
    return mismatches


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wheelhouse-dir", default=WHEELHOUSE)
    ap.add_argument("--era", required=True, help="py312|py39|py38")
    ap.add_argument("--manifest-dir", default=MANIFESTS)
    ap.add_argument("--receipt-dir", default=RECEIPTS)
    ap.add_argument("--hashes-out", default="")
    ap.add_argument("--verify", default="",
                    help="path to an existing WHEELHOUSE_HASHES_<era>.json to verify against")
    args = ap.parse_args()

    era_dir = os.path.join(args.wheelhouse_dir, args.era)
    if not os.path.isdir(era_dir):
        print(f"FATAL: wheelhouse era dir missing: {era_dir}")
        return 1

    scan = scan_dir(era_dir)
    verify_path = args.verify
    mismatches = []
    if not verify_path:
        default_out = os.path.join(args.manifest_dir, f"WHEELHOUSE_HASHES_{args.era}.json")
        if os.path.exists(default_out):
            verify_path = default_out
    if verify_path:
        with open(verify_path, encoding="utf-8") as fh:
            expected = json.load(fh)
        expected_map = {a["filename"]: a["sha256"] for a in expected.get("artifacts", [])}
        mismatches = verify_against_hashes(scan["artifacts"], expected_map)
        scan["verify_result"] = {
            "verified_against": verify_path,
            "n_mismatches": len(mismatches),
            "mismatches": mismatches,
        }

    bad = scan["unexpected_hash_artifacts"]
    if bad or mismatches:
        problems = []
        if bad:
            problems.append(f"unexpected_hash_artifacts={len(bad)}")
        if mismatches:
            problems.append(f"verify_mismatches={len(mismatches)}")
        print("FATAL: " + ";".join(problems) + " ->",
              json.dumps({"bad": bad, "mismatches": mismatches}, sort_keys=True))
        os.makedirs(args.receipt_dir, exist_ok=True)
        receipt = make_receipt_base(
            artifact="RECEIPT_HASH", manifest_dir=args.manifest_dir, status="FAIL",
            failure_reason=";".join(problems),
            source_tool_versions={"env_canon_phase_b_hash": "1.0"},
            network_policy={"policy": "OFFLINE"},
            resource_summary={"n_artifacts": scan["n_artifacts"]},
            extra={"era": args.era, "unexpected_hash_artifacts": bad, "verify_mismatches": mismatches},
        )
        write_receipt(args.receipt_dir, "RECEIPT_HASH", receipt)
        return 1

    out = args.hashes_out or os.path.join(
        args.manifest_dir, f"WHEELHOUSE_HASHES_{args.era}.json"
    )
    # deterministic serialization
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(scan, fh, indent=2, sort_keys=True)

    os.makedirs(args.receipt_dir, exist_ok=True)
    receipt = make_receipt_base(
        artifact="RECEIPT_HASH", manifest_dir=args.manifest_dir, status="PASS",
        source_tool_versions={"env_canon_phase_b_hash": "1.0"},
        network_policy={"policy": "OFFLINE"},
        resource_summary={"n_artifacts": scan["n_artifacts"], "n_duplicate_content": len(scan["duplicate_content"])},
        extra={"era": args.era, "hashes_path": os.path.basename(out),
               "n_duplicate_content_groups": len(scan["duplicate_content"])},
    )
    write_receipt(args.receipt_dir, "RECEIPT_HASH", receipt)
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
