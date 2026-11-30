import json,pathlib
from types import SimpleNamespace
from swebench.harness.grading import get_eval_report
p=pathlib.Path
r=json.loads(p('/eval/row.json').read_bytes()); iid=r['instance_id']
spec=SimpleNamespace(instance_id=iid,repo=r['repo'],version=r['version'],FAIL_TO_PASS=json.loads(r['FAIL_TO_PASS']),PASS_TO_PASS=json.loads(r['PASS_TO_PASS']))
log=p('/logs/REPAIR.log');s=log.read_text(encoding='utf8',errors='replace')
assert all(x in s for x in ('V13_PARENT_VERIFIED','V13_EVAL_SCRIPT_COMPLETE','>>>>> Start Test Output','>>>>> End Test Output'))
assert all(x not in s for x in ('>>>>> Patch Apply Failed','>>>>> Tests Timed Out','>>>>> Tests Errored','V13_INFRA_ERROR:'))
q=get_eval_report(spec,{'instance_id':iid,'model_name_or_path':'REPAIR','model_patch':'x'},str(log),include_tests_status=True)[iid]
counts={}
for name in ('FAIL_TO_PASS','PASS_TO_PASS'):
 t=q['tests_status'][name];expected=getattr(spec,name);passed=t['success'];failed=t['failure']
 assert len(passed)+len(failed)==len(expected) and set(passed).isdisjoint(failed) and set(passed+failed)==set(expected)
 counts[name]=(len(passed),len(expected))
print(json.dumps(dict(f2p_pass=counts['FAIL_TO_PASS'][0],f2p_total=counts['FAIL_TO_PASS'][1],p2p_pass=counts['PASS_TO_PASS'][0],p2p_total=counts['PASS_TO_PASS'][1],resolved=bool(q['resolved'])),sort_keys=True))
