"""Five explicitly rejected 429 groups only. The ambiguous C0166 stays blocked."""
import argparse, os, re, sys, time, zipfile
from pathlib import Path
from decimal import Decimal
import resume19_3 as prev
import run19 as r
import recover as old
H=Path(__file__).resolve().parent
AUTH='AUTHORIZE_V19_4_FIVE_429_ONLY'
CAP=Decimal('0.25')
BASELINE_LEDGER='bff42e9056102acd46b21575fece2b790437c3a6d0dcf041f44be8062784c1d5'
TARGET={'C0065':'R2','C0078':'R1','C0079':'R1','C0173':'R1','C0184':'R1'}
PINS={**prev.PINS,'resume19_3.py':'d36549028d53ed0fa969ee356ceb930dcd5a944cec65e25c3328c9705de9eafe','V19_3_STOP.zip':'73ceeb949128597d135b729bf05f4589c3e9835989e0bdf661424478a8738c20'}
need=r.need

def verify_baseline(state,specs):
 done,fresh,deferred,failed,mapping,ledger=state
 baseline_paths={f'groups/{s["id"]}' for s in specs}|{'recovery_429/C0065_R1'}
 new_paths={f'recovery_429/{i}_{suffix}' for i,suffix in TARGET.items()}
 need(not fresh,'UNSENT_NOT_COMPLETE')
 need(all(x['path'] in baseline_paths|new_paths for x in ledger),'UNEXPECTED_NEW_ATTEMPT')
 orig=[x for x in ledger if x['path'] in baseline_paths]
 need(len(orig)==267 and {x['path'] for x in orig}==baseline_paths and r.sha(r.canonical(orig))==BASELINE_LEDGER,'BASELINE_LEDGER_DRIFT')
 expected_done={s['id'] for s in specs}-set(TARGET)-{'C0166'}
 a=[x for x in done if x['id'] in expected_done]
 need(len(a)==260 and {x['id'] for x in a}==expected_done and sum(len(x['keys']) for x in a if x['kind']=='CODE')==9990 and sum(len(x['keys']) for x in a if x['kind']=='QUERY')==10 and sum(Decimal(x['usage']['cost_usd']) for x in a)==Decimal('0.04076974') and sum(x['usage']['prompt_tokens'] for x in a)==4076974,'BASELINE_ACCEPTED_DRIFT')
 need(sum(len(s['keys']) for s in specs if s['id'] in TARGET)==77 and sum(len(s['keys']) for s in specs if s['id']=='C0166')==1,'MISSING_UNIT_DRIFT')
 need(any(x['path']=='groups/C0166' and x['status']=='504' for x in orig),'C0166_NOT_QUARANTINED')

def queue_for(state):
 done,fresh,deferred,failed,mapping,ledger=state
 seen={x['path']:x['status'] for x in ledger};q=[]
 for s in deferred:
  gid=s['id']
  if gid not in TARGET:continue
  path=f'recovery_429/{gid}_{TARGET[gid]}'
  if path in seen:continue # one new attempt per group, even across invocations
  prior=f'groups/{gid}' if TARGET[gid]=='R1' else f'recovery_429/{gid}_R1'
  need(seen.get(prior)=='429','NOT_EXPLICIT_429')
  q.append((s,path))
 return q

def scan(base,specs):
 state=prev.scan(base,specs);verify_baseline(state,specs);return state

def summary(state,posts=0):
 out=prev.summarize(state,posts);q=queue_for(state);out.update(eligible_429_retry_groups=[s['id'] for s,p in q],new_retry_posts_max=len(q),remaining_code_units=10068-out['accepted_new_code_units'],C0166_policy='NO_REPLAY_BILLING_UNRESOLVED');return out

def execute(base,specs,state,key,report):
 queue=queue_for(state);posts=0;need(queue,'NO_ELIGIBLE_429');need(Decimal(summary(state)['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'BUDGET_TOO_LOW')
 wait=prev.cooldown(base,state[3]);need(wait<=300,'PROVIDER_LONG_COOLDOWN_STOP');time.sleep(wait);consecutive=0
 for s,rel in queue:
  out=summary(state,posts);need(Decimal(out['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'BUDGET_PREPOST_STOP')
  need((s,rel) in queue_for(state),'NO_REPLAY');b=(base/'requests'/(s['id']+'.json')).read_bytes();need(r.sha(b)==s['request_sha256'],'REQUEST_DRIFT')
  d=base/rel;d.parent.mkdir(exist_ok=True);d.mkdir(exist_ok=False)
  r.put(d/'ATTEMPT_STARTED.json',{'id':s['id'],'request_sha256':s['request_sha256'],'status':'POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY','max_posts':1})
  posts+=1;report.update(new_embedding_posts=posts,inflight_group=s['id']);print(f'POST={s["id"]} EXPLICIT_429_RETRY {posts}/{len(queue)}',flush=True)
  start=time.monotonic();status,raw,diag=prev.dispatch(b,key);r.put(d/'HTTP_STATUS.json',{'status':status,'latency_sec':time.monotonic()-start})
  if diag is not None:r.put(d/'ERROR_DIAGNOSTIC.json',diag)
  if status==200:
   need(key.encode() not in raw,'SECRET_RESPONSE_QUARANTINE');r.put(d/'RESPONSE_HASH.json',{'sha256':r.sha(raw)});v,u=r.validate(raw,s);p=d/'PRIVATE_UNIT_VECTORS.json';r.put(p,{'unit_hashes':s['keys'],'vectors':v});r.put(d/'ACCEPTED.json',{**s,'usage':u,'vectors_file_sha256':r.hf(p)});consecutive=0
  elif status==429:consecutive+=1
  elif status==504:prev.inspect_attempt(d,s)
  else:raise RuntimeError('STOP_HTTP_NON429_NO_REPLAY')
  state=scan(base,specs);report.pop('inflight_group',None);report.update(summary(state,posts));need(Decimal(report['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'BUDGET_AFTER_POST')
  if status==200:
   print('ACCEPTED='+s['id']+' COST_USD='+report['known_total_embedding_cost_usd'],flush=True);time.sleep(8)
  elif status==429:
   wait=(diag or {}).get('retry_after_sec');print(f'DEFERRED={s["id"]} HTTP=429 RETRY_AFTER_SEC={wait}',flush=True);need(consecutive<2,'CONSECUTIVE_429_STOP');need(wait is None or wait<=300,'PROVIDER_LONG_COOLDOWN_STOP');time.sleep(max(60,wait or 0))
  else:raise RuntimeError('STOP_NEW_504_QUARANTINED_NO_REPLAY')
 report['status']='429_PASS_REVIEW_REQUIRED' if report['remaining_code_units']==1 else '429_PASS_INCOMPLETE_REVIEW_REQUIRED'

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=Path,required=True);ap.add_argument('--download',type=Path,required=True);ap.add_argument('--execute',action='store_true');ap.add_argument('--auth',default='');ap.add_argument('--ledger',default='');a=ap.parse_args();base=a.wp2/old.BASE;lock=base/'SESSION.lock';acquired=False
 report={'status':'STOP_REVIEW','new_embedding_posts':0,'new_model_posts':0,'repair_e2e':'NOT_RUN','confirmatory':False,'admission':'DEVELOPMENT_ONLY','billing_complete':False,'seal_sha256':old.SEAL,'local_artifacts':str(base)}
 try:
  for n,h in PINS.items():need(r.hf(H/n)==h,'SOURCE_OR_RECEIPT_DRIFT')
  r.write(lock,b'V19.4');acquired=True;specs=old.verify_seal(base);state=scan(base,specs);report.update(summary(state));need(Decimal(report['known_plus_guarded_remaining_and_reserve_usd'])<=CAP,'BUDGET_TOO_LOW')
  if a.execute:
   key=os.environ.get('OPENROUTER_API_KEY','').strip();need(key and a.auth==AUTH and a.ledger==report['ledger_sha256'],'AUTH_OR_LEDGER_DRIFT');execute(base,specs,state,key,report)
  else:
   need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_IN_PREFLIGHT');report['status']='RECOVERY_READY' if queue_for(state) else 'NO_ELIGIBLE_RETRY_REVIEW_REQUIRED';print('ELIGIBLE_COUNT='+str(len(queue_for(state))),flush=True);print('LEDGER_SHA256='+report['ledger_sha256'],flush=True)
 except BaseException as e:
  report['status']='STOP_REVIEW';report['stop']=str(e) if re.fullmatch(r'STOP_[A-Z0-9_]+',str(e)) else type(e).__name__
  if acquired and 'specs' in locals():
   try:report.update(summary(scan(base,specs),report['new_embedding_posts']));report.pop('inflight_group',None);report['ledger_rescan']='VERIFIED'
   except Exception:report['ledger_rescan']='BLOCKED_OR_UNRESOLVED';report['ledger_sha256']=None
 finally:
  if acquired:lock.unlink()
  r.NAME=H.name;r.report_zip(a,report)
 return 0 if report['status'] in ('RECOVERY_READY','NO_ELIGIBLE_RETRY_REVIEW_REQUIRED','429_PASS_REVIEW_REQUIRED','429_PASS_INCOMPLETE_REVIEW_REQUIRED') else 23
if __name__=='__main__':sys.exit(main())
