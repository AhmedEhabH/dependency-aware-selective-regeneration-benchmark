"""Evaluator-only historical log regrading. Never used by a generator."""
import json,sys,pathlib
from types import SimpleNamespace
from swebench.harness.grading import get_eval_report
import swebench.harness.constants as C
IID='django__django-13658'
row=next(r for r in json.loads(pathlib.Path('/private/EVAL_ROWS.json').read_text()) if r['instance_id']==IID)
spec=SimpleNamespace(instance_id=IID,repo=row['repo'],version=row['version'],FAIL_TO_PASS=json.loads(row['FAIL_TO_PASS']),PASS_TO_PASS=json.loads(row['PASS_TO_PASS']))
res={}
for mode in ('PARENT','GOLD','C-BM25'):
    p=pathlib.Path('/logs')/mode/(IID+'.log')
    if not p.is_file():res[mode]={'status':'MISSING_LOG'};continue
    content=p.read_text(encoding='utf-8-sig',errors='replace').replace('\r\n','\n')
    if any(s in content for s in (C.APPLY_PATCH_FAIL,'>>>>> Tests Timed Out')):
        res[mode]={'status':'REVIEW_LOG_MARKER'};continue
    tmp=pathlib.Path('/tmp')/(mode+'.log');tmp.write_text(content,encoding='utf8')
    rep=get_eval_report(spec,{'instance_id':IID,'model_name_or_path':mode,'model_patch':'x'},str(tmp),include_tests_status=True)[IID]
    st=rep.get('tests_status')
    if not st:res[mode]={'status':'ENV_ERROR'};continue
    f,p2=len(st['FAIL_TO_PASS']['success']),len(st['PASS_TO_PASS']['success'])
    res[mode]={'status':'GRADED_HISTORICAL_LOG','f2p_pass':f,'f2p_total':len(spec.FAIL_TO_PASS),'p2p_pass':p2,'p2p_total':len(spec.PASS_TO_PASS),'resolved':bool(rep['resolved']),'tests_errored_marker':('>>>>> Tests Errored' in content)}
print(json.dumps(res,sort_keys=True))
