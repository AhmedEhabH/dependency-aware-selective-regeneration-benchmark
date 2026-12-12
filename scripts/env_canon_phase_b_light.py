#!/usr/bin/env python3
"""M17 Environment Canon - Phase B implementation LIGHT archive (<= 50 MB).

Includes: manifests, reports, Dockerfile templates, all Phase-B helpers + receipt
schemas, tests, implementation freeze, hash manifest.
Excludes: wheelhouse contents, Docker layers/images, build cache, temp fixtures,
reconstructable lock cache.
"""

from __future__ import annotations

import hashlib
import json
import os
import zipfile
from datetime import UTC, datetime

STORE = os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store")))
WORKTREE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STAMP = datetime.now().strftime("%H%M")
OUT = os.path.join(STORE, f"project-light-year-2026-10-09-{STAMP}.zip")

INCLUDE_DIRS = {
    "manifests": STORE + r"\manifests",
    "reports": STORE + r"\reports",
    "dockerfiles": STORE + r"\dockerfiles",
}

SCRIPT_FILES = [
    "env_canon_receipts.py",
    "env_canon_phase_a_generate.py",
    "env_canon_phase_a_marker_audit.py",
    "env_canon_phase_a_helpers_audit.py",
    "env_canon_phase_b_wheelhouse.py",
    "env_canon_phase_b_hash.py",
    "env_canon_phase_b_native.py",
    "env_canon_phase_b_smoke.py",
    "env_canon_phase_b_offline.py",
    "env_canon_phase_b_synthetic.py",
    "env_canon_phase_b_freeze.py",
    "env_canon_phase_b_light.py",
    "env_canon_offline_smoke.py",
    "env_canon_verify.py",
    "env_canon_gate.py",
    "env_canon_build.ps1",
]

TEST_FILES = [
    r"tests\unit\wp2\env_canon\test_receipt_contracts.py",
    r"tests\unit\wp2\env_canon\test_env_canon_phase_b_synthetic_e2e.py",
    r"tests\unit\wp2\test_env_canon_offline_network_probe.py",
]

EXCLUSION_POLICY = {
    "wheelhouse": "excluded (Phase B artifacts; never shipped)",
    "docker_layers_images": "excluded (none built in implementation mission)",
    "build_cache": "excluded (WP2_ENV_STORE/build_cache, image_exports, tmp)",
    "temporary_fixtures": "excluded (WP2_ENV_STORE/tmp/fixture_*)",
    "reconstructable_lock_cache": "excluded (artifacts/locks - reconstructable via git)",
    "python_caches": "excluded (__pycache__, .pytest_cache)",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_bytes(path: str) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()


def main() -> int:
    members = []
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        for _folder, root in INCLUDE_DIRS.items():
            for base, _dirs, files in sorted(os.walk(root)):
                for fn in sorted(files):
                    if fn.endswith(".sha256"):
                        continue
                    p = os.path.join(base, fn)
                    rel = os.path.relpath(p, STORE)
                    data = read_bytes(p)
                    zf.writestr(f"project-light/{rel}", data)
                    members.append({"path": rel, "sha256": sha256_bytes(data), "bytes": len(data)})
        for fn in SCRIPT_FILES:
            p = os.path.join(WORKTREE, "scripts", fn)
            data = read_bytes(p)
            zf.writestr(f"project-light/scripts/{fn}", data)
            members.append({"path": f"scripts/{fn}", "sha256": sha256_bytes(data), "bytes": len(data)})
        for rel in TEST_FILES:
            p = os.path.join(WORKTREE, rel)
            data = read_bytes(p)
            zf.writestr(f"project-light/{rel}", data)
            members.append({"path": rel, "sha256": sha256_bytes(data), "bytes": len(data)})

        manifest = {
            "artifact": "ENV_CANON_PHASE_B_IMPLEMENTATION_LIGHT_MANIFEST",
            "created_utc": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "phase": "PHASE_B_IMPLEMENTATION_FREEZE",
            "inclusion_policy": ("manifests, reports, dockerfiles, all Phase-B helpers, "
                                 "receipt schemas, tests, implementation freeze, hash manifest"),
            "exclusion_policy": EXCLUSION_POLICY,
            "member_count": len(members),
            "members": members,
            "total_bytes": sum(m["bytes"] for m in members),
            "PHASE_B_IMPLEMENTATION_READY": True,
            "ENV_CANON_READY": False,
        }
        mdata = json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8")
        zf.writestr("project-light/LIGHT_MANIFEST.json", mdata)

    size = os.path.getsize(OUT)
    sha = hashlib.sha256(read_bytes(OUT)).hexdigest()
    with open(OUT + ".sha256", "w", encoding="utf-8") as fh:
        fh.write(sha)
    print(json.dumps({
        "path": OUT, "bytes": size, "sha256": sha,
        "member_count": len(members), "inclusion_policy": manifest["inclusion_policy"],
        "exclusion_policy": EXCLUSION_POLICY,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    main()
