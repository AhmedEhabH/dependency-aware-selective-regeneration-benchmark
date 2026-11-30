"""Continue untouched groups; quarantine explicit 429 and verified upstream 504. Never retry an old group."""
import argparse, datetime, email.utils, json, os, re, sys, time, urllib.request, urllib.error
from decimal import Decimal
from pathlib import Path
import recover as old
import run19 as r
H=Path(__file__).resolve().parent
AUTH='AUTHORIZE_V19_3_UNSENT_ONLY_KEEP_504_BLOCKED'
CAP=Decimal('0.25')
need=r.need
PINS={'run19.py':'449ded85d2b60a237a9c3ce28c8d10f6a4ed8f73e1f207894614ba5b054b0162','recover.py':'31b9271aad032a3582112ac8415f2ac8509ee15ca306f4d86ac56c5c6bf0f1dd','V19_STOP.zip':'a13d436f9b84345dba7528efec3df0ad359879b61382d2993c7eb2b178c33d21','V19_1_STOP.zip':'d613b14e754071da26cc554e354f539a184b0fea6b83ddd9e60e67595a4e139c'}

PINS['V19_2_STOP.zip']='b1e02d1df32fa669ffdd0e20a435ace034158f2b2c4e4e7f9851bd30ed0cf1a2'

def inspect_attempt(d,s):
 # A known upstream timeout is quarantined, NOT treated as a rejected or unbilled request.
 hp=d/'HTTP_STATUS.json'
 if hp.is_file() and r.load(hp).get('status')==504:
  m=r.load(d/'ATTEMPT_STARTED.json');need(m.get('id')==s['id'] and m.get('request_sha256')==s['request_sha256'] and m.get('max_posts')==1 and m.get('status')=='POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY','504_ATTEMPT_DRIFT')
  need(not any((d/n).exists() for n in ('ACCEPTED.json','PRIVATE_UNIT_VECTORS.json','RESPONSE_HASH.json')),'504_CONFLICT')
  diag=r.load(d/'ERROR_DIAGNOSTIC.json');e=diag.get('error_fields',{})
  need(diag.get('status')==504 and str(e.get('code'))=='504' and e.get('message')=='Worker upstream fetch timed out after 60000ms' and re.fullmatch(r'[a-f0-9]{64}',diag.get('body_sha256','')),'504_DIAGNOSTIC_UNVERIFIED')
  if s['id']=='C0166':need(s['request_sha256']=='9113b821e201ded90be96a9323f3ecc1260c724393a9f372f1bbfe0860d2e570' and len(s['keys'])==1 and s['local_tokens']==12167 and diag['body_sha256']=='7ac430442f73494bfa3972ac88f7acaa410465eba21a449f9dd3166dd7a84f2c','C0166_DRIFT')
  return '504',None
 return old.inspect_attempt(d,s)

def guard(s):return Decimal(s['local_tokens']+16*len(s['keys']))*r.RATE

def scan(base,specs,anchor=True):
 g=base/'groups'; rec=base/'recovery_429';ids={s['id'] for s in specs};need(g.is_dir(),'GROUPS_MISSING');need(all(p.name in ids for p in g.iterdir()),'UNKNOWN_GROUP')
 if rec.exists():need(all(re.fullmatch(r'(C\d{4}|Q\d{2})_R[12]',p.name) and p.name.rsplit('_',1)[0] in ids for p in rec.iterdir()),'UNKNOWN_RECOVERY_GROUP')
 done=[];fresh=[];deferred=[];failed=[];mapping={};original=[];ledger=[]
 for s in specs:
  gid=s['id'];attempts=[g/gid,rec/(gid+'_R1'),rec/(gid+'_R2')];present=[p.exists() for p in attempts];need(present==sorted(present,reverse=True),'ATTEMPT_GAP');n=sum(present);a=None
  for j,d in enumerate(attempts[:n]):
   need(a is None,'REPLAY_AFTER_ACCEPT');need(j==0 or prior_status=='429','REPLAY_AFTER_AMBIGUOUS');status,a=inspect_attempt(d,s);prior_status=status;rel=d.relative_to(base).as_posix();entry={'path':rel,'status':status,'start_sha256':r.hf(d/'ATTEMPT_STARTED.json'),'http_sha256':r.hf(d/'HTTP_STATUS.json')}
   if status in ('429','504'):
    failed.append((s,rel));
    if (d/'ERROR_DIAGNOSTIC.json').exists():entry['diagnostic_sha256']=r.hf(d/'ERROR_DIAGNOSTIC.json')
   else:
    entry['receipt_sha256']=r.hf(d/'ACCEPTED.json');entry['vectors_sha256']=a['vectors_file_sha256'];
    if j==0:original.append(a)
   ledger.append(entry)
  if a is not None:done.append(a);mapping[gid]=attempts[n-1].relative_to(base).as_posix()
  elif n:deferred.append(s)
  else:fresh.append(s)
 if anchor:
  a=original[:64];need([x['id'] for x in a]==[f'C{i:04d}' for i in range(1,65)] and sum(len(x['keys']) for x in a)==2786 and sum(Decimal(x['usage']['cost_usd']) for x in a)==Decimal('0.01035818') and sum(x['usage']['prompt_tokens'] for x in a)==1035818,'ORIGINAL_64_DRIFT')
  need({'groups/C0065','recovery_429/C0065_R1','groups/C0078','groups/C0079'}<={x['path'] for x in ledger if x['status']=='429'},'ORIGINAL_429_HISTORY_DRIFT')
  anchor_ids={f'C{i:04d}' for i in range(1,166)}-{'C0065','C0078','C0079'}
  a=[x for x in original if x['id'] in anchor_ids];need(len(a)==162 and {x['id'] for x in a}==anchor_ids and sum(len(x['keys']) for x in a)==6810 and sum(Decimal(x['usage']['cost_usd']) for x in a)==Decimal('0.02716448') and sum(x['usage']['prompt_tokens'] for x in a)==2716448,'ORIGINAL_162_DRIFT')
  need(any(x['path']=='groups/C0166' and x['status']=='504' for x in ledger),'C0166_QUARANTINE_MISSING')
 return done,fresh,deferred,failed,mapping,ledger

def summarize(state,posts=0):
 done,fresh,deferred,failed,mapping,ledger=state
 cost=sum((Decimal(x['usage']['cost_usd']) for x in done),Decimal(0));reserve=sum((guard(s) for s,p in failed),Decimal(0));remaining=sum((guard(s) for s in fresh+deferred),Decimal(0))
 statuses={x['path']:x['status'] for x in ledger};blocked={s['id'] for s,p in failed if statuses.get(p)=='504'};return {'blocked_504_groups':sorted(blocked),'quarantined_504_attempts':[p for s,p in failed if statuses.get(p)=='504'],'accepted_groups':len(done),'accepted_new_code_units':sum(len(s['keys']) for s in done if s['kind']=='CODE'),'accepted_query_vectors':sum(len(s['keys']) for s in done if s['kind']=='QUERY'),'known_total_embedding_cost_usd':str(cost),'known_accepted_prompt_tokens':sum(s['usage']['prompt_tokens'] for s in done),'unsent_groups':len(fresh),'deferred_groups':[s['id'] for s in deferred if s['id'] not in blocked],'remaining_groups':len(fresh)+len(deferred),'failed_429_attempts':[p for s,p in failed if statuses.get(p)!='504'],'unknown_failed_attempt_cost_possible':bool(failed),'estimated_failed_attempt_reserve_usd':str(reserve),'known_plus_guarded_remaining_and_reserve_usd':str(cost+remaining+reserve),'new_embedding_posts':posts,'next_group':fresh[0]['id'] if fresh else None,'ledger_sha256':r.sha(r.canonical(ledger)),'budget_usd':str(CAP)}

def retry_after(v):
 if not v:return None
 try:return max(0,int(v))
 except (TypeError,ValueError):
  try:
   dt=email.utils.parsedate_to_datetime(v);return max(0,int((dt-datetime.datetime.now(datetime.timezone.utc)).total_seconds())+1)
  except (TypeError,ValueError,OverflowError):return None

def diagnostic(raw,headers,key,status):
 # Never persist headers/auth/raw error bytes. Local-only bounded message; omit suspicious secrets.
 obj={'status':status,'retry_after_sec':retry_after(headers.get('Retry-After')),'body_sha256':r.sha(raw),'body_bytes_read':len(raw),'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 try:
  err=json.loads(raw).get('error',{});meta=err.get('metadata',{});parts={}
  for name,value in [('code',err.get('code')),('message',err.get('message')),('provider_name',meta.get('provider_name')),('provider_raw',meta.get('raw'))]:
   if isinstance(value,(str,int)):
    value=str(value).replace(key,'[REDACTED]');value=re.sub(r'(?i)(?:bearer\s+\S+|sk-[A-Za-z0-9_-]{8,}|api[_ -]?key\s*[:=]\s*\S+)','[REDACTED]',value);parts[name]=value[:2048]
  obj['error_fields']=parts
 except (ValueError,AttributeError,TypeError):pass
 return obj

def dispatch(b,key):
 need(bool(key) and key.encode() not in b,'SECRET_GUARD');req=urllib.request.Request('https://openrouter.ai/api/v1/embeddings',data=b,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST');opener=urllib.request.build_opener(r.NoRedirect(),urllib.request.ProxyHandler({}))
 try:
  with opener.open(req,timeout=180) as response:
   raw=response.read(100*1024*1024+1);need(len(raw)<=100*1024*1024,'RESPONSE_SIZE');return int(response.status),raw,None
 except urllib.error.HTTPError as e:
  status=int(e.code)
  try:raw=e.read(65536);diag=diagnostic(raw,e.headers,key,status)
  except Exception:diag={'status':status,'retry_after_sec':None,'diagnostic_unavailable':True}
  finally:e.close()
  return status,b'',diag
 except urllib.error.URLError:raise RuntimeError('STOP_NETWORK_AMBIGUOUS_NO_REPLAY') from None

def cooldown(base,failed):
 seconds=60
 for s,rel in failed:
  p=base/rel/'ERROR_DIAGNOSTIC.json'
  if not p.exists():continue
  d=r.load(p);w=d.get('retry_after_sec');stamp=d.get('observed_utc')
  if type(w) is int and stamp:
   left=w-(datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(stamp)).total_seconds();seconds=max(seconds,int(left)+1)
 return seconds

def execute(base,specs,state,key,report):
 done,fresh,deferred,failed,mapping,ledger=state;posts=0;consecutive=0;queue=list(fresh);report.update(summarize(state));need(Decimal(report['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'BUDGET_TOO_LOW');wait=cooldown(base,failed);need(wait<=300,'PROVIDER_LONG_COOLDOWN_STOP');time.sleep(wait)
 for s in queue:
  cost=Decimal(report['known_total_embedding_cost_usd']);need(cost+guard(s)+Decimal(report['estimated_failed_attempt_reserve_usd'])<=CAP,'BUDGET_PREPOST_STOP');b=(base/'requests'/(s['id']+'.json')).read_bytes();need(r.sha(b)==s['request_sha256'],'REQUEST_DRIFT');d=base/'groups'/s['id'];d.mkdir(exist_ok=False);r.put(d/'ATTEMPT_STARTED.json',{'id':s['id'],'request_sha256':s['request_sha256'],'status':'POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY','max_posts':1});posts+=1;report.update(new_embedding_posts=posts,unknown_failed_attempt_cost_possible=True,inflight_group=s['id']);print(f'POST={s["id"]} NEW_ONLY {posts}/{len(queue)}',flush=True)
  start=time.monotonic();status,raw,diag=dispatch(b,key);r.put(d/'HTTP_STATUS.json',{'status':status,'latency_sec':time.monotonic()-start})
  if diag is not None:r.put(d/'ERROR_DIAGNOSTIC.json',diag)
  if status==429:
   ledger.append({'path':d.relative_to(base).as_posix(),'status':'429','start_sha256':r.hf(d/'ATTEMPT_STARTED.json'),'http_sha256':r.hf(d/'HTTP_STATUS.json'),'diagnostic_sha256':r.hf(d/'ERROR_DIAGNOSTIC.json') if diag is not None else None})
   failed.append((s,d.relative_to(base).as_posix()));deferred.append(s);fresh.remove(s);consecutive+=1;report.pop('inflight_group',None);report.update(summarize(state,posts));wait=(diag or {}).get('retry_after_sec');report['last_429']={'id':s['id'],'retry_after_sec':wait,'diagnostic_sha256':r.hf(d/'ERROR_DIAGNOSTIC.json') if diag is not None else None};print(f'DEFERRED={s["id"]} HTTP=429 RETRY_AFTER_SEC={wait}',flush=True)
   need(Decimal(report['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'BUDGET_AFTER_429');need(consecutive<2,'CONSECUTIVE_429_STOP');need(wait is None or wait<=300,'PROVIDER_LONG_COOLDOWN_STOP');time.sleep(max(60,wait or 0));continue
  if status==504:
   inspect_attempt(d,s);failed.append((s,d.relative_to(base).as_posix()));deferred.append(s);fresh.remove(s);ledger.append({'path':d.relative_to(base).as_posix(),'status':'504','start_sha256':r.hf(d/'ATTEMPT_STARTED.json'),'http_sha256':r.hf(d/'HTTP_STATUS.json'),'diagnostic_sha256':r.hf(d/'ERROR_DIAGNOSTIC.json')});report.pop('inflight_group',None);report.update(summarize(state,posts));raise RuntimeError('STOP_NEW_504_QUARANTINED_NO_REPLAY')
  need(status==200,'HTTP_NON429_NO_REPLAY');need(key.encode() not in raw,'SECRET_RESPONSE_QUARANTINE');r.put(d/'RESPONSE_HASH.json',{'sha256':r.sha(raw)});v,u=r.validate(raw,s);p=d/'PRIVATE_UNIT_VECTORS.json';r.put(p,{'unit_hashes':s['keys'],'vectors':v});a={**s,'usage':u,'vectors_file_sha256':r.hf(p)};r.put(d/'ACCEPTED.json',a);done.append(a);ledger.append({'path':d.relative_to(base).as_posix(),'status':'accepted','start_sha256':r.hf(d/'ATTEMPT_STARTED.json'),'http_sha256':r.hf(d/'HTTP_STATUS.json'),'receipt_sha256':r.hf(d/'ACCEPTED.json'),'vectors_sha256':a['vectors_file_sha256']});mapping[s['id']]=d.relative_to(base).as_posix();fresh.remove(s);consecutive=0;report.pop('inflight_group',None);report.update(summarize(state,posts));print('ACCEPTED='+s['id']+' COST_USD='+report['known_total_embedding_cost_usd'],flush=True);need(Decimal(report['known_total_embedding_cost_usd'])<=CAP,'REPORTED_BUDGET_EXCEEDED');need(Decimal(report['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'BUDGET_REMAINDER');time.sleep(8)
 # Rescan from disk for accurate ledger and completion; no old rejected groups dispatched here.
 state=scan(base,specs);report.update(summarize(state,posts));finish(base,state,report)

def finish(base,state,report):
 done,fresh,deferred,failed,mapping,ledger=state
 if fresh or deferred:report['status']='UNSENT_COMPLETE_QUARANTINE_REVIEW_REQUIRED' if not fresh else 'RECOVERY_READY';return
 need(len(done)==266 and report['accepted_new_code_units']==10068 and report['accepted_query_vectors']==10,'FINAL_COVERAGE');obj={'seal_sha256':old.SEAL,'accepted_group_paths':mapping,'failed_429_attempts':[p for s,p in failed]};p=base/'RECOVERY_ACCEPTED_MAPPING.json'
 if p.exists():need(r.load(p)==obj,'MAPPING_DRIFT')
 else:r.put(p,obj)
 report.update(status='EMBEDDINGS_COMPLETE_DEVELOPMENT_ONLY',accepted_mapping_sha256=r.hf(p),accepted_mapping=str(p),accepted_usage_receipts_complete=True)

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=Path,required=True);ap.add_argument('--download',type=Path,required=True);ap.add_argument('--execute',action='store_true');ap.add_argument('--auth',default='');ap.add_argument('--ledger',default='');a=ap.parse_args();base=a.wp2/old.BASE;lock=base/'SESSION.lock';acquired=False;report={'status':'STOP_REVIEW','new_embedding_posts':0,'new_model_posts':0,'repair_e2e':'NOT_RUN','confirmatory':False,'admission':'DEVELOPMENT_ONLY','billing_complete':False,'seal_sha256':old.SEAL,'local_artifacts':str(base)}
 try:
  for n,h in PINS.items():need(r.hf(H/n)==h,'SOURCE_OR_RECEIPT_DRIFT')
  r.write(lock,b'V19.3');acquired=True;specs=old.verify_seal(base);state=scan(base,specs);report.update(summarize(state));need(Decimal(report['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'BUDGET_TOO_LOW')
  if a.execute:
   key=os.environ.get('OPENROUTER_API_KEY','').strip();need(key and a.auth==AUTH and a.ledger==report['ledger_sha256'] and state[1],'AUTH_OR_LEDGER_DRIFT');execute(base,specs,state,key,report)
  else:
   need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_IN_PREFLIGHT');finish(base,state,report);print('NEXT_GROUP='+str(report['next_group'] or 'NONE'),flush=True);print('LEDGER_SHA256='+report['ledger_sha256'],flush=True)
 except BaseException as e:
  report['status']='STOP_REVIEW';report['stop']=str(e) if re.fullmatch(r'STOP_[A-Z0-9_]+',str(e)) else type(e).__name__
  if acquired and 'specs' in locals():
   try:report.update(summarize(scan(base,specs),report['new_embedding_posts']));report.pop('inflight_group',None);report['ledger_rescan']='VERIFIED'
   except Exception:report['ledger_rescan']='BLOCKED_OR_UNRESOLVED';report['ledger_sha256']=None;report['unsent_groups']=None
 finally:
  if acquired:lock.unlink()
  r.NAME=H.name;r.report_zip(a,report)
 return 0 if report['status'] in ('RECOVERY_READY','UNSENT_COMPLETE_QUARANTINE_REVIEW_REQUIRED','EMBEDDINGS_COMPLETE_DEVELOPMENT_ONLY') else 23
if __name__=='__main__':sys.exit(main())
