from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent.parent.parent / "scripts"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


synth = _load("env_canon_phase_b_synthetic")
wh = _load("env_canon_phase_b_wheelhouse")
hsh = _load("env_canon_phase_b_hash")
nat = _load("env_canon_phase_b_native")
smk = _load("env_canon_phase_b_smoke")
off = _load("env_canon_phase_b_offline")
rec = _load("env_canon_receipts")


@pytest.fixture()
def fx(tmp_path):
    return synth.build_synthetic_fixture(str(tmp_path / "fixture"))


def _csv(manifests, name):
    import csv
    with open(os.path.join(manifests, name), encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _write_receipt(fx, name, status, failure_reason="", **extra):
    base = rec.make_receipt_base(
        artifact=name, manifest_dir=fx["manifests"], status=status,
        failure_reason=failure_reason,
        source_tool_versions={"synthetic": "1.0"},
        network_policy={"policy": "OFFLINE"},
        resource_summary={"synthetic": True},
        extra=extra,
    )
    rec.write_receipt(fx["receipts"], name, base)


def _run_happy_path(fx):
    manifests, receipts, wheelhouse = fx["manifests"], fx["receipts"], fx["wheelhouse"]

    marker = __import__("json").load(open(os.path.join(manifests, "MARKER_FILTER_AUDIT.json"), encoding="utf-8"))
    plan = wh.build_plan(manifests, marker)
    assert plan["marker_excluded_skipped"] == ["pywin32"]
    _write_receipt(fx, "RECEIPT_WHEELHOUSE", "PLANNED_ONLY",
                   n_closures_planned=3, n_closures_complete=0,
                   wheelhouse_profile_ids=["wh-py312-linux-amd64", "wh-py39-linux-amd64", "wh-py38-linux-amd64"],
                   packages_requested=5, packages_downloaded=0,
                   marker_excluded_skipped=["pywin32"], wheelhouse_dirs=[], hashes_manifest_path="")

    scan = hsh.scan_dir(os.path.join(wheelhouse, "py312"))
    assert scan["unexpected_hash_artifacts"] == []

    native_plan = nat.build_native_check_plan(_csv(manifests, "NATIVE_DEPENDENCY_MATRIX.csv"))
    avail = set()
    for p in native_plan["profiles"].values():
        avail.update(p["executables"])
        avail.update(p["libraries"])
    outcome = nat.run_native_checks(native_plan, synth.MockCommandRunner(available=avail))
    assert outcome["all_native_profiles_validated"] is True
    _write_receipt(fx, "RECEIPT_NATIVE", "PASS",
                   native_profiles=outcome["results"],
                   all_native_profiles_validated=True,
                   checked_executables=[], checked_shared_libraries=[])

    task_rows = _csv(manifests, "TASK_ENV_MATRIX.csv")
    vu = smk.compute_validation_units(task_rows)
    assert len(vu["units"]) == 3  # t-py312-a and t-py312-b share one unit
    matrix_path = smk.write_unit_matrix(vu["units"], manifests)
    assert os.path.exists(matrix_path)
    _write_receipt(fx, "RECEIPT_SMOKE", "PASS",
                   n_validation_units=len(vu["units"]),
                   validation_units={u["unit_id"]: {"smoke_pass": True} for u in vu["units"]},
                   all_units_pass=True, task_to_unit_mapping_count=len(task_rows),
                   unit_matrix_path="VALIDATION_UNIT_MATRIX.csv")

    required = off.required_artifacts_per_era(manifests, marker)
    present = off.check_wheels_present(wheelhouse, required)
    assert present["all_present"] is True

    unmapped = off.check_task_unit_mapping(task_rows, _csv(manifests, "VALIDATION_UNIT_MATRIX.csv"))
    assert unmapped == []

    probe = off.mock_probe("NETWORK_UNAVAILABLE")
    assert probe["status"] == "NETWORK_UNAVAILABLE"
    _write_receipt(fx, "RECEIPT_OFFLINE", "PASS",
                   n_tasks=len(task_rows),
                   task_results={r["task_id"]: {"pass": True} for r in task_rows},
                   all_offline_installs_pass=True, no_network_bytes=True, network_guard=probe)
    return fx


def test_happy_path_p2p(fx):
    fx = _run_happy_path(fx)
    gate = synth.run_synthetic_gate(fx, expected_population=4)
    assert gate["ENV_CANON_READY"] is True, gate["failed"]
    assert gate["checks"]["task_unit_mapping_complete"] is True
    assert gate["checks"]["network_disabled"] is True


@pytest.mark.skipif(not os.environ.get("WP2_ENV_STORE"), reason="Requires external TASK_ENV_MATRIX.csv")
def test_dedup_ratio_from_frozen_evidence():
    task_rows = _csv(os.path.join(os.environ["WP2_ENV_STORE"], "manifests"), "TASK_ENV_MATRIX.csv")
    vu = smk.compute_validation_units(task_rows)
    assert len(task_rows) == 219
    assert 1 <= len(vu["units"]) <= 219
    mapping = {t: u for u in vu["units"] for t in u["member_task_ids"].split(";")}
    assert set(mapping) == {r["task_id"] for r in task_rows}
    assert len({u["unit_id"] for u in vu["units"]}) == len(vu["units"])


def test_f2p_missing_wheel(fx):
    os.remove(os.path.join(fx["wheelhouse"], "py312", "cffi-1.0.0-cp312-cp312-manylinux_2_17_x86_64.whl"))
    marker = __import__("json").load(open(os.path.join(fx["manifests"], "MARKER_FILTER_AUDIT.json"), encoding="utf-8"))
    required = off.required_artifacts_per_era(fx["manifests"], marker)
    present = off.check_wheels_present(fx["wheelhouse"], required)
    assert present["all_present"] is False
    assert any("cffi" in str(v) for v in present["missing"].values())


def test_f2p_bad_sha(fx):
    scan = hsh.scan_dir(os.path.join(fx["wheelhouse"], "py312"))
    hashes = {a["filename"]: a["sha256"] for a in scan["artifacts"]}
    corrupt = os.path.join(fx["wheelhouse"], "py312", "cffi-1.0.0-cp312-cp312-manylinux_2_17_x86_64.whl")
    with open(corrupt, "a", encoding="utf-8") as fh:
        fh.write("corrupt")
    scan2 = hsh.scan_dir(os.path.join(fx["wheelhouse"], "py312"))
    mismatches = hsh.verify_against_hashes(scan2["artifacts"], hashes)
    assert len(mismatches) >= 1
    assert mismatches[0]["problem"] == "unexpected_hash"


def test_f2p_network_reachable(fx):
    fx = _run_happy_path(fx)
    probe = off.mock_probe("NETWORK_REACHABLE")
    assert probe["status"] == "NETWORK_REACHABLE"
    assert off.mock_probe("NETWORK_UNAVAILABLE")["status"] != "NETWORK_REACHABLE"
    # a reachable probe must fail the offline contract
    gate = synth.run_synthetic_gate(fx, expected_population=4)
    # override offline receipt no_network_bytes to False to emulate failure state
    import json
    p = os.path.join(fx["receipts"], "RECEIPT_OFFLINE.json")
    data = json.load(open(p, encoding="utf-8"))
    data["no_network_bytes"] = False
    data["network_guard"]["status"] = "NETWORK_REACHABLE"
    json.dump(data, open(p, "w", encoding="utf-8"))
    gate2 = synth.run_synthetic_gate(fx, expected_population=4)
    assert gate2["checks"]["network_disabled"] is False
    assert gate2["ENV_CANON_READY"] is False


def test_f2p_unknown_profile(fx):
    fx = _run_happy_path(fx)
    import csv
    p = os.path.join(fx["manifests"], "TASK_ENV_MATRIX.csv")
    rows = list(csv.DictReader(open(p, encoding="utf-8", newline="")))
    rows[0]["env_profile_id"] = "ep-UNKNOWN"
    with open(p, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    gate = synth.run_synthetic_gate(fx, expected_population=4)
    assert gate["checks"]["no_unknown_profile"] is False
    assert gate["ENV_CANON_READY"] is False


def test_f2p_unmapped_task(fx):
    fx = _run_happy_path(fx)
    task_rows = _csv(fx["manifests"], "TASK_ENV_MATRIX.csv")
    unit_rows = [u for u in _csv(fx["manifests"], "VALIDATION_UNIT_MATRIX.csv")
                 if u["unit_id"] != _unit_of(unit_rows_all(fx), "t-py39")]
    unmapped = off.check_task_unit_mapping(task_rows, unit_rows)
    assert "t-py39" in unmapped


def _unit_of(units, tid):
    for u in units:
        if tid in u["member_task_ids"].split(";"):
            return u["unit_id"]
    return ""


def unit_rows_all(fx):
    return _csv(fx["manifests"], "VALIDATION_UNIT_MATRIX.csv")


def test_f2p_native_missing_so(fx):
    native_plan = nat.build_native_check_plan(_csv(fx["manifests"], "NATIVE_DEPENDENCY_MATRIX.csv"))
    avail = set()
    for p in native_plan["profiles"].values():
        avail.update(p["executables"])
    # deliberately omit all shared libraries
    outcome = nat.run_native_checks(native_plan, synth.MockCommandRunner(available=avail))
    assert outcome["all_native_profiles_validated"] is False
    assert any(not c["pass"] for p in outcome["results"].values() for c in p["checks"])


def test_f2p_population_mismatch(fx):
    fx = _run_happy_path(fx)
    gate = synth.run_synthetic_gate(fx, expected_population=5)
    assert gate["checks"]["complete_population_mapping"] is False
    assert gate["ENV_CANON_READY"] is False
