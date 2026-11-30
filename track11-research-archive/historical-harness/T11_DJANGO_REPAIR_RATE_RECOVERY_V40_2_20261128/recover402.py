"""Explicit, bounded 429 replacement; original lineage untouched."""
import argparse,json,os,time,uuid,zipfile
from pathlib import Path
import dispatch40 as d
import telemetry36 as tm
NAME='T11_DJANGO_REPAIR_RATE_RECOVERY_V40_2_20261128'
PIN='29d3c89691cec3920c63f86e4afcf147bec87de472d6081ccf9aabd2556c2f03'
LEDGER='e3e393a77530c42dc7e92b79c4bad6d49654e0d4c7d8ae88a7e2ecab66669b1c'
AUTH='AUTHORIZE_V40_2_18_UNSENT_PLUS_ONE_429_REPLACEMENT_USD_10_CUMULATIVE'
RESERVE=d.D('0.0266137'); COOLDOWN=60; FIRST=120
need=d.need

def source():
 d.pin(d.H/'V40_STOP.zip',PIN)
 with zipfile.ZipFile(d.H/'V40_STOP.zip') as z:
  need(z.testzip() is None and z.namelist()==['REPORT.json'],'ZIP');r=json.loads(z.read('REPORT.json'))
 rows=r['tasks'];need(r['status']=='STOP_REVIEW' and r['stop']=='STOP_UNRESOLVED_ATTEMPT_NO_REPLAY' and r['ledger_sha256']==LEDGER==d.sha(d.enc(rows)) and len(rows)==144,'SOURCE_LEDGER')
 need(all(d.accepted(x) for x in rows[:125]) and all(x['state']=='UNSENT' for x in rows[126:]) and r['known_cost_usd']=='4.3555888' and d.D(r['unknown_cost_reserve_estimate_usd'])==RESERVE,'SOURCE_COUNTS')
 x=rows[125];need((x['instance_id'],x['model'],x['arm'])==('django__django-14631','QWEN','RMCSS') and x['transport']['http']==429 and x['transport']['response_sha256']=='79ab5f2eb1a1006c0f4bf469d37d6495b73699a4b0ed8082ac34f2988f7bee6e','SOURCE_429');return r

def rejection(raw):
 b=json.loads(raw);need(isinstance(b,dict) and isinstance(b.get('error'),dict) and str(b['error'].get('code'))=='429' and not b.get('usage') and not b.get('choices'),'429_BODY_NOT_EXPLICIT_REJECTION')

def copy_exact(src,dst):
 b=src.read_bytes();dst.parent.mkdir(parents=True,exist_ok=True)
 if not dst.exists():d.write(dst,b)
 need(dst.read_bytes()==b,'COPY_DRIFT')

def original(wp,plan,r):
 orig=wp/'audit_results'/d.NAME/d.RID;need(not (orig/'SESSION.lock').exists(),'ORIGINAL_ACTIVE');d.pin(orig/'PLAN.json',r['plan_sha256']);need(d.read(orig/'PLAN.json')==plan and d.scan(orig,plan)==r['tasks'],'ORIGINAL_DRIFT');rejection((d.loc(orig,plan[125])/'RAW_RESPONSE.bin').read_bytes());return orig

def prepare(wp):
 r=source();prior,plan,tok=d.inputs(wp);orig=original(wp,plan,r);out=wp/'audit_results'/NAME/d.RID;out.mkdir(parents=True,exist_ok=True);need(not (out/'SESSION.lock').exists(),'SESSION_ACTIVE');d.ensure(out/'PLAN.json',plan)
 for e in plan[:125]:
  for f in ('LOCK.json','TRANSPORT.json','RAW_RESPONSE.bin'):copy_exact(d.loc(orig,e)/f,d.loc(out,e)/f)
 return r,prior,plan,tok,out

def current(out,plan,r):
 rows=d.scan(out,plan);need(rows[:125]==r['tasks'][:125],'REUSE_DRIFT');return rows

def amounts(rows):
 k,u,s=d.totals(rows);return k,u+RESERVE,s

def affordable(rows):
 k,u,_=amounts(rows);return k+u+d.next_guard(rows)<=d.BUDGET

def gate(rows):
 need(all(x['state']=='UNSENT' or d.accepted(x) for x in rows),'UNRESOLVED_NEW_ATTEMPT_NO_REPLAY');k,u,_=amounts(rows);need(k+u<=d.BUDGET,'BUDGET_EXCEEDED')

def main(a):
 st=time.perf_counter();cpu=time.process_time();wait=0;held=False;out=None;plan=None;r=None;initial=None;status='STOP_REVIEW';stop=None;checks=[]
 try:
  key=os.environ.pop('OPENROUTER_API_KEY',None);need((a.mode=='preflight' and not key) or (a.mode=='paid' and key and a.auth==AUTH),'AUTH_KEY');r,prior,plan,tok,out=prepare(a.wp2);rows=current(out,plan,r);gate(rows);initial=sum(x['state']!='UNSENT' for x in rows[125:]);ledger=d.sha(d.enc(rows))
  if a.mode=='preflight':status='NO_UNSENT' if initial==19 else ('READY_NOT_AUTHORIZED' if affordable(rows) else 'BUDGET_PAUSED_NO_POST')
  else:
   need(a.ledger==ledger and initial<19 and affordable(rows),'LEDGER_OR_BUDGET');d.write(out/'SESSION.lock',b'ACTIVE');held=True;checks=d.get_routes(out,key,plan)
   for e in plan[125:]:
    rows=current(out,plan,r);gate(rows)
    idx=plan.index(e)
    if d.accepted(rows[idx]):continue
    if not affordable(rows):status='BUDGET_PAUSED_NO_POST';break
    need(next(x for x in rows if x['state']=='UNSENT')==rows[idx],'QUEUE_DRIFT')
    t=time.perf_counter();time.sleep(FIRST if idx==125 else COOLDOWN);wait+=time.perf_counter()-t
    original(a.wp2,plan,r);rows=current(out,plan,r);gate(rows)
    if not affordable(rows):status='BUDGET_PAUSED_NO_POST';break
    need(next(x for x in rows if x['state']=='UNSENT')==rows[idx] and rows[idx]['state']=='UNSENT','QUEUE_DRIFT')
    print('REPAIR_POST='+e['instance_id']+' '+e['model']+' '+e['arm'],flush=True);d.post(out,prior,e,key);rows=current(out,plan,r);gate(rows);k,u,_=amounts(rows);print('KNOWN_REPAIR_COST_USD='+str(k)+' REMAINING_AFTER_RESERVE_USD='+str(d.BUDGET-k-u),flush=True)
   else:status='V40_2_144_REPAIR_RESPONSES_COMPLETE_EXPLORATORY_ONLY'
 except BaseException as ex:stop=str(ex) if str(ex).startswith('STOP_') else type(ex).__name__
 finally:
  if held:(out/'SESSION.lock').unlink()
  report={'status':status,'stop':stop,'phase':a.mode,'admission':'EXPLORATORY_ONLY','confirmatory':False,'human_review':'NOT_PERFORMED','policy':'HARD_SCOPED_CONTEXT_AND_WRITE','billing_complete':False,'source_v40_stop_sha256':PIN,'source_v40_ledger_sha256':LEDGER,'source_v39_sha256':d.PIN,'nonoracle_seal_sha256':d.NON,'amendment_sha256':d.AMEND,'local_artifacts':str(out) if out else None,'original_artifacts':str(a.wp2/'audit_results'/d.NAME/d.RID),'planning_budget_usd':str(d.BUDGET),'evaluation':'NOT_RUN','new_embedding_posts':0,'new_sip_posts':0,'new_behavioral_test_runs':0,'endpoint_checks':checks,'stage_wall_seconds':time.perf_counter()-st,'stage_cpu_seconds':time.process_time()-cpu,'measured_cooldown_seconds':wait,'process_resources':tm.process_resources()}
  if r is not None:report.update(original_failed_attempt=r['tasks'][125],original_attempts=126,original_successes_reused=125,original_paid_stage_wall_seconds=r['stage_wall_seconds'],original_paid_stage_cpu_seconds=r['stage_cpu_seconds'],original_measured_cooldown_seconds=r['measured_cooldown_seconds'],original_unknown_cost_reserve_usd=str(RESERVE))
  if plan is not None and out is not None:
   try:
    rows=current(out,plan,r);n=sum(x['state']!='UNSENT' for x in rows[125:]);k,u,s=amounts(rows);attempts=r['tasks'][:126]+[x for x in rows[125:] if x['state']!='UNSENT'];report.update(tasks=rows,ledger_sha256=d.sha(d.enc(rows)),plan_sha256=d.hf(out/'PLAN.json'),new_attempt_locks=None if initial is None else n-initial,new_attempt_locks_cumulative=n,all_attempts_cumulative=len(attempts),unsent_count=sum(x['state']=='UNSENT' for x in rows),accepted_count=sum(d.accepted(x) for x in rows),http_200_count=sum(x.get('transport',{}).get('http')==200 for x in rows),known_cost_usd=str(k),new_known_cost_usd=str(k-d.D(r['known_cost_usd'])),unknown_cost_reserve_estimate_usd=str(u),unsent_guard_estimate_usd=str(s),remaining_after_reserve_usd=str(d.BUDGET-k-u),next_request_guard_usd=str(d.next_guard(rows)),next_request_affordable=affordable(rows),resource_summary={m:{arm:tm.aggregate([x for x in rows if x['model']==m and x['arm']==arm]) for arm in d.ARMS} for m in d.MODELS},all_attempt_transport_summary={f:tm.describe([v for x in attempts if (v:=tm.number(x.get('transport',{}).get('telemetry',{}).get(f))) is not None],len(attempts)) for f in ('response_wall_seconds','http_headers_seconds','body_read_seconds','client_cpu_seconds')})
   except Exception:report.update(status='STOP_REVIEW',rescan='BLOCKED')
  if report['status']=='V40_2_144_REPAIR_RESPONSES_COMPLETE_EXPLORATORY_ONLY' and report.get('accepted_count')!=144:report['status']='STOP_REVIEW'
  a.download.mkdir(parents=True,exist_ok=True);p=a.download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
  with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',d.enc(report))
  print(json.dumps(report,indent=2));print('SAFE_RESULT='+str(p)+' SHA256='+d.hf(p));print('DISPATCH_READY='+('YES' if report['status']=='READY_NOT_AUTHORIZED' else 'NO'));print('UNSENT_COUNT='+str(report.get('unsent_count',-1)));print('LEDGER_SHA256='+str(report.get('ledger_sha256','NONE')))
 return 0 if report['status'] in ('READY_NOT_AUTHORIZED','NO_UNSENT','BUDGET_PAUSED_NO_POST','V40_2_144_REPAIR_RESPONSES_COMPLETE_EXPLORATORY_ONLY') else 42
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=Path,required=True);p.add_argument('--download',type=Path,required=True);p.add_argument('--mode',choices=['preflight','paid'],required=True);p.add_argument('--auth');p.add_argument('--ledger');raise SystemExit(main(p.parse_args()))
