"""Recompute official SWE-bench node outcomes from archived logs, not from old summaries."""
import json,pathlib
from types import SimpleNamespace
from swebench.harness.grading import get_eval_report
p=pathlib.Path
r=json.loads(p('/eval/row.json').read_bytes()); iid=r['instance_id']
spec=SimpleNamespace(instance_id=iid,repo=r['repo'],version=r['version'],FAIL_TO_PASS=json.loads(r['FAIL_TO_PASS']),PASS_TO_PASS=json.loads(r['PASS_TO_PASS']))
plan=json.loads(p('/audit/GRADE_PLAN.json').read_bytes());results={}
for k in plan:
 log=p('/logs')/(k+'.log');s=log.read_text(encoding='utf8',errors='replace')
 markers=['V13_PARENT_VERIFIED','V13_PATCH_STAGE_COMPLETE','V13_EVAL_SCRIPT_STARTED','>>>>> Start Test Output','>>>>> End Test Output','V13_EVAL_SCRIPT_COMPLETE']
 assert all(x in s for x in markers) and [s.index(x) for x in markers]==sorted(s.index(x) for x in markers),k
 assert all(x not in s for x in ('>>>>> Patch Apply Failed','>>>>> Tests Timed Out','>>>>> Tests Errored','V13_INFRA_ERROR:')),k
 q=get_eval_report(spec,{'instance_id':iid,'model_name_or_path':'REPAIR','model_patch':'x'},str(log),include_tests_status=True)[iid];counts={}
 for name in ('FAIL_TO_PASS','PASS_TO_PASS'):
  t=q['tests_status'][name];expected=getattr(spec,name);passed=t['success'];failed=t['failure']
  assert len(passed)+len(failed)==len(expected) and set(passed).isdisjoint(failed) and set(passed+failed)==set(expected),k
  counts[name]=(len(passed),len(expected))
 g=dict(f2p_pass=counts['FAIL_TO_PASS'][0],f2p_total=counts['FAIL_TO_PASS'][1],p2p_pass=counts['PASS_TO_PASS'][0],p2p_total=counts['PASS_TO_PASS'][1],resolved=bool(q['resolved']))
 assert g['resolved']==(g['f2p_pass']==g['f2p_total'] and g['p2p_pass']==g['p2p_total']),k
 results[k]=g
print(json.dumps(results,sort_keys=True))
