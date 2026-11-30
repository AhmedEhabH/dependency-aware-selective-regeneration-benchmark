import json,pathlib
from types import SimpleNamespace
from swebench.harness.grading import get_eval_report
IID='django__django-13658'
rows=json.loads(pathlib.Path('/private/EVAL_ROWS.json').read_text(encoding='utf-8-sig'))
r=next(r for r in rows if r['instance_id']==IID)
spec=SimpleNamespace(instance_id=IID,repo=r['repo'],version=r['version'],FAIL_TO_PASS=json.loads(r['FAIL_TO_PASS']),PASS_TO_PASS=json.loads(r['PASS_TO_PASS']))
assert len(spec.FAIL_TO_PASS)==1 and len(spec.PASS_TO_PASS)==181
out={}
for mode in ('PARENT','REFERENCE','BM25','RMCSS'):
    s=pathlib.Path('/logs',mode+'.log').read_text(encoding='utf-8-sig',errors='replace')
    assert 'V13_PARENT_VERIFIED' in s and 'V13_EVAL_SCRIPT_COMPLETE' in s
    assert '>>>>> Start Test Output' in s and '>>>>> End Test Output' in s
    assert all(x not in s for x in ('>>>>> Patch Apply Failed','>>>>> Tests Timed Out','>>>>> Tests Errored','V13_INFRA_ERROR:'))
    p=pathlib.Path('/tmp',mode+'.log');p.write_text(s,encoding='utf8')
    rep=get_eval_report(spec,{'instance_id':IID,'model_name_or_path':mode,'model_patch':'x'},str(p),include_tests_status=True)[IID]
    st=rep['tests_status']; assert st
    counts={}
    for kind,total in [('FAIL_TO_PASS',1),('PASS_TO_PASS',181)]:
        success=st[kind]['success'];failure=st[kind]['failure'];expected=getattr(spec,kind)
        assert len(success)+len(failure)==total and set(success).isdisjoint(failure) and set(success+failure)==set(expected)
        counts[kind]=len(success)
    out[mode]={'f2p_pass':counts['FAIL_TO_PASS'],'f2p_total':1,'p2p_pass':counts['PASS_TO_PASS'],'p2p_total':181,'resolved':bool(rep['resolved'])}
print(json.dumps(out,sort_keys=True))
