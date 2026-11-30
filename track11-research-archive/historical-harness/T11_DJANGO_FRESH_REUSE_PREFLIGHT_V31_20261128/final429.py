"""One final exact-request retry after explicit Model busy; no further replay."""
import argparse, datetime, math, os, re, sys, time
from pathlib import Path
from decimal import Decimal
import finish504 as prior
r=prior.r; prev=prior.prev; need=r.need; H=Path(__file__).resolve().parent
AUTH='AUTHORIZE_C0166_FINAL_RETRY_BILLING_RISK'
BASELINE='fd1084e3f7c3cae2f400897d638e7d709bf081cc90dab0438a233f225df5cfe2'
REL='recovery_final429/C0166_R2'; CAP=Decimal('0.25')
PINS={**prior.PINS,'finish504.py':'342d6594859fe2fa131bc8f5bda980a0ebdb6d7fc41067b5e4cc86916285dc55','V19_5_STOP.zip':'7a998c2b0ccae04b623f3fe76551762db6ef1d9873f60044ed167c7407ef8a60'}

def baseline(base,specs):
 state,s=prior.baseline(base,specs)
 status,a,entry=prior.inspect(base,s)
 need(status=='REJECTED_NO_REPLAY' and a is None and entry is not None and entry['status']=='429','PRIOR_429_UNVERIFIED')
 need(r.sha(r.canonical(state[5]+[entry]))==BASELINE,'V19_5_LEDGER_DRIFT')
 diag=r.load(base/prior.REL/'ERROR_DIAGNOSTIC.json')
 need(diag['status']==429 and diag['body_sha256']=='e6561bcd17e1eaa70a8d5fbf0d96e798ad964289f647982560ce68aaa29632ae' and diag['error_fields']=={'code':'429','message':'HTTP 429: Model busy, retry later'} and diag['observed_utc']=='2026-11-26T15:45:22.811083+00:00' and diag['retry_after_sec'] is None,'PRIOR_BUSY_DIAGNOSTIC_DRIFT')
 return state,s,entry,diag

def inspect(base,s):
 root=base/'recovery_final429';d=base/REL
 if not root.exists():return 'NOT_ATTEMPTED',None,None
 need(root.is_dir() and {p.name for p in root.iterdir()}<={'C0166_R2'},'UNEXPECTED_FINAL_ATTEMPT')
 if not d.exists():return 'NOT_ATTEMPTED',None,None
 try:
  need(r.load(d/'ATTEMPT_STARTED.json')==marker(s),'FINAL_MARKER_DRIFT')
  status=r.load(d/'HTTP_STATUS.json')['status'];entry={'path':REL,'status':str(status),'start_sha256':r.hf(d/'ATTEMPT_STARTED.json'),'http_sha256':r.hf(d/'HTTP_STATUS.json')}
  if status!=200:
   need(not any((d/n).exists() for n in ('ACCEPTED.json','PRIVATE_UNIT_VECTORS.json','RESPONSE_HASH.json')),'FINAL_CONFLICT')
   if (d/'ERROR_DIAGNOSTIC.json').exists():entry['diagnostic_sha256']=r.hf(d/'ERROR_DIAGNOSTIC.json')
   return 'REJECTED_NO_REPLAY',None,entry
  _,a=prior.old.inspect_attempt(d,s);v=r.load(d/'PRIVATE_UNIT_VECTORS.json')
  need(v['unit_hashes']==s['keys'] and len(v['vectors'])==1 and len(v['vectors'][0])==4096 and all(type(x) in (float,int) and math.isfinite(x) for x in v['vectors'][0]) and any(v['vectors'][0]),'FINAL_VECTOR_CONTRACT')
  need(re.fullmatch(r'[a-f0-9]{64}',r.load(d/'RESPONSE_HASH.json')['sha256']),'FINAL_RESPONSE_HASH')
  entry.update(status='accepted',receipt_sha256=r.hf(d/'ACCEPTED.json'),vectors_sha256=a['vectors_file_sha256']);return 'ACCEPTED',a,entry
 except Exception:return 'UNRESOLVED_NO_REPLAY',None,None

def marker(s):return {'id':s['id'],'request_sha256':s['request_sha256'],'status':'POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY','max_posts':1,'authorization':AUTH}

def snapshot(base,state,s,prior_entry,report):
 out=prior.previous.summary(state,report.get('new_embedding_posts',0));status,a,entry=inspect(base,s);report.update(out)
 reserve=Decimal(out['estimated_failed_attempt_reserve_usd'])+prev.guard(s);cost=Decimal(out['known_total_embedding_cost_usd']);remaining=prev.guard(s)
 failed=out['failed_429_attempts']+[prior.REL];other=[]
 if status=='ACCEPTED':
  cost+=Decimal(a['usage']['cost_usd']);remaining=Decimal(0);report.update(accepted_groups=266,accepted_new_code_units=10068,accepted_query_vectors=10,remaining_groups=0,remaining_code_units=0,blocked_504_groups=[],known_accepted_prompt_tokens=out['known_accepted_prompt_tokens']+a['usage']['prompt_tokens'],accepted_usage_receipts_complete=True)
 elif status!='NOT_ATTEMPTED':
  reserve+=prev.guard(s)
  if entry and entry['status']=='429':failed.append(REL)
  else:other.append(REL)
  remaining=Decimal(0) # no additional POST authorized
 ledger=state[5]+[prior_entry]+([entry] if entry else [])
 report.update(C0166_policy='FINAL_EXPLICIT_RETRY_ONLY',C0166_recovery_status=status,original_504_billing_unresolved=True,billing_complete=False,failed_429_attempts=failed,additional_unresolved_attempts=other,unknown_failed_attempt_cost_possible=True,estimated_failed_attempt_reserve_usd=str(reserve),known_total_embedding_cost_usd=str(cost),known_plus_guarded_remaining_and_reserve_usd=str(cost+reserve+remaining),new_retry_posts_max=int(status=='NOT_ATTEMPTED'),remaining_local_estimate_usd='0' if status=='ACCEPTED' else '0.00012167',ledger_sha256=r.sha(r.canonical(ledger)) if status!='UNRESOLVED_NO_REPLAY' else None,original_ledger_sha256=BASELINE)
 return status

def finalize(base,state,s,prior_entry,report):
 need(snapshot(base,state,s,prior_entry,report)=='ACCEPTED','NO_ACCEPTED_FINAL')
 mapping={**state[4],s['id']:REL};need(len(mapping)==266,'MAPPING_COVERAGE')
 obj={'seal_sha256':prior.old.SEAL,'accepted_group_paths':mapping,'failed_429_attempts':report['failed_429_attempts'],'quarantined_504_attempts':report['quarantined_504_attempts'],'billing_complete':False,'ledger_sha256':report['ledger_sha256']}
 p=base/'RECOVERY_ACCEPTED_MAPPING.json'
 if p.exists():need(r.load(p)==obj,'MAPPING_DRIFT')
 else:r.put(p,obj)
 report.update(status='EMBEDDINGS_COMPLETE_DEVELOPMENT_ONLY_BILLING_PENDING',accepted_mapping_sha256=r.hf(p),accepted_mapping=str(p))

def cooldown(diag,now=None):
 now=now or datetime.datetime.now(datetime.timezone.utc);stamp=datetime.datetime.fromisoformat(diag['observed_utc']);elapsed=(now-stamp).total_seconds();need(elapsed>=0,'CLOCK_BEFORE_PRIOR_ATTEMPT');return max(0,math.ceil(900-elapsed))

def execute(base,state,s,prior_entry,diag,key,report):
 need(snapshot(base,state,s,prior_entry,report)=='NOT_ATTEMPTED','NO_REPLAY');need(not (base/'RECOVERY_ACCEPTED_MAPPING.json').exists(),'MAPPING_EXISTS');need(Decimal(report['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'BUDGET_TOO_LOW')
 b=(base/'requests/C0166.json').read_bytes();need(r.sha(b)==s['request_sha256'],'REQUEST_DRIFT');need(key and key.encode() not in b,'SECRET_GUARD')
 wait=max(cooldown(diag),prev.cooldown(base,state[3]));need(wait<=900,'COOLDOWN_TOO_LONG');print(f'COOLDOWN_SECONDS={wait}',flush=True);time.sleep(wait)
 d=base/REL;d.parent.mkdir(exist_ok=True);d.mkdir(exist_ok=False);r.put(d/'ATTEMPT_STARTED.json',marker(s));report.update(new_embedding_posts=1,inflight_group='C0166');print('POST=C0166 FINAL_EXPLICIT_RETRY 1/1',flush=True)
 start=time.monotonic();status,raw,diagnostic=prev.dispatch(b,key);r.put(d/'HTTP_STATUS.json',{'status':status,'latency_sec':time.monotonic()-start})
 if diagnostic is not None:r.put(d/'ERROR_DIAGNOSTIC.json',diagnostic)
 need(status==200,'HTTP_'+str(status)+'_NO_REPLAY');need(key.encode() not in raw,'SECRET_RESPONSE_QUARANTINE');r.put(d/'RESPONSE_HASH.json',{'sha256':r.sha(raw)});v,u=r.validate(raw,s);p=d/'PRIVATE_UNIT_VECTORS.json';r.put(p,{'unit_hashes':s['keys'],'vectors':v});r.put(d/'ACCEPTED.json',{**s,'usage':u,'vectors_file_sha256':r.hf(p)})
 report.pop('inflight_group',None);finalize(base,state,s,prior_entry,report);need(Decimal(report['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'REPORTED_BUDGET_EXCEEDED')

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=Path,required=True);ap.add_argument('--download',type=Path,required=True);ap.add_argument('--execute',action='store_true');ap.add_argument('--auth',default='');ap.add_argument('--ledger',default='');a=ap.parse_args();base=a.wp2/prior.old.BASE;lock=base/'SESSION.lock';acquired=False;report={'status':'STOP_REVIEW','new_embedding_posts':0,'new_model_posts':0,'repair_e2e':'NOT_RUN','confirmatory':False,'admission':'DEVELOPMENT_ONLY','billing_complete':False,'seal_sha256':prior.old.SEAL,'local_artifacts':str(base)}
 try:
  for n,h in PINS.items():need(r.hf(H/n)==h,'SOURCE_OR_RECEIPT_DRIFT')
  r.write(lock,b'V19.6');acquired=True;specs=prior.old.verify_seal(base);state,s,entry,diag=baseline(base,specs);status=snapshot(base,state,s,entry,report)
  if a.execute:
   key=os.environ.get('OPENROUTER_API_KEY','').strip();need(key and a.auth==AUTH and a.ledger==BASELINE and status=='NOT_ATTEMPTED','AUTH_OR_LEDGER_DRIFT');execute(base,state,s,entry,diag,key,report)
  else:
   need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_IN_PREFLIGHT')
   if status=='ACCEPTED':finalize(base,state,s,entry,report)
   elif status=='NOT_ATTEMPTED':
    need(not (base/'RECOVERY_ACCEPTED_MAPPING.json').exists(),'MAPPING_EXISTS');need(Decimal(report['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'BUDGET_TOO_LOW');report.update(status='FINAL_RETRY_AUTH_REQUIRED',cooldown_seconds_remaining=cooldown(diag));print('ELIGIBLE_COUNT=1',flush=True);print('LEDGER_SHA256='+BASELINE,flush=True)
   else:report['status']='FINAL_ATTEMPT_EXHAUSTED_NO_REPLAY'
 except BaseException as e:
  report['status']='STOP_REVIEW';report['stop']=str(e) if re.fullmatch(r'STOP_[A-Z0-9_]+',str(e)) else type(e).__name__
  if acquired and 'entry' in locals():
   try:snapshot(base,state,s,entry,report)
   except Exception:report['ledger_rescan']='BLOCKED_OR_UNRESOLVED';report['ledger_sha256']=None
 finally:
  if acquired:lock.unlink()
  r.NAME=H.name;r.report_zip(a,report)
 return 0 if report['status'] in ('FINAL_RETRY_AUTH_REQUIRED','EMBEDDINGS_COMPLETE_DEVELOPMENT_ONLY_BILLING_PENDING') else 23
if __name__=='__main__':sys.exit(main())
