"""V44.1: scheduling-only amendment; Claude block first, Qwen deferred."""
import argparse, hashlib, json, os, pathlib, sys, time, uuid, zipfile, urllib.request
P=pathlib.Path
ORIGINAL='T11_DJANGO_CONTROLLED_POLICY_DISPATCH_V44_20261130'
MANIFEST='074d25a05127653eba5b0601d0878e85e85b6f37420f6fadf3cf71343f955256'
EMPTY='395346e05273cb644412561e672a40f64821ec878449e27df6d3f117764fe7a2'
STOP_PIN='12a9e92628f45611d6295a7110a4fac934afb7aafc375ca3044ba7dfb543ab65'
AUTH='AUTHORIZE_V44_1_CLAUDE_FIRST_54_OF_108_USD_10_CUMULATIVE'
NAME='T11_V44_1_MODEL_BLOCK_DISPATCH'
def load_original(kit):
 import re
 f=kit/'SHA256SUMS.txt'
 if hashlib.sha256(f.read_bytes()).hexdigest()!=MANIFEST:raise RuntimeError('STOP_ORIGINAL_MANIFEST')
 for line in f.read_text().splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_.-]+)',line)
  if not m or hashlib.sha256((kit/m[2]).read_bytes()).hexdigest()!=m[1]:raise RuntimeError('STOP_ORIGINAL_FILE_DRIFT')
 sys.path.insert(0,str(kit))
 import dispatch44,dispatch40,telemetry36
 return dispatch44,dispatch40,telemetry36

def reorder(plan):
 q=[e for e in plan if e['model']=='QWEN']; c=[e for e in plan if e['model']=='CLAUDE']
 if len(q)!=54 or len(c)!=54 or len({e['request_sha256'] for e in plan})!=108:raise RuntimeError('STOP_MODEL_BLOCK_PLAN')
 return c+q

def check_claude(root,plan,d,tm,key=None):
 folder=root/('ENDPOINT_CHECK_V441_'+uuid.uuid4().hex[:12]);folder.mkdir()
 h={'Accept':'application/json'}
 if key:h['Authorization']='Bearer '+key
 req=urllib.request.Request('https://openrouter.ai/api/v1/models/'+d.GET_SLUG['CLAUDE']+'/endpoints',headers=h,method='GET')
 st=time.perf_counter()
 with d.opener().open(req,timeout=30) as resp:
  d.need(resp.status==200,'ENDPOINT_HTTP');raw=resp.read(d.MAXBODY+1)
 d.need(len(raw)<=d.MAXBODY and (not key or key.encode() not in raw),'ENDPOINT_BODY')
 d.write(folder/'CLAUDE.json',raw)
 receipt=d.endpoint_check(json.loads(raw)['data'],'CLAUDE',plan)
 receipt.update(raw_sha256=d.sha(raw),wall_seconds=time.perf_counter()-st,utc=tm.utc());d.put(folder/'CHECKS.json',[receipt]);return receipt

def run_block(root,prior,plan,v,d,tm,mode,key,auth,ledger,r):
 rows=v.scan(root,plan);initial=sum(x['state']!='UNSENT' for x in rows)
 try:
  v.gate(rows)
  d.need(initial<=54 and all(x['state']=='UNSENT' for x in rows[54:]),'QWEN_MUST_REMAIN_UNSENT')
  if initial==54:r['status']='V44_1_CLAUDE_54_COMPLETE_QWEN_DEFERRED';return
  if not d.affordable(rows):r['status']='BUDGET_PAUSED_NO_POST';return
  if mode=='preflight':
   r['endpoint_checks']=[check_claude(root,plan,d,tm)];r['status']='READY_NOT_AUTHORIZED';return
  d.need(auth==AUTH and bool(key),'AUTH_OR_KEY');d.need(ledger==d.sha(d.enc(rows)),'LEDGER_DRIFT')
  d.ensure(root/'V441_SCHEDULE_AUTHORIZATION.json',{'authorization':AUTH,'schedule':'CLAUDE_FIRST_QWEN_DEFERRED','budget_usd':'10','source_plan_sha256':v.PLAN})
  r['schedule_authorization']=AUTH
  r['endpoint_checks']=[check_claude(root,plan,d,tm,key)]
  for j in range(initial,54):
   current=v.scan(root,plan);v.gate(current)
   d.need(sum(d.accepted(x) for x in current)==j and current[j]['state']=='UNSENT','QUEUE_DRIFT')
   if not d.affordable(current):r['status']='BUDGET_PAUSED_NO_POST';break
   wait=v.INITIAL if j==initial else v.COOLDOWN;print('COOLDOWN_SECONDS='+str(wait),flush=True);st=time.perf_counter();time.sleep(wait);r['measured_cooldown_seconds']+=time.perf_counter()-st
   current=v.scan(root,plan);v.gate(current);d.need(sum(d.accepted(x) for x in current)==j and current[j]['state']=='UNSENT','QUEUE_DRIFT')
   if not d.affordable(current):r['status']='BUDGET_PAUSED_NO_POST';break
   e=plan[j];print('POLICY_POST='+e['instance_id']+' '+e['model']+' '+e['policy'],flush=True);d.post(root,prior,e,key);current=v.scan(root,plan)
   if current[j].get('transport',{}).get('http')==429:raise RuntimeError('STOP_HTTP_429_NO_REPLAY')
   v.gate(current);known,reserve,_=d.totals(current);print('ACCEPTED_COUNT='+str(j+1)+' KNOWN_COST_USD='+str(known)+' REMAINING_AFTER_RESERVE_USD='+str(v.BUDGET-known-reserve),flush=True)
  else:r['status']='V44_1_CLAUDE_54_COMPLETE_QWEN_DEFERRED'
 finally:
  v.report_rows(r,v.scan(root,plan),initial)

def main(a):
 v,d,tm=load_original(a.wp2/'kits'/ORIGINAL);st=time.perf_counter();cpu=time.process_time();root=a.wp2/'audit_results'/v.NAME/v.RID
 r={'status':'STOP_REVIEW','phase':a.mode,'admission':'EXPLORATORY_ONLY','confirmatory':False,'human_review':'NOT_PERFORMED','source_plan_sha256':v.PLAN,'source_seal_sha256':v.SEAL,'protocol_sha256':v.PROTOCOL,'amendment_sha256':d.hf(P(__file__).parent/'AMENDMENT.md'),'local_artifacts':str(root),'planning_budget_usd':'10','billing_complete':False,'evaluation':'NOT_RUN','automatic_retries':False,'provider_fallback':False,'native_unrestricted_implemented':False,'new_embedding_posts':0,'new_sip_posts':0,'new_behavioral_test_runs':0,'endpoint_checks':[],'measured_cooldown_seconds':0,'initial_cooldown_seconds':120,'inter_request_cooldown_seconds':60,'schedule':'CLAUDE_FIRST_QWEN_DEFERRED','provider_context_guaranteed':False}
 try:
  key=os.environ.pop('OPENROUTER_API_KEY',None);d.need((a.mode=='preflight' and not key) or (a.mode=='paid' and key and a.auth==AUTH),'AUTH_OR_KEY')
  with v.process_lock(root):
   prior,original=v.inputs(a.wp2);d.pin(a.stop_zip,STOP_PIN)
   with zipfile.ZipFile(a.stop_zip) as z:
    d.need(z.testzip() is None and z.namelist()==['REPORT.json'],'STOP_ZIP');s=json.loads(z.read('REPORT.json'))
   d.need(s['stop']=='STOP_ENDPOINT_UNAVAILABLE' and s['accepted_count']==0 and s['unsent_count']==108 and s['cumulative_attempt_locks']==0 and s['ledger_sha256']==EMPTY and d.D(s['known_cost_usd'])==0,'STOP_SOURCE_STATE')
   d.need(d.read(root/'DISPATCH_PLAN.json')==original,'ORIGINAL_PLAN_DRIFT');plan=reorder(original);p=root/'DISPATCH_PLAN_V441.json'
   if not p.exists():d.need(d.sha(d.enc(v.scan(root,original)))==EMPTY,'NOT_ORIGINAL_EMPTY_LEDGER')
   # Preserve the original plan; new order is a separate receipt. No request bytes change.
   d.ensure(p,plan);r['dispatch_plan_sha256']=d.hf(p);r['original_dispatch_plan_sha256']=d.hf(root/'DISPATCH_PLAN.json')
   run_block(root,prior,plan,v,d,tm,a.mode,key,a.auth,a.ledger,r)
 except BaseException as ex:
  r['status']='STOP_REVIEW';r['stop']=str(ex) if str(ex).startswith('STOP_') else type(ex).__name__
 r.update(stage_wall_seconds=time.perf_counter()-st,stage_cpu_seconds=time.process_time()-cpu,process_resources=tm.process_resources());a.download.mkdir(parents=True,exist_ok=True);p=a.download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
 with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',d.enc(r))
 print('STATUS='+r['status']);print('STOP='+str(r.get('stop','NONE')));print('SAFE_RESULT='+str(p)+' SHA256='+d.hf(p));print('DISPATCH_READY='+('YES' if r['status']=='READY_NOT_AUTHORIZED' else 'NO'));print('LEDGER_SHA256='+str(r.get('ledger_sha256','NONE')));print('ACCEPTED_COUNT='+str(r.get('accepted_count','UNKNOWN')));print('KNOWN_COST_USD='+str(r.get('known_cost_usd','UNKNOWN')))
 return 0 if r['status'] in ('READY_NOT_AUTHORIZED','BUDGET_PAUSED_NO_POST','V44_1_CLAUDE_54_COMPLETE_QWEN_DEFERRED') else 44
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);p.add_argument('--stop-zip',type=P,required=True);p.add_argument('--mode',choices=['preflight','paid'],required=True);p.add_argument('--auth');p.add_argument('--ledger');raise SystemExit(main(p.parse_args()))
