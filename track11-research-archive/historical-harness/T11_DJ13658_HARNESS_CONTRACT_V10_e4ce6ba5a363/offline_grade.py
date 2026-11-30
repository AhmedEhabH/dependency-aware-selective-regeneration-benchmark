#!/usr/bin/env python3
"""Offline official-logic grading of one mode on django__django-11119. argv[1]=MODE (log dir under /work/logs)."""
import json, sys
from types import SimpleNamespace
from swebench.harness.grading import get_eval_report
import swebench.harness.constants as C
IID = "django__django-11119"
MODE = sys.argv[1] if len(sys.argv) > 1 else "SENSITIVITY_RETRY"
by = {r["instance_id"]: r for r in json.load(open("/priv/evalonly/EVAL_ROWS.json"))}
r0 = by[IID]
spec = SimpleNamespace(instance_id=IID, repo=r0["repo"], version=r0["version"],
                       FAIL_TO_PASS=json.loads(r0["FAIL_TO_PASS"]),
                       PASS_TO_PASS=json.loads(r0["PASS_TO_PASS"]))
log_path = "/work/logs/%s/%s.log" % (MODE, IID)
content = open(log_path, encoding="utf-8-sig", errors="replace").read().replace("\r\n", "\n")
if C.APPLY_PATCH_FAIL in content:
    print("VERDICT=APPLY_FAILED"); sys.exit(0)
rep = get_eval_report(spec, {"instance_id": IID, "model_name_or_path": MODE, "model_patch": "x"},
                      log_path, include_tests_status=True)[IID]
st = rep.get("tests_status")
if not st:
    print("VERDICT=ENV_ERROR"); sys.exit(0)
print("F2P=%d/%d" % (len(st["FAIL_TO_PASS"]["success"]), len(spec.FAIL_TO_PASS)))
print("P2P=%d/%d" % (len(st["PASS_TO_PASS"]["success"]), len(spec.PASS_TO_PASS)))
print("RESOLVED=%s" % rep["resolved"])
print("VERDICT=%s" % ("RESOLVED" if rep["resolved"] else "UNRESOLVED"))