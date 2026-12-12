#!/usr/bin/env python3
"""M17 Environment Canon - synthetic fixture + mock runner for Phase-B implementation tests.

Used by the native helper (--mock-runner), the smoke/offline helpers (--synthetic),
and the synthetic E2E P2P/F2P tests. Contains NO real execution path.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os


class MockCommandRunner:
    """Fake runner: `available` = set of executables/libraries present in the image.

    `which X`  -> rc 0 if X in available else 1
    `ldconfig -p` -> lists available libraries as soname lines
    Timeout simulation: commands in `timeout_cmds` return rc -2 with timed_out=True.
    """

    def __init__(self, available=None, timeout_cmds=None):
        self.available = set(available or ())
        self.timeout_cmds = set(timeout_cmds or ())
        self.calls = []

    def __call__(self, cmd, timeout_s=30):
        self.calls.append({"cmd": list(cmd), "timeout_s": timeout_s})
        key = " ".join(cmd)
        if key in self.timeout_cmds:
            return {"rc": -2, "stdout": "", "stderr": "timed out", "timed_out": True}
        if cmd[0] == "which":
            exe = cmd[-1]
            return {"rc": 0 if exe in self.available else 1,
                    "stdout": f"/usr/bin/{exe}" if exe in self.available else "",
                    "stderr": "", "timed_out": False}
        if cmd[0] == "ldconfig":
            lines = [f"\t{lib} => /usr/lib/{lib}" for lib in sorted(self.available) if lib.startswith("lib")]
            return {"rc": 0, "stdout": "\n".join(lines), "stderr": "", "timed_out": False}
        if cmd[0] == "network_probe":
            status = self._network_status
            return {"rc": 0 if status == "NETWORK_UNAVAILABLE" else 1,
                    "stdout": status, "stderr": "", "timed_out": False}
        return {"rc": 1, "stdout": "", "stderr": "unknown mock command", "timed_out": False}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, sort_keys=True)


def make_wheel(dirpath, filename, content):
    os.makedirs(dirpath, exist_ok=True)
    with open(os.path.join(dirpath, filename), "wb") as fh:
        fh.write(content.encode("utf-8"))


def run_synthetic_gate(fx: dict, expected_population: int | None = None) -> dict:
    """Replicate the final gate contract over the synthetic fixture + receipts."""
    import csv as _csv
    import json as _json

    def _rows(name):
        p = os.path.join(fx["manifests"], name)
        with open(p, encoding="utf-8", newline="") as fh:
            return list(_csv.DictReader(fh))

    def _rec(name):
        p = os.path.join(fx["receipts"], f"{name}.json")
        if not os.path.exists(p):
            return {}
        with open(p, encoding="utf-8") as fh:
            return _json.load(fh)

    task = _rows("TASK_ENV_MATRIX.csv")
    profiles = _rows("ENV_PROFILE_MATRIX.csv")
    units = _rows("VALIDATION_UNIT_MATRIX.csv")
    prof_ids = {p["profile_id"] for p in profiles}
    expected = expected_population or len(task)

    checks = {}
    unknown = [r["task_id"] for r in task if r.get("env_profile_id") not in prof_ids]
    checks["complete_population_mapping"] = (len(task) == expected and len(unknown) == 0)
    checks["no_unknown_profile"] = len(unknown) == 0
    unit_members = {t for u in units for t in u["member_task_ids"].split(";") if t}
    checks["task_unit_mapping_complete"] = unit_members == {r["task_id"] for r in task}

    native = _rec("RECEIPT_NATIVE")
    smoke = _rec("RECEIPT_SMOKE")
    offline = _rec("RECEIPT_OFFLINE")
    wheelhouse = _rec("RECEIPT_WHEELHOUSE")
    checks["native_validated"] = native.get("status") == "PASS"
    checks["smoke_pass"] = smoke.get("status") == "PASS"
    checks["offline_pass"] = offline.get("status") == "PASS"
    checks["wheelhouse_planned_or_pass"] = wheelhouse.get("status") in ("PASS", "PLANNED_ONLY")
    checks["network_disabled"] = offline.get("no_network_bytes") is True

    ready = all(checks.values())
    return {
        "artifact": "SYNTHETIC_GATE",
        "ENV_CANON_READY": ready,
        "population_expected": expected,
        "population_mapped": len(task),
        "checks": checks,
        "failed": [k for k, v in checks.items() if not v],
    }


def build_synthetic_fixture(root: str) -> dict:
    """Create a miniature fixture tree under `root` and return its paths."""
    manifests = os.path.join(root, "manifests")
    receipts = os.path.join(root, "receipts")
    wheelhouse = os.path.join(root, "wheelhouse")
    os.makedirs(manifests, exist_ok=True)
    os.makedirs(receipts, exist_ok=True)

    l1 = "lock-sha-1111"
    l2 = "lock-sha-2222"
    l3 = "lock-sha-3333"
    nat_a = "nat-synth-a"
    nat_b = "nat-synth-b"
    nat_c = "nat-synth-c"

    task_rows = [
        {"task_id": "t-py312-a", "target_commit": "c312a", "parent_commit": "p312a",
         "era": "py312", "python_version": "3.12", "install_route": "UV_EXPORT",
         "lock_type": "uv", "lock_sha256": l1, "requirements_sha256": "",
         "pyproject_sha256": "pp-a", "frozen_plan_id": "", "frozen_plan_sha256": "",
         "frozen_plan_pin_set_sha256": "", "known_e4_status": "ENV_OK",
         "known_environment_status": "INSTALL_OK", "dependency_profile_id": "cl-1",
         "native_profile_id": nat_a, "wheelhouse_profile_id": "wh-py312-linux-amd64",
         "docker_profile_id": "dk-py312-bookworm", "env_profile_id": "ep-312",
         "evidence_source": "synthetic", "evidence_strength": "SYNTHETIC",
         "needs_dynamic_validation": "TRUE", "notes": ""},
        {"task_id": "t-py312-b", "target_commit": "c312b", "parent_commit": "p312b",
         "era": "py312", "python_version": "3.12", "install_route": "UV_EXPORT",
         "lock_type": "uv", "lock_sha256": l1, "requirements_sha256": "",
         "pyproject_sha256": "pp-b", "frozen_plan_id": "", "frozen_plan_sha256": "",
         "frozen_plan_pin_set_sha256": "", "known_e4_status": "ENV_OK",
         "known_environment_status": "INSTALL_OK", "dependency_profile_id": "cl-1",
         "native_profile_id": nat_a, "wheelhouse_profile_id": "wh-py312-linux-amd64",
         "docker_profile_id": "dk-py312-bookworm", "env_profile_id": "ep-312",
         "evidence_source": "synthetic", "evidence_strength": "SYNTHETIC",
         "needs_dynamic_validation": "TRUE", "notes": "shares closure with t-py312-a"},
        {"task_id": "t-py39", "target_commit": "c39", "parent_commit": "p39",
         "era": "py39", "python_version": "3.9", "install_route": "REQ_MAIN_PLUS_LOCK_DEV",
         "lock_type": "poetry", "lock_sha256": l2, "requirements_sha256": "req-39",
         "pyproject_sha256": "pp-39", "frozen_plan_id": "", "frozen_plan_sha256": "",
         "frozen_plan_pin_set_sha256": "", "known_e4_status": "ENV_OK",
         "known_environment_status": "INSTALL_OK", "dependency_profile_id": "cl-2",
         "native_profile_id": nat_b, "wheelhouse_profile_id": "wh-py39-linux-amd64",
         "docker_profile_id": "dk-py39-bullseye", "env_profile_id": "ep-39",
         "evidence_source": "synthetic", "evidence_strength": "SYNTHETIC",
         "needs_dynamic_validation": "TRUE", "notes": ""},
        {"task_id": "t-py38", "target_commit": "c38", "parent_commit": "p38",
         "era": "py38", "python_version": "3.8", "install_route": "REQ_MAIN_PLUS_LOCK_DEV",
         "lock_type": "poetry", "lock_sha256": l3, "requirements_sha256": "req-38",
         "pyproject_sha256": "pp-38", "frozen_plan_id": "", "frozen_plan_sha256": "",
         "frozen_plan_pin_set_sha256": "", "known_e4_status": "ENV_OK",
         "known_environment_status": "INSTALL_OK", "dependency_profile_id": "cl-3",
         "native_profile_id": nat_c, "wheelhouse_profile_id": "wh-py38-linux-amd64",
         "docker_profile_id": "dk-py38-bullseye", "env_profile_id": "ep-38",
         "evidence_source": "synthetic", "evidence_strength": "SYNTHETIC",
         "needs_dynamic_validation": "TRUE", "notes": ""},
    ]
    write_csv(os.path.join(manifests, "TASK_ENV_MATRIX.csv"), task_rows)

    lock_rows = [
        {"closure_id": "cl-1", "member_task_count": 2, "member_task_ids": "t-py312-a;t-py312-b",
         "era": "py312", "python_version": "3.12", "lock_kind": "uv", "lock_sha256": l1,
         "install_routes": "UV_EXPORT", "native_profiles": nat_a,
         "docker_profiles": "dk-py312-bookworm", "platform": "linux/amd64",
         "n_pins_parsed": 3, "frozen_plan_members": "", "dynamic_validation_needed": "TRUE",
         "evidence": "synthetic"},
        {"closure_id": "cl-2", "member_task_count": 1, "member_task_ids": "t-py39",
         "era": "py39", "python_version": "3.9", "lock_kind": "poetry", "lock_sha256": l2,
         "install_routes": "REQ_MAIN_PLUS_LOCK_DEV", "native_profiles": nat_b,
         "docker_profiles": "dk-py39-bullseye", "platform": "linux/amd64",
         "n_pins_parsed": 2, "frozen_plan_members": "", "dynamic_validation_needed": "TRUE",
         "evidence": "synthetic"},
        {"closure_id": "cl-3", "member_task_count": 1, "member_task_ids": "t-py38",
         "era": "py38", "python_version": "3.8", "lock_kind": "poetry", "lock_sha256": l3,
         "install_routes": "REQ_MAIN_PLUS_LOCK_DEV", "native_profiles": nat_c,
         "docker_profiles": "dk-py38-bullseye", "platform": "linux/amd64",
         "n_pins_parsed": 1, "frozen_plan_members": "", "dynamic_validation_needed": "TRUE",
         "evidence": "synthetic"},
    ]
    write_csv(os.path.join(manifests, "LOCK_CLOSURE_MATRIX.csv"), lock_rows)

    profile_rows = [
        {"profile_id": "ep-312", "member_task_count": 2, "member_task_ids": "t-py312-a;t-py312-b",
         "era": "py312", "python_version": "3.12", "install_route": "UV_EXPORT",
         "closure_ids": "cl-1", "n_closures": 1, "native_profile_id": nat_a,
         "native_packages": "libpq5;libssl3", "docker_profile_id": "dk-py312-bookworm",
         "candidate_docker_base": "python:3.12-bookworm", "wheelhouse_profile_ids": "wh-py312-linux-amd64",
         "e4_status_distribution": "ENV_OK:2", "dynamic_validation_needed": "TRUE", "evidence": "synthetic"},
        {"profile_id": "ep-39", "member_task_count": 1, "member_task_ids": "t-py39",
         "era": "py39", "python_version": "3.9", "install_route": "REQ_MAIN_PLUS_LOCK_DEV",
         "closure_ids": "cl-2", "n_closures": 1, "native_profile_id": nat_b,
         "native_packages": "libssl1.1", "docker_profile_id": "dk-py39-bullseye",
         "candidate_docker_base": "python:3.9-bullseye", "wheelhouse_profile_ids": "wh-py39-linux-amd64",
         "e4_status_distribution": "ENV_OK:1", "dynamic_validation_needed": "TRUE", "evidence": "synthetic"},
        {"profile_id": "ep-38", "member_task_count": 1, "member_task_ids": "t-py38",
         "era": "py38", "python_version": "3.8", "install_route": "REQ_MAIN_PLUS_LOCK_DEV",
         "closure_ids": "cl-3", "n_closures": 1, "native_profile_id": nat_c,
         "native_packages": "libssl1.1", "docker_profile_id": "dk-py38-bullseye",
         "candidate_docker_base": "python:3.8-bullseye", "wheelhouse_profile_ids": "wh-py38-linux-amd64",
         "e4_status_distribution": "ENV_OK:1", "dynamic_validation_needed": "TRUE", "evidence": "synthetic"},
    ]
    write_csv(os.path.join(manifests, "ENV_PROFILE_MATRIX.csv"), profile_rows)

    pkg_rows = [
        {"profile_id": "cl-1", "package_name": "cffi", "version": "1.0.0", "marker": "",
         "source_type": "uv.lock(registry)", "wheel_expected": "TRUE", "sdist_possible": "FALSE",
         "python_constraint": "", "platform_constraint": "linux/amd64", "hash_if_known": "",
         "evidence_file": "t-py312-a_uv.lock", "evidence_commit": "c312a", "status": "PROVEN_LOCKED"},
        {"profile_id": "cl-1", "package_name": "pywin32", "version": "311", "marker": "sys_platform == 'win32'",
         "source_type": "uv.lock(registry)", "wheel_expected": "TRUE", "sdist_possible": "FALSE",
         "python_constraint": "", "platform_constraint": "linux/amd64", "hash_if_known": "",
         "evidence_file": "t-py312-a_uv.lock", "evidence_commit": "c312a", "status": "PROVEN_LOCKED"},
        {"profile_id": "cl-1", "package_name": "cairocffi", "version": "1.0.0", "marker": "",
         "source_type": "uv.lock(registry)", "wheel_expected": "INFERRED", "sdist_possible": "TRUE",
         "python_constraint": "", "platform_constraint": "linux/amd64", "hash_if_known": "",
         "evidence_file": "t-py312-a_uv.lock", "evidence_commit": "c312a", "status": "PROVEN_LOCKED"},
        {"profile_id": "cl-2", "package_name": "lxml", "version": "4.9.4", "marker": "",
         "source_type": "poetry.lock", "wheel_expected": "TRUE", "sdist_possible": "FALSE",
         "python_constraint": "", "platform_constraint": "linux/amd64", "hash_if_known": "",
         "evidence_file": "t-py39_poetry.lock", "evidence_commit": "c39", "status": "PROVEN_LOCKED"},
        {"profile_id": "cl-2", "package_name": "cairocffi", "version": "1.0.0", "marker": "",
         "source_type": "poetry.lock", "wheel_expected": "INFERRED", "sdist_possible": "TRUE",
         "python_constraint": "", "platform_constraint": "linux/amd64", "hash_if_known": "",
         "evidence_file": "t-py39_poetry.lock", "evidence_commit": "c39", "status": "PROVEN_LOCKED"},
        {"profile_id": "cl-3", "package_name": "regex", "version": "2024.1.1", "marker": "",
         "source_type": "poetry.lock", "wheel_expected": "TRUE", "sdist_possible": "FALSE",
         "python_constraint": "", "platform_constraint": "linux/amd64", "hash_if_known": "",
         "evidence_file": "t-py38_poetry.lock", "evidence_commit": "c38", "status": "PROVEN_LOCKED"},
    ]
    write_csv(os.path.join(manifests, "PYTHON_DEPENDENCY_MATRIX.csv"), pkg_rows)

    native_rows = [
        {"native_profile_id": nat_a, "package_or_binary": "libpq5", "purpose": "SYSTEM_LIBRARY",
         "runtime_or_build": "runtime", "era": "py312", "evidence_source": "synthetic",
         "evidence_type": "CENSUS", "candidate_linux_package": "libpq5", "version_constraint_if_known": "",
         "required_by_python_package": "", "verified_static": "TRUE",
         "requires_dynamic_validation": "TRUE", "notes": "synthetic"},
        {"native_profile_id": nat_a, "package_or_binary": "libssl3", "purpose": "SYSTEM_LIBRARY",
         "runtime_or_build": "runtime", "era": "py312", "evidence_source": "synthetic",
         "evidence_type": "CENSUS", "candidate_linux_package": "libssl3", "version_constraint_if_known": "",
         "required_by_python_package": "", "verified_static": "TRUE",
         "requires_dynamic_validation": "TRUE", "notes": "synthetic"},
        {"native_profile_id": nat_b, "package_or_binary": "libssl1.1", "purpose": "SYSTEM_LIBRARY",
         "runtime_or_build": "runtime", "era": "py39", "evidence_source": "synthetic",
         "evidence_type": "CENSUS", "candidate_linux_package": "libssl1.1", "version_constraint_if_known": "",
         "required_by_python_package": "", "verified_static": "TRUE",
         "requires_dynamic_validation": "TRUE", "notes": "synthetic"},
        {"native_profile_id": nat_c, "package_or_binary": "libssl1.1", "purpose": "SYSTEM_LIBRARY",
         "runtime_or_build": "runtime", "era": "py38", "evidence_source": "synthetic",
         "evidence_type": "CENSUS", "candidate_linux_package": "libssl1.1", "version_constraint_if_known": "",
         "required_by_python_package": "", "verified_static": "TRUE",
         "requires_dynamic_validation": "TRUE", "notes": "synthetic"},
    ]
    write_csv(os.path.join(manifests, "NATIVE_DEPENDENCY_MATRIX.csv"), native_rows)

    marker = {
        "artifact": "MARKER_FILTER_AUDIT",
        "summary": {"EFFECTIVE_LINUX_DEPENDENCY": 1, "MARKER_EXCLUDED_ON_LINUX": 1, "AMBIGUOUS": 1},
        "packages": {
            "cffi": {"classification": "EFFECTIVE_LINUX_DEPENDENCY", "phase_b_action": "include"},
            "pywin32": {"classification": "MARKER_EXCLUDED_ON_LINUX", "phase_b_action": "EXCLUDE"},
            "cairocffi": {"classification": "AMBIGUOUS", "phase_b_action": "verify"},
            "lxml": {"classification": "EFFECTIVE_LINUX_DEPENDENCY", "phase_b_action": "include"},
            "regex": {"classification": "EFFECTIVE_LINUX_DEPENDENCY", "phase_b_action": "include"},
        },
    }
    write_json(os.path.join(manifests, "MARKER_FILTER_AUDIT.json"), marker)

    # wheelhouse fixture
    make_wheel(os.path.join(wheelhouse, "py312"), "cffi-1.0.0-cp312-cp312-manylinux_2_17_x86_64.whl",
               "cffi-content-linux-312")
    make_wheel(os.path.join(wheelhouse, "py312"), "cairocffi-1.0.0.tar.gz", "cairocffi-sdist-312")
    make_wheel(os.path.join(wheelhouse, "py39"), "lxml-4.9.4-cp39-cp39-manylinux_2_17_x86_64.whl",
               "lxml-content-linux-39")
    make_wheel(os.path.join(wheelhouse, "py39"), "cairocffi-1.0.0.tar.gz", "cairocffi-sdist-39")
    make_wheel(os.path.join(wheelhouse, "py38"), "regex-2024.1.1-cp38-cp38-manylinux_2_17_x86_64.whl",
               "regex-content-linux-38")

    return {
        "root": root, "manifests": manifests, "receipts": receipts, "wheelhouse": wheelhouse,
        "n_tasks": len(task_rows), "n_closures": 3, "shared_closure_task_ids": ["t-py312-a", "t-py312-b"],
    }
