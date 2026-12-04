"""V52: report and local-checkpoint verification, no model calls or behavioral runs."""
import argparse, hashlib, json, os, pathlib, re, sys, zipfile
P=pathlib.Path; H=P(__file__).resolve().parent
PIN51='2206c1472ee8154193c6b42de6bd3ad8d0fccf2f85c27a232f6b7d1f12adfa0c'
PIN502='9c08c04b3c426a4eb7c7b03aa00aebd91693b365feb3aea9c2dfb2399174f8c8'
MAN51='9a8d89c24b14a7ef4ad1dea67e81144776932a0f6b97e1e8cd99ef850bbb69e5'
AUTH='AUTHORIZE_V52_19_EXPLORATORY_TASKS_FREEZE_DESIGN_NO_PAID_CALLS'
def need(b,s):
 if not b:raise RuntimeError('STOP_'+s)
def hf(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p,h):
 need(hf(p)==h,'SOURCE_HASH')
 with zipfile.ZipFile(p) as z:
  need(z.namelist()==['REPORT.json'] and z.testzip() is None,'ZIP');return json.loads(z.read('REPORT.json'))
def qualified(g):
 need(set(g)=={'PARENT','REFERENCE'},'GRADE_KEYS');a,b=g['PARENT'],g['REFERENCE']
 for k in ('f2p','p2p'):
  n=a[k+'_total'];need(type(n) is int and n>0 and b[k+'_total']==n,'TOTALS')
  for x in (a,b):need(type(x[k+'_pass']) is int and 0<=x[k+'_pass']<=n,'PASS_COUNT')
 for x in (a,b):need(type(x['resolved']) is bool and x['resolved']==(x['f2p_pass']==x['f2p_total'] and x['p2p_pass']==x['p2p_total']),'RESOLVED')
 return a['f2p_pass']==0 and a['p2p_pass']==a['p2p_total'] and b['resolved']
def check(r,s):
 need(r['status']=='V51_CONTROLS_COMPLETE_NOT_ADMITTED' and r['source_sha256']==PIN502 and r['terminal_count']==20 and r['control_qualified_tasks']==19 and r['new_behavioral_test_runs']==40 and r['new_model_posts']==0 and r['replacements']==0 and not r['dispatch_authorized'],'REPORT_STATE')
 need(s['status']=='V50_2_INPUTS_PREPARED_NOT_QUALIFIED' and s['parents_ready']==s['evaluator_inputs_verified']==20,'PREP_STATE')
 for k in ('prep_roster_sha256','evaluator_manifest_sha256'):need(r[k]==s[k],'SOURCE_LINK')
 ids=[x['instance_id'] for x in r['tasks']];need(len(ids)==len(set(ids))==20 and ids==[x['instance_id'] for x in s['tasks']],'ORDER')
 out=[]
 for x in r['tasks']:
  ok=qualified(x['grades']);need(x['status']==('CONTROL_QUALIFIED' if ok else 'CONTROL_MISMATCH'),'QUALIFICATION');need(all(x['timings'][m]['exit']==0 for m in ('PARENT','REFERENCE','GRADE')),'TIMING')
  if ok:out.append(x)
 need(len(out)==19,'QUALIFIED_COUNT');return out
def dep(wp):
 k=wp/'kits'/'T11_V51_RQ3_BEHAVIORAL_QUALIFICATION';m=k/'SHA256SUMS.txt';need(hf(m)==MAN51,'V51_MANIFEST')
 for line in m.read_text().splitlines():
  a=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_.-]+)',line);need(a is not None and hf(k/a[2])==a[1],'V51_FILE')
 sys.path.insert(0,str(k));import qualify51 as v;return v
def main(a):
 need(not os.environ.get('OPENROUTER_API_KEY'),'API_KEY_PRESENT');r=load(a.v51,PIN51);s=load(a.v502,PIN502);good=check(r,s);v=dep(a.wp2);root=a.wp2/'audit_results'/v.NAME/v.RID;priv=a.wp2/'T11_V51_EVALUATOR_PRIVATE'/v.RID;out=a.wp2/'audit_results'/'T11_V52_RQ3_PROTOCOL_FREEZE'/v.RID
 with v.lock(root):
  ctx=v.inputs(a.wp2,s);rows=[];wanted={x['instance_id'] for x in good};need(len(ctx)==20,'LOCAL_CONTEXT')
  for j,((repo,e,i),x) in enumerate(zip(ctx,r['tasks']),1):
   need(i['instance_id']==x['instance_id'],'LOCAL_ORDER');d=priv/i['instance_id'];v.pin(d/'CHECKPOINT.json',x['checkpoint_sha256']);actual=v.completed(d,i);need(actual=={k:t for k,t in x.items() if k!='checkpoint_sha256'},'CHECKPOINT_REPORT');need(v.inspect(x['image']['id'],x['image']['tag'])==x['image'],'IMAGE_DRIFT')
   if i['instance_id'] in wanted:rows.append({k:i[k] for k in ('instance_id','parent','tree','ancestor_count','issue_sha256')})
   print('CHECKPOINT_VERIFIED='+str(j)+'/20',flush=True)
  need(len(rows)==19,'LOCAL_COUNT');need(not out.exists(),'OUTPUT_EXISTS_REVIEW');print('QUALIFIED=19; EXCLUDED=1; NO REPLACEMENTS; NO PAID CALLS');need(input('Type '+AUTH+' or ENTER to stop: ').strip()==AUTH,'OWNER_NOT_APPROVED');out.mkdir(parents=True);v.put(out/'PUBLIC_INPUT_ROSTER_LOCAL.json',{'status':'EXPLORATORY_PLANNING_ONLY','tasks':rows});receipt={'status':'V52_EXPLORATORY_DESIGN_FROZEN_NOT_DISPATCH_AUTHORIZED','authorization':AUTH,'source_v51_sha256':PIN51,'source_v502_sha256':PIN502,'protocol_sha256':hf(H/'PROTOCOL.md'),'public_input_roster_sha256':hf(out/'PUBLIC_INPUT_ROSTER_LOCAL.json'),'qualified':19,'excluded':1,'replacements':0,'confirmatory':False,'human_semantic_review':'NOT_PERFORMED','dispatch_authorized':False,'new_model_posts':0,'new_behavioral_test_runs':0,'new_image_pulls':0,'potential_assignments_per_model':95};v.put(out/'ADMISSION.json',receipt);print(json.dumps(receipt,indent=2));print('LOCAL_RECEIPT_SHA256='+hf(out/'ADMISSION.json'))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--v51',type=P,required=True);p.add_argument('--v502',type=P,required=True);main(p.parse_args())
