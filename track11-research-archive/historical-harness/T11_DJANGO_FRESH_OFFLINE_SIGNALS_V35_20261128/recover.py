"""Resume frozen V19. Only explicit HTTP 429 retries; preserve every attempt."""
import argparse, os, re, sys, time, json, zipfile, uuid
from pathlib import Path
from decimal import Decimal
import run19 as r
H=Path(__file__).resolve().parent
SEAL='bcecb0583c6a79c3c5a944ec093e134bb1b0a5a1374503bc6613dd74d28d4fbc'
AUTH='AUTHORIZE_V19_1_429_RECOVERY'
BASE='audit_results/T11_DJANGO_EMBEDDING_EXECUTION_V19_20261126/sealed_6524e87aad24'
need=r.need

def verify_seal(base):
 p=base/'SEALED_PLAN.json';need(r.hf(p)==SEAL,'SEAL_DRIFT');s=r.load(p);specs=s['requests']
 need(s['status']=='SEALED_DEVELOPMENT_ONLY' and s['model']==r.MODEL and s['provider']==r.PROVIDER and s['no_fallback'] is True and s['roster_sha256']==r.RS and s['v18_plan_sha256']==r.PLAN_SHA,'SEAL_CONTRACT')
 need([x['id'] for x in specs]==[f'C{i:04d}' for i in range(1,257)]+[f'Q{i:02d}' for i in range(1,11)],'SPEC_IDS')
 need(sum(len(x['keys']) for x in specs if x['kind']=='CODE')==10068 and sum(len(x['keys']) for x in specs if x['kind']=='QUERY')==10,'COVERAGE')
 for x in specs:
  p=base/'requests'/(x['id']+'.json');need(r.hf(p)==x['request_sha256'],'REQUEST_DRIFT')
 return specs

def inspect_attempt(d,s):
 need(d.is_dir(),'ATTEMPT_NOT_DIR');m=r.load(d/'ATTEMPT_STARTED.json');need(m['id']==s['id'] and m['request_sha256']==s['request_sha256'] and m['max_posts']==1,'ATTEMPT_DRIFT')
 need((d/'HTTP_STATUS.json').is_file(),'UNRESOLVED_NO_REPLAY');status=r.load(d/'HTTP_STATUS.json')['status']
 if status==429:
  need(not any((d/n).exists() for n in ('ACCEPTED.json','PRIVATE_UNIT_VECTORS.json','RESPONSE_HASH.json')),'429_CONFLICT');return '429',None
 need(status==200,'NON429_NO_REPLAY');a=r.load(d/'ACCEPTED.json');need(all(a[k]==v for k,v in s.items()),'ACCEPTED_DRIFT');p=d/'PRIVATE_UNIT_VECTORS.json';need(r.hf(p)==a['vectors_file_sha256'],'VECTOR_DRIFT');need((d/'RESPONSE_HASH.json').is_file(),'RESPONSE_HASH_MISSING')
 u=a['usage'];cost=Decimal(u['cost_usd']);need(cost.is_finite() and cost>=0 and type(u['prompt_tokens']) is int and u['prompt_tokens']>0 and cost<=Decimal(u['prompt_tokens'])*r.RATE+Decimal('0.00000001'),'RECEIPT_USAGE');return 'accepted',a

def scan(base,specs):
 g=base/'groups'; rec=base/'recovery_429';need(g.is_dir(),'GROUPS_MISSING');ids={s['id'] for s in specs};need(all(p.name in ids for p in g.iterdir()),'UNKNOWN_GROUP');
 if rec.exists():need(all(re.fullmatch(r'(C\d{4}|Q\d{2})_R[12]',p.name) and p.name.rsplit('_',1)[0] in ids for p in rec.iterdir()),'UNKNOWN_RECOVERY_GROUP')
 done=[];todo=[];failed=[];mapping={};original=[];gap=False
 for s in specs:
  gid=s['id'];p=g/gid;attempts=[p,rec/(gid+'_R1'),rec/(gid+'_R2')];present=[x.exists() for x in attempts];need(present==sorted(present,reverse=True),'ATTEMPT_GAP');n=sum(present);a=None
  for j,d in enumerate(attempts[:n]):
   need(a is None,'REPLAY_AFTER_ACCEPT');status,a=inspect_attempt(d,s)
   if status=='429':failed.append(str(d.relative_to(base)))
   elif j==0:original.append(a)
  if a is not None:
   need(not gap,'ACCEPTED_AFTER_GAP');done.append(a);mapping[gid]=str(attempts[n-1].relative_to(base))
  else:
   gap=True;need(n<3,'429_RETRY_LIMIT');todo.append((s,attempts[n],n))
 # initial historical receipts always retained exactly
 need(len(original)>=64 and [a['id'] for a in original[:64]]==[f'C{i:04d}' for i in range(1,65)],'ORIGINAL_64_MISSING')
 a=original[:64];need(sum(len(x['keys']) for x in a)==2786 and sum(Decimal(x['usage']['cost_usd']) for x in a)==Decimal('0.01035818') and sum(x['usage']['prompt_tokens'] for x in a)==1035818,'ORIGINAL_64_AGGREGATE_DRIFT');need('groups/C0065' in [p.replace('\\','/') for p in failed],'ORIGINAL_429_MISSING')
 need(sum(n>0 for s,d,n in todo)<=1 and (not any(n>0 for s,d,n in todo) or todo[0][2]>0),'MULTIPLE_UNRESOLVED_GROUPS');return done,todo,failed,mapping

def summary(done,todo,failed,posts):
 cost=sum((Decimal(a['usage']['cost_usd']) for a in done),Decimal(0));est=sum((Decimal(s['local_tokens'])*r.RATE for s,d,n in todo),Decimal(0));guard=sum((Decimal(s['local_tokens']+16*len(s['keys']))*r.RATE for s,d,n in todo),Decimal(0));return dict(accepted_groups=len(done),accepted_new_code_units=sum(len(a['keys']) for a in done if a['kind']=='CODE'),accepted_query_vectors=sum(len(a['keys']) for a in done if a['kind']=='QUERY'),known_total_embedding_cost_usd=str(cost),known_accepted_prompt_tokens=sum(a['usage']['prompt_tokens'] for a in done),remaining_groups=len(todo),remaining_local_estimate_usd=str(est),known_plus_guarded_remaining_usd=str(cost+guard),failed_429_attempts=failed,unknown_failed_attempt_cost_possible=bool(failed),new_embedding_posts=posts,next_group=todo[0][0]['id'] if todo else None,next_is_explicit_retry=bool(todo and todo[0][2]))

def execute(base,done,todo,failed,mapping,cap,key,report):
 report.update(summary(done,todo,failed,0));cost=Decimal(report['known_total_embedding_cost_usd']);need(Decimal(summary(done,todo,failed,0)['known_plus_guarded_remaining_usd'])<=cap,'BUDGET_TOO_LOW');posts=0
 for idx,(s,d,n) in enumerate(todo):
  need(n==0 or idx==0,'UNAUTHORIZED_RETRY');need(cost+Decimal(s['local_tokens']+16*len(s['keys']))*r.RATE<=cap,'BUDGET_PREPOST_STOP');b=(base/'requests'/(s['id']+'.json')).read_bytes();need(r.sha(b)==s['request_sha256'],'REQUEST_DRIFT');d.parent.mkdir(exist_ok=True);d.mkdir(exist_ok=False);r.put(d/'ATTEMPT_STARTED.json',{'id':s['id'],'request_sha256':s['request_sha256'],'status':'POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY','max_posts':1});posts+=1;report.update(new_embedding_posts=posts,unknown_failed_attempt_cost_possible=True);print(f'POST={s["id"]} ATTEMPT={n+1} {posts}/{len(todo)}',flush=True)
  start=time.monotonic();status,raw=r.dispatch(b,key);r.put(d/'HTTP_STATUS.json',{'status':status,'latency_sec':time.monotonic()-start});
  if status==429:failed.append(str(d.relative_to(base)));report.update(summary(done,todo[idx:],failed,posts));raise RuntimeError('STOP_HTTP_429_NEW_AUTH_REQUIRED')
  need(status==200,'HTTP_NON429_NO_REPLAY');need(key.encode() not in raw,'SECRET_RESPONSE_QUARANTINE');r.put(d/'RESPONSE_HASH.json',{'sha256':r.sha(raw)});v,u=r.validate(raw,s);cost+=Decimal(u['cost_usd']);p=d/'PRIVATE_UNIT_VECTORS.json';r.put(p,{'unit_hashes':s['keys'],'vectors':v});a={**s,'usage':u,'vectors_file_sha256':r.hf(p)};r.put(d/'ACCEPTED.json',a);done.append(a);mapping[s['id']]=str(d.relative_to(base));report.update(summary(done,todo[idx+1:],failed,posts));print('ACCEPTED='+s['id']+' COST_USD='+str(cost),flush=True);need(cost<=cap,'REPORTED_BUDGET_EXCEEDED');time.sleep(8)
 need(len(done)==266 and report['accepted_new_code_units']==10068 and report['accepted_query_vectors']==10,'FINAL_COVERAGE')
 p=base/'RECOVERY_ACCEPTED_MAPPING.json';obj={'seal_sha256':SEAL,'accepted_group_paths':mapping,'failed_429_attempts':failed};
 if p.exists():need(r.load(p)==obj,'MAPPING_DRIFT')
 else:r.put(p,obj)
 report.update(status='EMBEDDINGS_COMPLETE_DEVELOPMENT_ONLY',accepted_mapping_sha256=r.hf(p),accepted_mapping=str(p),accepted_usage_receipts_complete=True)

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=Path,required=True);ap.add_argument('--download',type=Path,required=True);ap.add_argument('--execute',action='store_true');ap.add_argument('--auth',default='');ap.add_argument('--budget',default='0.25');ap.add_argument('--expected-next',default='');a=ap.parse_args();base=a.wp2/BASE;lock=base/'SESSION.lock';acquired=False;report={'status':'STOP_REVIEW','new_embedding_posts':0,'new_model_posts':0,'repair_e2e':'NOT_RUN','confirmatory':False,'admission':'DEVELOPMENT_ONLY','billing_complete':False,'seal_sha256':SEAL,'local_artifacts':str(base)}
 try:
  need(r.hf(H/'V19_STOP.zip')=='a13d436f9b84345dba7528efec3df0ad359879b61382d2993c7eb2b178c33d21','STOP_RECEIPT_DRIFT');need(r.hf(H/'run19.py')=='449ded85d2b60a237a9c3ce28c8d10f6a4ed8f73e1f207894614ba5b054b0162','ORIGINAL_CODE_DRIFT');r.write(lock,b'V19.1');acquired=True;specs=verify_seal(base);done,todo,failed,mapping=scan(base,specs);report.update(summary(done,todo,failed,0));cap=Decimal(a.budget);need(cap.is_finite() and 0<cap<=Decimal('0.25'),'BUDGET_OUTSIDE_ORIGINAL_AUTH');report['budget_usd']=str(cap);need(Decimal(report['known_plus_guarded_remaining_usd'])<=cap,'BUDGET_TOO_LOW')
  if a.execute:
   key=os.environ.get('OPENROUTER_API_KEY','').strip();need(a.auth==AUTH and key and a.expected_next==(report['next_group'] or 'NONE'),'AUTH_OR_NEXT_DRIFT');execute(base,done,todo,failed,mapping,cap,key,report)
  else:
   need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_IN_PREFLIGHT');report['status']='RECOVERY_READY';print('NEXT_GROUP='+str(report['next_group'] or 'NONE'),flush=True)
 except BaseException as e:
  report['status']='STOP_REVIEW';report['stop']=str(e) if re.fullmatch(r'STOP_[A-Z0-9_]+',str(e)) else type(e).__name__
 finally:
  if acquired:lock.unlink()
  r.NAME=H.name;r.report_zip(a,report)
 return 0 if report['status'] in ('RECOVERY_READY','EMBEDDINGS_COMPLETE_DEVELOPMENT_ONLY') else 23
if __name__=='__main__':sys.exit(main())
