"""One explicitly authorized C0166 retry; old 504 remains a billing uncertainty."""
import argparse, math, os, re, sys, time
from decimal import Decimal
from pathlib import Path
import finish429 as previous
r=previous.r
prev=previous.prev
old=previous.old
need=r.need
H=Path(__file__).resolve().parent
AUTH='AUTHORIZE_C0166_ONE_RETRY_POSSIBLE_DUPLICATE_CHARGE'
BASELINE='3f70d47a26225b582ece9813936bf7c00af67fafbeb6fc501bdf33f372d632d7'
REQUEST='9113b821e201ded90be96a9323f3ecc1260c724393a9f372f1bbfe0860d2e570'
REL='recovery_504/C0166_R1'
CAP=Decimal('0.25')
PINS={**previous.PINS,'finish429.py':'e3b34df796ab13c16a05b05b4a365878b4e7d5e306e983c4e55c81686ce52548','V19_4_STOP.zip':'faab7bfa5374a2131682fa519ec617c5b9fabbadcfdaf2191cf1ffffd9146131'}

def baseline(base,specs):
 state=previous.scan(base,specs);out=previous.summary(state)
 need(out['ledger_sha256']==BASELINE and out['accepted_groups']==265 and out['accepted_new_code_units']==10067 and out['accepted_query_vectors']==10 and out['known_total_embedding_cost_usd']=='0.04142079' and out['known_accepted_prompt_tokens']==4142079 and out['blocked_504_groups']==['C0166'] and out['deferred_groups']==[] and out['unsent_groups']==0 and out['remaining_groups']==1,'V19_4_BASELINE_DRIFT')
 need(len(state[2])==1 and state[2][0]['id']=='C0166','WRONG_TARGET')
 s=state[2][0];need(s['kind']=='CODE' and len(s['keys'])==1 and s['local_tokens']==12167 and s['request_sha256']==REQUEST,'C0166_SPEC_DRIFT')
 return state,s

def inspect(base,s):
 root=base/'recovery_504';d=base/REL
 if not root.exists():return 'NOT_ATTEMPTED',None,None
 need(root.is_dir() and set(p.name for p in root.iterdir())<={'C0166_R1'},'UNEXPECTED_504_RECOVERY')
 if not d.exists():return 'NOT_ATTEMPTED',None,None
 # Any prior attempt directory, including an incomplete write, forbids a new POST.
 try:
  m=r.load(d/'ATTEMPT_STARTED.json');need(m=={'id':s['id'],'request_sha256':s['request_sha256'],'status':'POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY','max_posts':1,'authorization':AUTH},'RECOVERY_MARKER_DRIFT')
  hp=d/'HTTP_STATUS.json';status=r.load(hp)['status']
  entry={'path':REL,'status':str(status),'start_sha256':r.hf(d/'ATTEMPT_STARTED.json'),'http_sha256':r.hf(hp)}
  if status!=200:
   need(not any((d/n).exists() for n in ('ACCEPTED.json','PRIVATE_UNIT_VECTORS.json','RESPONSE_HASH.json')),'RECOVERY_CONFLICT')
   if (d/'ERROR_DIAGNOSTIC.json').is_file():entry['diagnostic_sha256']=r.hf(d/'ERROR_DIAGNOSTIC.json')
   return 'REJECTED_NO_REPLAY',None,entry
  _,a=old.inspect_attempt(d,s);v=r.load(d/'PRIVATE_UNIT_VECTORS.json');need(v['unit_hashes']==s['keys'] and len(v['vectors'])==1 and len(v['vectors'][0])==4096 and all(type(x) in (int,float) and math.isfinite(x) for x in v['vectors'][0]) and any(v['vectors'][0]),'RECOVERY_VECTOR_CONTRACT')
  need(re.fullmatch(r'[a-f0-9]{64}',r.load(d/'RESPONSE_HASH.json')['sha256']),'RECOVERY_RESPONSE_HASH')
  entry.update(status='accepted',receipt_sha256=r.hf(d/'ACCEPTED.json'),vectors_sha256=a['vectors_file_sha256']);return 'ACCEPTED',a,entry
 except Exception:return 'UNRESOLVED_NO_REPLAY',None,None

def snapshot(base,state,s,report):
 out=previous.summary(state,report.get('new_embedding_posts',0));status,a,entry=inspect(base,s);report.update(out);report.update(C0166_recovery_status=status,original_504_billing_unresolved=True,original_ledger_sha256=BASELINE,billing_complete=False,remaining_local_estimate_usd=str(Decimal(s['local_tokens'])*r.RATE),new_retry_posts_max=int(status=='NOT_ATTEMPTED'),C0166_policy='ONE_EXPLICIT_AUTHORIZED_RETRY_ONLY')
 if entry:report['ledger_sha256']=r.sha(r.canonical(state[5]+[entry]))
 if status=='ACCEPTED':
  cost=Decimal(out['known_total_embedding_cost_usd'])+Decimal(a['usage']['cost_usd']);reserve=Decimal(out['estimated_failed_attempt_reserve_usd']);report.update(accepted_groups=266,accepted_new_code_units=10068,accepted_query_vectors=10,remaining_groups=0,remaining_code_units=0,blocked_504_groups=[],known_total_embedding_cost_usd=str(cost),known_accepted_prompt_tokens=out['known_accepted_prompt_tokens']+a['usage']['prompt_tokens'],known_plus_guarded_remaining_and_reserve_usd=str(cost+reserve),remaining_local_estimate_usd='0',accepted_usage_receipts_complete=True)
 elif status!='NOT_ATTEMPTED':
  report['known_plus_guarded_remaining_and_reserve_usd']=str(Decimal(out['known_plus_guarded_remaining_and_reserve_usd'])+prev.guard(s));report['additional_failed_attempt_cost_unknown']=True
 return status

def finalize(base,state,s,report):
 need(snapshot(base,state,s,report)=='ACCEPTED','NO_ACCEPTED_RECOVERY')
 mapping={**state[4],s['id']:REL};need(len(mapping)==266,'MAPPING_COVERAGE')
 obj={'seal_sha256':old.SEAL,'accepted_group_paths':mapping,'failed_429_attempts':report['failed_429_attempts'],'quarantined_504_attempts':report['quarantined_504_attempts'],'billing_complete':False,'ledger_sha256':report['ledger_sha256']}
 p=base/'RECOVERY_ACCEPTED_MAPPING.json'
 if p.exists():need(r.load(p)==obj,'MAPPING_DRIFT')
 else:r.put(p,obj)
 report.update(status='EMBEDDINGS_COMPLETE_DEVELOPMENT_ONLY_BILLING_PENDING',accepted_mapping_sha256=r.hf(p),accepted_mapping=str(p))

def execute(base,state,s,key,report):
 need(snapshot(base,state,s,report)=='NOT_ATTEMPTED','NO_REPLAY');need(not (base/'RECOVERY_ACCEPTED_MAPPING.json').exists(),'MAPPING_EXISTS');need(Decimal(report['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'BUDGET_TOO_LOW')
 b=(base/'requests'/'C0166.json').read_bytes();need(r.sha(b)==s['request_sha256'],'REQUEST_DRIFT');need(key and key.encode() not in b,'SECRET_GUARD')
 wait=prev.cooldown(base,state[3]);need(wait<=300,'PROVIDER_LONG_COOLDOWN_STOP');time.sleep(wait)
 d=base/REL;d.parent.mkdir(exist_ok=True);d.mkdir(exist_ok=False)
 r.put(d/'ATTEMPT_STARTED.json',{'id':s['id'],'request_sha256':s['request_sha256'],'status':'POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY','max_posts':1,'authorization':AUTH})
 report.update(new_embedding_posts=1,inflight_group='C0166');print('POST=C0166 EXPLICIT_504_RISK_ACCEPTED 1/1',flush=True)
 start=time.monotonic();status,raw,diag=prev.dispatch(b,key);r.put(d/'HTTP_STATUS.json',{'status':status,'latency_sec':time.monotonic()-start})
 if diag is not None:r.put(d/'ERROR_DIAGNOSTIC.json',diag)
 need(status==200,'HTTP_'+str(status)+'_NO_REPLAY');need(key.encode() not in raw,'SECRET_RESPONSE_QUARANTINE');r.put(d/'RESPONSE_HASH.json',{'sha256':r.sha(raw)});v,u=r.validate(raw,s);p=d/'PRIVATE_UNIT_VECTORS.json';r.put(p,{'unit_hashes':s['keys'],'vectors':v});r.put(d/'ACCEPTED.json',{**s,'usage':u,'vectors_file_sha256':r.hf(p)})
 report.pop('inflight_group',None);finalize(base,state,s,report);need(Decimal(report['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'REPORTED_BUDGET_EXCEEDED')

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=Path,required=True);ap.add_argument('--download',type=Path,required=True);ap.add_argument('--execute',action='store_true');ap.add_argument('--auth',default='');ap.add_argument('--ledger',default='');a=ap.parse_args();base=a.wp2/old.BASE;lock=base/'SESSION.lock';acquired=False;report={'status':'STOP_REVIEW','new_embedding_posts':0,'new_model_posts':0,'repair_e2e':'NOT_RUN','confirmatory':False,'admission':'DEVELOPMENT_ONLY','billing_complete':False,'seal_sha256':old.SEAL,'local_artifacts':str(base)}
 try:
  for n,h in PINS.items():need(r.hf(H/n)==h,'SOURCE_OR_RECEIPT_DRIFT')
  r.write(lock,b'V19.5');acquired=True;specs=old.verify_seal(base);state,s=baseline(base,specs);status=snapshot(base,state,s,report)
  if a.execute:
   key=os.environ.get('OPENROUTER_API_KEY','').strip();need(key and a.auth==AUTH and a.ledger==BASELINE and status=='NOT_ATTEMPTED','AUTH_OR_LEDGER_DRIFT');execute(base,state,s,key,report)
  else:
   need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_IN_PREFLIGHT')
   if status=='ACCEPTED':finalize(base,state,s,report)
   elif status=='NOT_ATTEMPTED':
    need(not (base/'RECOVERY_ACCEPTED_MAPPING.json').exists(),'MAPPING_EXISTS');need(Decimal(report['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'BUDGET_TOO_LOW');report['status']='ONE_RETRY_RISK_AUTH_REQUIRED';print('ELIGIBLE_COUNT=1',flush=True);print('LEDGER_SHA256='+BASELINE,flush=True)
   else:report['status']='PRIOR_RECOVERY_NO_REPLAY_REVIEW_REQUIRED'
 except BaseException as e:
  report['status']='STOP_REVIEW';report['stop']=str(e) if re.fullmatch(r'STOP_[A-Z0-9_]+',str(e)) else type(e).__name__
  if acquired and 'state' in locals():
   posts=report['new_embedding_posts']
   try:snapshot(base,state,s,report);report['new_embedding_posts']=posts
   except Exception:report['ledger_rescan']='BLOCKED_OR_UNRESOLVED'
 finally:
  if acquired:lock.unlink()
  r.NAME=H.name;r.report_zip(a,report)
 return 0 if report['status'] in ('ONE_RETRY_RISK_AUTH_REQUIRED','EMBEDDINGS_COMPLETE_DEVELOPMENT_ONLY_BILLING_PENDING') else 23
if __name__=='__main__':sys.exit(main())
