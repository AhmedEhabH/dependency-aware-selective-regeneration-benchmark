"""Offline development replay; never dispatches model or Docker calls."""
import argparse, collections, hashlib, json, math, zipfile
from pathlib import Path
from decimal import Decimal
PINS={
 'v16':'e901fa47046f4c197f92d0bd65bfa0482eff7b77196729cac25b1c294496690b',
 'v27':'7ddcb6121334aaa7dba6fea8c3f5cde7acfa3eb32b9566ca306c6b66d9a2d289',
 'v28':'d6984fc4968f7af1528b7e15cb70093508abbd60802d8c925e761dd38953890b',
 'v43':'57c905c3d1382bd4060e311d68ffee5f85d1298ab0e73355f631291e8499c7c5',
 'v441':'a85f30ccf5133ed71a86ff1b954e0ddecea202989a03f0c7cd97facfc20ce8a6',
 'v45':'63ad66a04f4bacd5a15b8fd84f8a19745275304f6f243f3b76fb769ec56bc06a'}
POL=('NATIVE_LIKE','SOFT','HARD')
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()
def need(ok,msg):
 if not ok:raise RuntimeError('STOP_'+msg)
def load(p,k,member='REPORT.json'):
 b=p.read_bytes();need(sha(b)==PINS[k],'PIN_'+k)
 with zipfile.ZipFile(p) as z:
  need(z.testzip() is None,'ZIP_'+k);return json.loads(z.read(member))
def choose(read,guidance):
 need(type(read) is int and type(guidance) is int and 0<guidance<=read,'FEATURES')
 return 'HARD' if 3*guidance>=read else 'SOFT'
def metrics(rows):
 n=sum(x['resolved'] for x in rows);t=[x['repair_telemetry'] for x in rows];c=sum((Decimal(str(x['cost_usd'])) for x in t),Decimal(0))
 return {'assigned':len(rows),'resolved':n,'success_rate':n/len(rows),'policy_counts':dict(collections.Counter(x['policy'] for x in rows)),'write_file_incidences':sum(x['write_files'] for x in rows),'read_file_incidences':sum(x['read_files'] for x in rows),'input_tokens':sum(x['input_tokens'] for x in t),'output_tokens':sum(x['output_tokens'] for x in t),'total_tokens':sum(x['total_tokens'] for x in t),'reasoning_tokens':sum(x['reasoning_tokens'] for x in t),'cached_input_tokens':sum(x['cached_input_tokens'] for x in t),'reported_repair_cost_usd':str(c),'repair_cost_per_success_usd':str(c/n) if n else None,'api_response_seconds':sum(x['response_wall_seconds'] for x in t),'observed_pipeline_seconds':sum(x['repair_telemetry']['response_wall_seconds']+sum(x[k]['wall_seconds'] for k in ('parse_timing','evaluation_timing','grading_timing') if x[k] is not None) for x in rows),'graded':sum(x['grade'] is not None for x in rows)}
def paired(a,b):
 w=sum(x['resolved'] and not y['resolved'] for x,y in zip(a,b));l=sum(y['resolved'] and not x['resolved'] for x,y in zip(a,b));n=w+l
 return {'wins':w,'losses':l,'ties':len(a)-n,'mcnemar_exact_unadjusted':min(1,2*sum(math.comb(n,k) for k in range(min(w,l)+1))/2**n) if n else 1}
def analyze(a):
 r={k:load(getattr(a,k),k) for k in PINS};roster=load(a.v16,'v16','ROSTER.json');t=r['v43']['tasks'];src=r['v441'];ev=r['v45'];ids=[x['instance_id'] for x in t]
 need(len(ids)==len(set(ids))==18 and len(src['tasks'])==108 and src['accepted_count']==54 and src['unsent_count']==54 and sha(enc(src['tasks']))==src['ledger_sha256']==ev['source_ledger_sha256'],'LEDGER')
 need(ev['source_sha256']==PINS['v441'] and ev['terminal_count']==54 and ev['graded_count']==43 and len(ev['tasks'])==54,'EVALUATION')
 e={(x['instance_id'],x['policy']):x for x in ev['tasks']};need(set(e)=={(i,p) for i in ids for p in POL},'FACTORIAL')
 s={(x['instance_id'],x['policy']):x for x in src['tasks'] if x['model']=='CLAUDE'}
 for task in t:
  for p in POL:
   i=task['instance_id'];x=e[i,p];y=s[i,p];req=[q for q in task['requests'] if q['model']=='CLAUDE' and q['policy']==p];need(len(req)==1,'REQUEST');q=req[0]
   need(x['request_sha256']==y['request_sha256']==q['request_sha256'] and x['response_sha256']==y['transport']['response_sha256'] and x['repair_telemetry']==y['normalized_telemetry'] and x['read_files']==task['read_files'] and x['write_files']==q['write_files'] and type(x['resolved']) is bool,'JOIN')
 fixed={p:[e[i,p] for i in ids] for p in POL};selected=[e[x['instance_id'],choose(x['read_files'],x['guidance_files'])] for x in t]
 # Historical catalog only: neither admission nor exposure clearance.
 old=roster['tasks'];queue=r['v27']['provisional_queue'];need(len(old)==10 and len(queue)==20 and len(roster['eligible'])==227,'ROSTER')
 withheld={x['instance_id'] for x in old+queue}|set(r['v27']['flagged_ids'])|set(r['v28']['flagged_ids'])|set(r['v27']['exact_old_issue_duplicates'])|set(ids)
 used_issues={x['issue_sha256'] for x in old+queue};used_parents={x['base_commit'] for x in old+queue}
 pool=[]
 for x in roster['eligible']:
  if x['instance_id'] in withheld or x['issue_sha256'] in used_issues or x['base_commit'] in used_parents:continue
  pool.append(x)
 result={'status':'DEVELOPMENT_REPLAY_ONLY','sources':PINS,'rule':'HARD if 3 * guidance_files >= read_files else SOFT','rule_selected_after_prior_development_results':True,'threshold_not_validated':True,'sensitivity_thresholds_examined':[0.5,1/3,0.25,0.2],'fixed':{p:metrics(x) for p,x in fixed.items()},'adaptive_replay':metrics(selected),'paired_vs_fixed':{p:paired(selected,x) for p,x in fixed.items()},'development_sensitivity_not_for_selection':{str(k):metrics([e[x['instance_id'],'HARD' if k*x['guidance_files']>=x['read_files'] else 'SOFT'] for x in t]) for k in (2,3,4,5)},'catalog_screen':{'prior_eligible':227,'withheld_known_ids':len(withheld),'remaining_after_known_exclusions':len(pool),'fresh_exposure_audit_required':True,'assigned_new_tasks':0},'new_model_posts':0,'new_docker_runs':0,'limitations':['Same 18 exposed development tasks; retrospective observed-outcome lookup, not a new adaptive execution.','Ratio is not calibrated confidence. No threshold optimization or confirmatory inference.','Identical common read design; write-scope reduction is not token savings.','Observed pipeline excludes selection, cooldown, infrastructure overhead; billing incomplete.','Historical exclusions only; no new cohort assigned, no model-training exposure assurance.','Independent human semantic review not performed.']}
 a.out.mkdir(parents=True,exist_ok=True);(a.out/'ANALYSIS.json').write_bytes(enc(result)+b'\n');(a.out/'CANDIDATES_LOCAL.json').write_bytes(enc({'status':'PROVISIONAL_CATALOG_ONLY_NOT_ASSIGNED','candidates':pool[:20],'remaining':len(pool),'requires_fresh_exposure_review':True})+b'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for k in PINS:p.add_argument('--'+k,type=Path,required=True)
 p.add_argument('--out',type=Path,required=True);analyze(p.parse_args())
