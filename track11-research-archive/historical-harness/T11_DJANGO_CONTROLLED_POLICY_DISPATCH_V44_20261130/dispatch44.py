"""V44: exact V43 wire bytes, fixed order, sequential, fail closed; no evaluation."""
import argparse, contextlib, os, time, uuid, zipfile, json, pathlib, urllib.error
import dispatch40 as d
import telemetry36 as tm
P=pathlib.Path; H=P(__file__).resolve().parent
NAME='T11_DJANGO_CONTROLLED_POLICY_DISPATCH_V44_20261130'
PRIOR='T11_DJANGO_POLICY_PREFLIGHT_V43_20261130'; RID='2b8ad5e56513'
PIN='57c905c3d1382bd4060e311d68ffee5f85d1298ab0e73355f631291e8499c7c5'
PLAN='a0a9c242bfe3fd173dbb6ff148ada0cc4d2a729e32c7098232c9ed035ca2033d'
SEAL='9855aa12e50d029ee910911b7e975a017635cbd6993c282693e9e37dd9a9866b'
PROTOCOL='d12ab6893b93553e57759363238c4ba97637a2a07cd002a97630f02d679db705'
AUTH='AUTHORIZE_V44_UP_TO_108_SEALED_POLICY_REPAIRS_USD_10'; N=108; POL=('NATIVE_LIKE','SOFT','HARD'); COOLDOWN=60; INITIAL=120
need=d.need; D=d.D; MODELS=d.MODELS; BUDGET=D('10')

def order(ids):
 return [(i,m,p) for j,i in enumerate(ids) for m in (MODELS if j%2==0 else MODELS[::-1]) for p in ((POL[j%3:]+POL[:j%3]) if j%2==0 else (POL[j%3:]+POL[:j%3])[::-1])]

def source():
 d.pin(H/'V43_SAFE.zip',PIN);d.pin(H/'PROTOCOL.md',PROTOCOL)
 with zipfile.ZipFile(H/'V43_SAFE.zip') as z:
  need(z.testzip() is None and z.namelist()==['REPORT.json'],'SOURCE_ZIP');r=json.loads(z.read('REPORT.json'))
 need(r['status']=='V43_108_CONTROLLED_POLICY_REQUESTS_SEALED_NOT_AUTHORIZED' and r['planned_requests']==r['context_screen_pass_count']==N and r['dispatch_authorized'] is False and r['confirmatory'] is False and r['gold_read'] is False and r['new_model_posts']==0 and r['plan_sha256']==PLAN and r['seal_sha256']==SEAL and r['protocol_sha256']==PROTOCOL,'SOURCE_STATUS')
 ids=[t['instance_id'] for t in r['tasks']];need(len(ids)==len(set(ids))==18,'COHORT')
 by={(e['instance_id'],e['model'],e['policy']):e for t in r['tasks'] for e in t['requests']};need(len(by)==N and all(len(t['requests'])==6 and all(e['instance_id']==t['instance_id'] for e in t['requests']) for t in r['tasks']),'CELLS')
 plan=[by[k] for k in order(ids)];need(len({e['request_sha256'] for e in plan})==N and all(e['context_screen_pass'] is True for e in plan),'PLAN_CELLS')
 need(d.sha(d.enc(plan))==PLAN,'PLAN_REBUILD');s={'protocol_sha256':PROTOCOL,'plan_sha256':PLAN,'source_v39_sha256':r['source_v39_sha256'],'tasks':r['tasks'],'dispatch_authorized':False,'context_screen_all_pass':True};need(d.sha(d.enc(s))==SEAL,'SEAL_REBUILD')
 need(sum(D(e['guard_usd']) for e in plan)==D(r['historical_full_guard_usd']),'TOTAL_GUARD');return r,plan,s

def inputs(wp):
 r,plan,s=source();prior=wp/'audit_results'/PRIOR/RID
 for f,h in [('PLAN.json',PLAN),('NONORACLE_SEAL.json',SEAL),('PROTOCOL.md',PROTOCOL)]:d.pin(prior/f,h)
 need(d.read(prior/'PLAN.json')==plan and d.read(prior/'NONORACLE_SEAL.json')==s,'SEALED_CONTENT')
 ts={t['instance_id']:t for t in r['tasks']};result=[];seen={}
 for e in plan:
  i,m,p=e['instance_id'],e['model'],e['policy'];t=ts[i];root=prior/i
  d.pin(root/'READ_SCOPE.json',t['read_scope_sha256']);d.pin(root/'GUIDANCE.json',t['guidance_sha256']);d.pin(root/p/'WRITE_SCOPE.json',e['write_scope_sha256'])
  c=[x['path'] for x in d.read(root/'READ_SCOPE.json')];g=d.read(root/'GUIDANCE.json');w=d.read(root/p/'WRITE_SCOPE.json');need(c==sorted(set(c)) and len(c)==t['read_files'] and len(g)==len(set(g))==t['guidance_files'] and set(g)<=set(c) and w==(g if p=='HARD' else c) and len(w)==e['write_files'],'SCOPE')
  need(e['read_scope_sha256']==t['read_scope_sha256'] and e['guidance_sha256']==(None if p=='NATIVE_LIKE' else t['guidance_sha256']),'SCOPE_LINK')
  f=root/p/m/'request.json';d.pin(f,e['request_sha256']);raw=f.read_bytes();q=d.validate(raw,m);msg=q['messages'];n=sum(len(x['content'].encode()) for x in msg);chars=sum(len(x['content']) for x in msg);common,sep,policy=msg[1]['content'].rpartition('## Policy\n');need(bool(sep) and d.sha(common.encode())==t['common_read_sha256'],'COMMON_CONTEXT');need(n==e['prompt_bytes'] and chars==e['prompt_chars'] and len(raw)==e['request_bytes'] and chars<=800000,'WIRE_SIZE');need(D(e['guard_usd'])==d.guard(n,m) and e['context_screen_tokens']==min(n+1024,2*e['proxy_input_tokens']+2048) and e['context_screen_tokens']+d.MAXOUT<=e['historical_context_limit'],'GUARD')
  h=d.sha(d.enc(msg));need(seen.setdefault((i,p),h)==h,'MODEL_PROMPT_MISMATCH');need(seen.setdefault((i,'SYSTEM'),msg[0]['content'])==msg[0]['content'],'SYSTEM_MISMATCH')
  # Adapter fields only: actual request bytes are never rewritten.
  result.append(dict(e,arm=p,context_screen_prompt_tokens=e['context_screen_tokens']))
 return prior,result

@contextlib.contextmanager
def process_lock(root):
 # Persistent one-byte OS lock; the OS releases it when the process exits.
 # File existence is NOT a session-active signal. Never remove this file.
 f=(root/'PROCESS.guard').open('a+b');locked=False
 try:
  if f.seek(0,2)==0:f.write(b'0');f.flush();os.fsync(f.fileno())
  f.seek(0)
  try:
   if os.name=='nt':
    import msvcrt;msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
   else:
    import fcntl;fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except OSError:raise RuntimeError('STOP_CONCURRENT_PROCESS') from None
  locked=True;yield
 finally:
  if locked:
   f.seek(0)
   if os.name=='nt':
    import msvcrt;msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
   else:
    import fcntl;fcntl.flock(f,fcntl.LOCK_UN)
  f.close()

def scan(root,plan):
 rows=d.scan(root,plan);expected={d.loc(root,e) for e in plan};attempts=root/'attempts'
 if attempts.exists():
  for a in attempts.iterdir():
   need(a.is_dir() and not a.is_symlink(),'ATTEMPT_LAYOUT')
   for m in a.iterdir():
    need(m.is_dir() and not m.is_symlink(),'ATTEMPT_LAYOUT')
    for p in m.iterdir():need(p in expected and p.is_dir() and not p.is_symlink(),'UNKNOWN_ATTEMPT')
 for e,r in zip(plan,rows):
  if r['state']=='UNSENT':continue
  loc=d.loc(root,e);need(not any(f.is_symlink() for f in loc.iterdir()),'SYMLINK_RECEIPT')
  if 'transport' in r:
   t=r['transport'];need(t['telemetry']['request_bytes']==e['request_bytes'],'TRANSPORT_BYTES')
   if t.get('response_sha256') is not None:need((loc/'RAW_RESPONSE.bin').stat().st_size==t['response_bytes'],'RESPONSE_BYTES')
   if t.get('http')==200:
    raw=d.read(loc/'RAW_RESPONSE.bin');choices=raw.get('choices');valid=isinstance(choices,list) and len(choices)==1 and isinstance(choices[0],dict) and isinstance(choices[0].get('message'),dict) and 'content' in choices[0]['message'] and (choices[0]['message']['content'] is None or isinstance(choices[0]['message']['content'],str)) and isinstance(raw.get('id'),str) and bool(raw['id'])
    r['response_contract_ok']=bool(r.get('response_contract_ok') and valid)
 return rows

def gate(rows):
 d.gate(rows,False);a=sum(d.accepted(x) for x in rows);need(all(d.accepted(x) for x in rows[:a]) and all(x['state']=='UNSENT' for x in rows[a:]),'ORDER_PREFIX');ids=[x['normalized_telemetry']['response_id'] for x in rows[:a]];need(len(ids)==len(set(ids)),'DUPLICATE_RESPONSE_ID')

def report_rows(r,rows,initial):
 accepted=sum(d.accepted(x) for x in rows);n=sum(x['state']!='UNSENT' for x in rows);known,reserve,remaining=d.totals(rows)
 r.update(tasks=rows,ledger_sha256=d.sha(d.enc(rows)),accepted_count=accepted,unsent_count=N-n,cumulative_attempt_locks=n,new_attempt_locks=None if initial is None else n-initial,http_200_count=sum(x.get('transport',{}).get('http')==200 for x in rows),http_429_count=sum(x.get('transport',{}).get('http')==429 for x in rows),known_cost_usd=str(known),unknown_cost_reserve_estimate_usd=str(reserve),unsent_guard_estimate_usd=str(remaining),remaining_after_reserve_usd=str(BUDGET-known-reserve),next_request_guard_usd=str(d.next_guard(rows)),next_request_affordable=d.affordable(rows),resource_summary={m:{p:tm.aggregate([x for x in rows if x['model']==m and x['policy']==p]) for p in POL} for m in MODELS},all_attempt_transport_summary={k:tm.describe([x['transport']['telemetry'][k] for x in rows if x.get('transport',{}).get('telemetry',{}).get(k) is not None],n) for k in ('response_wall_seconds','http_headers_seconds','body_read_seconds','client_cpu_seconds')})
 r['rate_limit_receipts']=[{'instance_id':x['instance_id'],'model':x['model'],'policy':x['policy'],'headers':x['transport']['telemetry']['provider_headers_raw'],'response_sha256':x['transport'].get('response_sha256')} for x in rows if x.get('transport',{}).get('http')==429]

def execute(a,r,root):
 key=os.environ.pop('OPENROUTER_API_KEY',None);need((a.mode=='preflight' and not key) or (a.mode=='paid' and key and a.auth==AUTH),'AUTH_OR_KEY');prior,plan=inputs(a.wp2);d.ensure(root/'DISPATCH_PLAN.json',plan);r['dispatch_plan_sha256']=d.hf(root/'DISPATCH_PLAN.json');initial=None
 try:
  rows=scan(root,plan);initial=sum(x['state']!='UNSENT' for x in rows);gate(rows)
  if initial==N:r['status']='V44_108_POLICY_RESPONSES_COMPLETE_EXPLORATORY_ONLY';return
  if not d.affordable(rows):r['status']='BUDGET_PAUSED_NO_POST';return
  if a.mode=='preflight':r['status']='READY_NOT_AUTHORIZED';return
  need(a.ledger==d.sha(d.enc(rows)),'LEDGER_DRIFT');r['endpoint_checks']=d.get_routes(root,key,plan)
  for j in range(initial,N):
   e=plan[j];current=scan(root,plan);gate(current)
   if not d.affordable(current):r['status']='BUDGET_PAUSED_NO_POST';break
   wait=INITIAL if j==initial else COOLDOWN;print('COOLDOWN_SECONDS='+str(wait),flush=True);st=time.perf_counter();time.sleep(wait);r['measured_cooldown_seconds']+=time.perf_counter()-st
   current=scan(root,plan);gate(current);need(sum(d.accepted(x) for x in current)==j and current[j]['state']=='UNSENT','QUEUE_DRIFT')
   if not d.affordable(current):r['status']='BUDGET_PAUSED_NO_POST';break
   print('POLICY_POST='+e['instance_id']+' '+e['model']+' '+e['policy'],flush=True);d.post(root,prior,e,key);current=scan(root,plan)
   if current[j].get('transport',{}).get('http')==429:raise RuntimeError('STOP_HTTP_429_NO_REPLAY')
   gate(current);known,reserve,_=d.totals(current);print('ACCEPTED_COUNT='+str(j+1)+' KNOWN_COST_USD='+str(known)+' REMAINING_AFTER_RESERVE_USD='+str(BUDGET-known-reserve),flush=True)
  else:r['status']='V44_108_POLICY_RESPONSES_COMPLETE_EXPLORATORY_ONLY'
 finally:
  report_rows(r,scan(root,plan),initial)

def main(a):
 st=time.perf_counter();cpu=time.process_time();root=a.wp2/'audit_results'/NAME/RID;root.mkdir(parents=True,exist_ok=True);r={'status':'STOP_REVIEW','phase':a.mode,'admission':'EXPLORATORY_ONLY','confirmatory':False,'human_review':'NOT_PERFORMED','source_v43_sha256':PIN,'source_plan_sha256':PLAN,'source_seal_sha256':SEAL,'protocol_sha256':PROTOCOL,'local_artifacts':str(root),'planning_budget_usd':'10','billing_complete':False,'evaluation':'NOT_RUN','native_unrestricted_implemented':False,'new_embedding_posts':0,'new_sip_posts':0,'new_behavioral_test_runs':0,'endpoint_checks':[],'measured_cooldown_seconds':0,'initial_cooldown_seconds':INITIAL,'inter_request_cooldown_seconds':COOLDOWN,'automatic_retries':False,'provider_fallback':False,'provider_context_guaranteed':False}
 try:
  with process_lock(root):execute(a,r,root)
 except BaseException as ex:r['status']='STOP_REVIEW';r['stop']=str(ex) if str(ex).startswith('STOP_') else type(ex).__name__
 r.update(stage_wall_seconds=time.perf_counter()-st,stage_cpu_seconds=time.process_time()-cpu,process_resources=tm.process_resources());a.download.mkdir(parents=True,exist_ok=True);p=a.download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
 with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',d.enc(r))
 print('STATUS='+r['status']);print('SAFE_RESULT='+str(p)+' SHA256='+d.hf(p));print('DISPATCH_READY='+('YES' if r['status']=='READY_NOT_AUTHORIZED' else 'NO'));print('UNSENT_COUNT='+str(r.get('unsent_count',-1)));print('LEDGER_SHA256='+str(r.get('ledger_sha256','NONE')));print('KNOWN_COST_USD='+str(r.get('known_cost_usd','UNKNOWN')))
 return 0 if r['status'] in ('READY_NOT_AUTHORIZED','BUDGET_PAUSED_NO_POST','V44_108_POLICY_RESPONSES_COMPLETE_EXPLORATORY_ONLY') else 44
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);p.add_argument('--mode',choices=['preflight','paid'],required=True);p.add_argument('--auth');p.add_argument('--ledger');raise SystemExit(main(p.parse_args()))
