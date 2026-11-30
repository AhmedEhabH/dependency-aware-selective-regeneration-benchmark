#!/usr/bin/env python3
"""Offline, official-logic grading of a SHADOW (posthoc-recovered) patch on a single task.
Runs --network none inside the pinned lane container. Uses swebench.harness.grading.get_eval_report
with a lightweight spec built from the saved evaluator-only rows (no GitHub fetch)."""
import json, sys
from types import SimpleNamespace
from swebench.harness.grading import get_eval_report
import swebench.harness.constants as C

IID = "django__django-11119"
rows_src = "/priv/evalonly/EVAL_ROWS.json"
log_path = "/work/logs/SHADOW_POSTHOC/django__django-11119.log"

by = {r["instance_id"]: r for r in json.load(open(rows_src))}
r0 = by[IID]
spec = SimpleNamespace(instance_id=IID, repo=r0["repo"], version=r0["version"],
                       FAIL_TO_PASS=json.loads(r0["FAIL_TO_PASS"]),
                       PASS_TO_PASS=json.loads(r0["PASS_TO_PASS"]))
content = open(log_path, encoding="utf-8-sig", errors="replace").read().replace("\r\n", "\n")
if C.APPLY_PATCH_FAIL in content:
    print("VERDICT=APPLY_FAILED"); sys.exit(0)
rep = get_eval_report(spec, {"instance_id": IID, "model_name_or_path": "SHADOW_POSTHOC", "model_patch": "x"},
                      log_path, include_tests_status=True)[IID]
st = rep.get("tests_status")
if not st:
    print("VERDICT=ENV_ERROR"); sys.exit(0)
f2p = st["FAIL_TO_PASS"]; p2p = st["PASS_TO_PASS"]
print("SHADOW_F2P=%d/%d" % (len(f2p["success"]), len(spec.FAIL_TO_PASS)))
print("SHADOW_P2P=%d/%d" % (len(p2p["success"]), len(spec.PASS_TO_PASS)))
print("SHADOW_RESOLVED=%s" % rep["resolved"])
print("VERDICT=%s" % ("RESOLVED" if rep["resolved"] else "UNRESOLVED"))
print("SHADOW_F2P_PASS_LIST=%s" % json.dumps(f2p["success"]))