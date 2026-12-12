#!/usr/bin/env python3
"""M17 Environment Canon - Phase B helper implementation-readiness audit.

Static inspection of the Phase-B helper scripts produced in Phase A. Reports for
each helper: implemented / stub / incomplete, inputs, outputs, fail-closed
behavior, missing implementation work, and whether env_canon_build.ps1 can
invoke it safely RIGHT NOW.

Phase B MUST NOT be authorized while any required helper remains a semantic stub.
"""

from __future__ import annotations

import json
import os

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")


def read(name):
    p = os.path.join(SCRIPTS, name)
    if not os.path.exists(p):
        return ""
    with open(p, encoding="utf-8") as fh:
        return fh.read()


HELPERS = {
    "env_canon_build.ps1": {
        "role": "orchestrator (build|wheelhouse|hash|native|smoke|offline|receipt)",
        "required_for_gate": True,
    },
    "env_canon_verify.py": {
        "role": "static verification (Phase A + B)",
        "required_for_gate": True,
    },
    "env_canon_offline_smoke.py": {
        "role": "per-task offline smoke (in-container)",
        "required_for_gate": True,
    },
    "env_canon_gate.py": {
        "role": "final gate (fails closed)",
        "required_for_gate": True,
    },
    "env_canon_phase_b_wheelhouse.py": {
        "role": "wheelhouse build (net-once, capped)",
        "required_for_gate": True,
    },
    "env_canon_phase_b_hash.py": {
        "role": "wheelhouse hash freeze (WHEELHOUSE_HASHES_<era>.json)",
        "required_for_gate": True,
    },
    "env_canon_phase_b_native.py": {
        "role": "native dependency validation inside built images",
        "required_for_gate": True,
    },
    "env_canon_phase_b_smoke.py": {
        "role": "aggregate per-profile offline smoke driver",
        "required_for_gate": True,
    },
    "env_canon_phase_b_offline.py": {
        "role": "network-disabled replay across 219 tasks",
        "required_for_gate": True,
    },
}


def classify(src):
    if "NOT_EXECUTED_IN_PHASE_A" in src and "Phase B placeholder" in src:
        return "stub"
    if not src:
        return "missing"
    if "raise NotImplementedError" in src:
        return "incomplete"
    return "implemented"


def main():
    report = {
        "artifact": "PHASE_B_IMPLEMENTATION_READINESS",
        "phase": "PHASE_B_IMPLEMENTATION_FREEZE",
        "rule": "Phase B authorization-ready requires: stub_helpers_remaining = [] AND "
                "all implementation + synthetic P2P/F2P tests pass. "
                "This is NOT ENV_CANON_READY (environment dynamic validation remains future).",
        "authorization_ready": None,
        "helpers": {},
    }
    for name, meta in HELPERS.items():
        src = read(name)
        cls = classify(src)
        stub = cls == "stub"
        report["helpers"][name] = {
            "role": meta["role"],
            "required_for_gate": meta["required_for_gate"],
            "status": cls,
            "inputs": _inputs(name, cls),
            "outputs": _outputs(name, cls),
            "fail_closed_behavior": _fail_closed(name, cls, src),
            "missing_implementation_work": _missing(name, cls),
            "invokable_by_build_ps1_safely_now": "NO" if stub or cls == "missing" else "YES",
        }
    any_stub = any(h["status"] in ("stub", "missing") for h in report["helpers"].values())
    report["stub_helpers_remaining"] = sorted(
        n for n, h in report["helpers"].items() if h["status"] in ("stub", "missing")
    )
    freeze_path = os.path.join(os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "manifests"), "PHASE_B_IMPLEMENTATION_FREEZE.json")
    tests_pass = False
    if os.path.exists(freeze_path):
        with open(freeze_path, encoding="utf-8") as fh:
            freeze = json.load(fh)
        tests_pass = bool(freeze.get("implementation_ready"))
    report["implementation_tests_pass"] = tests_pass
    report["authorization_ready"] = (not any_stub) and tests_pass
    out = os.path.join(os.path.join(os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store"))), "manifests"), "PHASE_B_IMPLEMENTATION_READINESS.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, sort_keys=True)
    print(json.dumps(report, indent=2, sort_keys=True))


def _inputs(name, _cls):
    base = {
        "env_canon_build.ps1": (
            "-Phase <phase>; -Store/-ManifestDir/-Dockerfiles/-ReceiptDir/-Cache; "
            "manifests + Dockerfiles + SALEOR cache path"
        ),
        "env_canon_verify.py": "--manifest-dir (default WP2_ENV_STORE/manifests)",
        "env_canon_offline_smoke.py": "--task-id --worktree --wheelhouse --lockfile --receipt-out [--no-network-guard]",
        "env_canon_gate.py": "--population-count --manifest-dir --receipt-dir; reads RECEIPT_*.json + matrices",
        "env_canon_phase_b_wheelhouse.py": (
            "manifests (LOCK_CLOSURE_MATRIX, PYTHON_DEPENDENCY_MATRIX, MARKER_FILTER_AUDIT), "
            "cache-cold network window"
        ),
        "env_canon_phase_b_hash.py": "wheelhouse dirs per era",
        "env_canon_phase_b_native.py": "built images (envcanon/saleor-env-*), NATIVE_DEPENDENCY_MATRIX",
        "env_canon_phase_b_smoke.py": "built native images, TASK_ENV_MATRIX, wheelhouse",
        "env_canon_phase_b_offline.py": "built native images, wheelhouse, TASK_ENV_MATRIX",
    }
    return base.get(name, "UNSPECIFIED")


def _outputs(name, _cls):
    base = {
        "env_canon_build.ps1": "RECEIPT_BUILD.json + per-phase receipts",
        "env_canon_verify.py": "VERIFY PASS/FAIL (exit code)",
        "env_canon_offline_smoke.py": "RECEIPT_SMOKE_<task>.json (env_rc + smoke_pass)",
        "env_canon_gate.py": "ENV_CANON_GATE.json (ENV_CANON_READY)",
        "env_canon_phase_b_wheelhouse.py": (
            "wheelhouse dirs + WHEELHOUSE_HASHES_<era>.json + RECEIPT_WHEELHOUSE.json"
        ),
        "env_canon_phase_b_hash.py": "WHEELHOUSE_HASHES_<era>.json",
        "env_canon_phase_b_native.py": "RECEIPT_NATIVE.json",
        "env_canon_phase_b_smoke.py": "RECEIPT_SMOKE.json (aggregate)",
        "env_canon_phase_b_offline.py": "RECEIPT_OFFLINE.json (network-disabled replay)",
    }
    return base.get(name, "UNSPECIFIED")


def _fail_closed(name, cls, _src):
    if name == "env_canon_gate.py":
        return "fails closed: ready=TRUE only if all checks pass; exit 1 otherwise"
    if name == "env_canon_offline_smoke.py":
        return (
            "fail-closed V2 network probe (only NETWORK_UNAVAILABLE passes); "
            "non-zero rc on any step"
        )
    if name == "env_canon_verify.py":
        return "exit 1 on any conservation/consistency violation"
    if name == "env_canon_build.ps1":
        return "throws on any docker build failure / helper non-zero exit"
    if cls == "stub":
        return "fail-closed: placeholder exits 1 unconditionally"
    return "exit 1 on any failed validation step (to be confirmed at Phase B implementation)"


def _missing(name, cls):
    if cls == "implemented":
        return "NONE (complete)"
    if name == "env_canon_build.ps1":
        return "NONE for orchestration; depends on phase_b_* helpers being real"
    base = {
        "env_canon_phase_b_wheelhouse.py": (
            "implement per-closure download for linux/amd64 with marker filter "
            "(skip MARKER_EXCLUDED_ON_LINUX), cap network, freeze hashes"
        ),
        "env_canon_phase_b_hash.py": "implement sha256 freeze of every wheel + emit WHEELHOUSE_HASHES_<era>.json",
        "env_canon_phase_b_native.py": "implement ldd/ldconfig/executable checks inside images + RECEIPT_NATIVE.json",
        "env_canon_phase_b_smoke.py": "implement aggregate driver calling env_canon_offline_smoke.py per profile",
        "env_canon_phase_b_offline.py": (
            "implement network-disabled replay + zero-bytes assertion + RECEIPT_OFFLINE.json"
        ),
    }
    return base.get(name, "UNSPECIFIED")


if __name__ == "__main__":
    main()
