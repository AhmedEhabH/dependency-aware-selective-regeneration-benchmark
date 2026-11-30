import json,pathlib
from types import SimpleNamespace
from swebench.harness.grading import get_eval_report
import swebench.harness.constants as C
IID='django__django-13658'
rows=json.loads(pathlib.Path('/private/EVAL_ROWS.json').read_text(encoding='utf-8-sig')); r=next(r for r in rows if r['instance_id']==IID)
spec=SimpleNamespace(instance_id=IID,repo=r['repo'],version=r['version'],FAIL_TO_PASS=json.loads(r['FAIL_TO_PASS']),PASS_TO_PASS=json.loads(r['PASS_TO_PASS']))
assert len(spec.FAIL_TO_PASS)==1 and len(spec.PASS_TO_PASS)==181
p=pathlib.Path('/logs/RMCSS.log');s=p.read_text(encoding='utf-8-sig',errors='replace');out={}
if C.APPLY_PATCH_FAIL in s:out={'status':'APPLY_FAILED'}
elif any(x in s for x in ('>>>>> Tests Timed Out','>>>>> Tests Errored','V12_INFRA_ERROR')):out={'status':'EVALUATOR_ERROR_REVIEW'}
else:
    p2=pathlib.Path('/tmp/rmcss.log');p2.write_text(s,encoding='utf8');rep=get_eval_report(spec,{'instance_id':IID,'model_name_or_path':'RMCSS','model_patch':'x'},str(p2),include_tests_status=True)[IID];st=rep.get('tests_status')
    if st:out={'status':'GRADED','f2p_pass':len(st['FAIL_TO_PASS']['success']),'f2p_total':1,'p2p_pass':len(st['PASS_TO_PASS']['success']),'p2p_total':181,'resolved':bool(rep['resolved'])}
    else:out={'status':'ENV_ERROR'}
print(json.dumps(out))
