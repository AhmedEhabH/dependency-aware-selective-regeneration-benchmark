#!/usr/bin/env python3
"""M17 Environment Canon - deterministic static verification (Phase A + B).

Checks the generated manifests for:
- population conservation / lineage;
- duplicate task IDs absent;
- every task has exactly one env-profile mapping;
- every profile traceable to evidence columns;
- all CSV/JSON parse;
- deterministic grouping (closure ids stable under re-run);
- no unknown lock / no empty profile.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys

STORE = os.path.abspath(os.environ.get("WP2_ENV_STORE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wp2_env_store")))
MANIFESTS = os.path.join(STORE, "manifests")


def load_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def load_json(path):
    if not os.path.exists(path):
        return None
    return json.load(open(path, encoding="utf-8"))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest-dir", default=MANIFESTS)
    args = ap.parse_args()

    task = load_csv(os.path.join(args.manifest_dir, "TASK_ENV_MATRIX.csv"))
    profiles = load_csv(os.path.join(args.manifest_dir, "ENV_PROFILE_MATRIX.csv"))
    closures = load_csv(os.path.join(args.manifest_dir, "LOCK_CLOSURE_MATRIX.csv"))
    pkg = load_csv(os.path.join(args.manifest_dir, "PYTHON_DEPENDENCY_MATRIX.csv"))
    native = load_csv(os.path.join(args.manifest_dir, "NATIVE_DEPENDENCY_MATRIX.csv"))
    wheelhouse = load_csv(os.path.join(args.manifest_dir, "WHEELHOUSE_PLAN.csv"))
    images = load_csv(os.path.join(args.manifest_dir, "DOCKER_IMAGE_PLAN.csv"))
    summary = load_json(os.path.join(args.manifest_dir, "PHASE_A_SUMMARY.json"))
    gate = load_json(os.path.join(args.manifest_dir, "ENV_CANON_GATE.json"))
    docker_manifest = load_json(os.path.join(args.manifest_dir, "DOCKER_PROFILE_MANIFEST.json"))

    ok = True
    problems = []

    def check(name, cond, detail=""):
        nonlocal ok
        if not cond:
            ok = False
            problems.append((name, detail))

    # 1. all artifacts parse (already loaded => parse ok)
    check("all_csv_json_parse", task and profiles and closures and pkg and native
          and wheelhouse and images and summary and gate and docker_manifest)

    # 2. population count and no duplicate task ids
    ids = [r["task_id"] for r in task]
    check("task_count_219", len(ids) == 219, f"n={len(ids)}")
    check("no_duplicate_task_ids", len(set(ids)) == len(ids))

    # 3. lineage conservation from summary
    pop = summary.get("population", {})
    check("conservation_pass", pop.get("conservation_pass") is True, str(pop))

    # 4. every task has exactly one env profile, referenced in ENV_PROFILE_MATRIX
    prof_ids = {p["profile_id"] for p in profiles}
    for r in task:
        if r.get("env_profile_id") not in prof_ids:
            check("every_task_one_profile", False, r["task_id"])

    # 5. closure/profile coverage conservation
    all_closure_ids = {c["closure_id"] for c in closures}
    for r in task:
        if r.get("dependency_profile_id") not in all_closure_ids:
            check("every_task_one_closure", False, r["task_id"])
    closure_member_tasks = set()
    for c in closures:
        for tid in c["member_task_ids"].split(";"):
            closure_member_tasks.add(tid)
    check("closure_membership_conserved", closure_member_tasks == set(ids))

    # 6. profile membership sums to 219 with no overlap
    prof_members = {}
    for p in profiles:
        for tid in p["member_task_ids"].split(";"):
            prof_members.setdefault(tid, []).append(p["profile_id"])
    check("profile_membership_no_overlap",
          all(len(v) == 1 for v in prof_members.values()),
          str([k for k, v in prof_members.items() if len(v) != 1]))
    check("profile_membership_covers_219", set(prof_members) == set(ids))

    # 7. every profile traceable to evidence (evidence column non-empty)
    check("profiles_traceable_to_evidence",
          all(p.get("evidence", "").strip() for p in profiles))

    # 8. deterministic grouping: closure ids deterministic given same inputs
    #    (re-run of generator must produce identical lock_sha column)
    if os.path.exists(os.path.join(args.manifest_dir, "TASK_ENV_MATRIX.sha256")):
        with open(os.path.join(args.manifest_dir, "TASK_ENV_MATRIX.sha256"), encoding="utf-8") as fh:
            h_old = fh.read().strip()
        h_new = sha256_file(os.path.join(args.manifest_dir, "TASK_ENV_MATRIX.csv"))
        check("deterministic_rerun_byte_identical", h_old == h_new, f"{h_old} vs {h_new}")

    # 9. no UNKNOWN lock / closure in TASK matrix
    check("no_unknown_locks", all(r.get("lock_sha256", "").strip() for r in task))

    # 10. gate phase_a state is correctly not-ready
    pa = gate.get("phase_a", {})
    check("phase_a_ready_false", pa.get("ENV_CANON_READY") is False,
          f"phase_a={pa.get('ENV_CANON_READY')}")

    print("VERIFY RESULT:", "PASS" if ok else "FAIL")
    if not ok:
        for name, detail in problems:
            print(f"  FAIL: {name} :: {detail}")
        return 1
    print(f"tasks={len(ids)} profiles={len(profiles)} closures={len(closures)} "
          f"pkg_rows={len(pkg)} native_rows={len(native)} wheelhouse={len(wheelhouse)} images={len(images)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
