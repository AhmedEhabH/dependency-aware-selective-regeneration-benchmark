"""Archived log grading; original V22/V23 gates, diagnostic extra marker chronology."""
import json,pathlib,sys
from types import SimpleNamespace
P=pathlib.Path
ORIGINAL=("V13_PARENT_VERIFIED","V13_EVAL_SCRIPT_COMPLETE",">>>>> Start Test Output",">>>>> End Test Output")
ORDER=("V13_PARENT_VERIFIED","V13_PATCH_STAGE_COMPLETE","V13_EVAL_SCRIPT_STARTED",">>>>> Start Test Output",">>>>> End Test Output","V13_EVAL_SCRIPT_COMPLETE")
FORBIDDEN=(">>>>> Patch Apply Failed",">>>>> Tests Timed Out",">>>>> Tests Errored","V13_INFRA_ERROR:")
class GradeError(Exception):pass

def require(ok,code):
 if not ok:raise GradeError(code)

def markers(s):
 present=[x in s for x in ORDER];positions=[s.index(x) if x in s else None for x in ORDER]
 return dict(original_gate=all(x in s for x in ORIGINAL) and not any(x in s for x in FORBIDDEN),missing_original=[x for x in ORIGINAL if x not in s],forbidden_present=[x for x in FORBIDDEN if x in s],extra_missing=[x for x,yes in zip(ORDER,present) if not yes],v24_strict_order_pass=all(present) and positions==sorted(positions))

def grade(spec,log,grader,mode):
 q=grader(spec,{'instance_id':spec.instance_id,'model_name_or_path':mode,'model_patch':'x'},str(log),include_tests_status=True)[spec.instance_id];counts={}
 for name in ('FAIL_TO_PASS','PASS_TO_PASS'):
  t=q['tests_status'][name];expected=getattr(spec,name);passed=t['success'];failed=t['failure']
  require(len(passed)+len(failed)==len(expected) and set(passed).isdisjoint(failed) and set(passed+failed)==set(expected),'NODE_IDENTITY_'+name)
  counts[name]=(len(passed),len(expected))
 g=dict(f2p_pass=counts['FAIL_TO_PASS'][0],f2p_total=counts['FAIL_TO_PASS'][1],p2p_pass=counts['PASS_TO_PASS'][0],p2p_total=counts['PASS_TO_PASS'][1],resolved=bool(q['resolved']))
 require(g['resolved']==(g['f2p_pass']==g['f2p_total'] and g['p2p_pass']==g['p2p_total']),'RESOLUTION_CONTRACT');return g

def main():
 out=dict(grades={},marker_checks={},errors={});stage='IMPORT_GRADER'
 try:
  from swebench.harness.grading import get_eval_report
  stage='ROW_AND_PLAN';r=json.loads(P('/eval/row.json').read_bytes());spec=SimpleNamespace(instance_id=r['instance_id'],repo=r['repo'],version=r['version'],FAIL_TO_PASS=json.loads(r['FAIL_TO_PASS']),PASS_TO_PASS=json.loads(r['PASS_TO_PASS']));plan=json.loads(P('/audit/GRADE_PLAN.json').read_bytes());require(len(plan)==len(set(plan)) and set(plan)<= {'PARENT','REFERENCE','BM25_QWEN','BM25_CLAUDE','RMCSS_QWEN','RMCSS_CLAUDE','GOLD_QWEN','GOLD_CLAUDE'},'PLAN_SLOTS')
  for k in plan:
   try:
    log=P('/logs')/(k+'.log');s=log.read_text(encoding='utf8',errors='replace');m=markers(s);out['marker_checks'][k]=m;require(m['original_gate'],'ORIGINAL_MARKER_GATE');out['grades'][k]=grade(spec,log,get_eval_report,k if k in ('PARENT','REFERENCE') else 'REPAIR')
   except Exception as e:out['errors'][k]=str(e) if isinstance(e,GradeError) else type(e).__name__
 except Exception as e:out['errors'][stage]=str(e) if isinstance(e,GradeError) else type(e).__name__
 print(json.dumps(out,sort_keys=True));return 1 if out['errors'] else 0
if __name__=='__main__':sys.exit(main())
