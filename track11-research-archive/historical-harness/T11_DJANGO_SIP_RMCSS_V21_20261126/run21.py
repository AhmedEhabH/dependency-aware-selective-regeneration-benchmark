"""Ten frozen SIP requests and offline RM-CSS scoring. No gold, embedding or repair access."""
import argparse, collections, hashlib, json, math, os, re, sys, time, urllib.request, urllib.error, uuid, zipfile
from decimal import Decimal
from pathlib import Path
import run_v6 as v6
H=Path(__file__).resolve().parent
NAME='T11_DJANGO_SIP_RMCSS_V21_20261126'
V20='19cd99d49979ce2c18ed5a55c25626f31782fd0dcce64eb5e619c345219c5980'
SEAL='708a2ba967a62d7d073ba001890477d65942bfae25e2a1363f86be18ba071c27'
ROSTER='bc00280528b2e54a6e2276058ac83ca32c689ae4d88858cb2eabdb0a5f231a7c'
V6='6476a357c91bfb08cb94f562739a84995b7cab666dd95e3a1e935d8bbe40c56b'
AUTH='AUTHORIZE_V21_TEN_FROZEN_SIP_MAX_NO_REPLAY'
BUDGET=Decimal('0.50'); IN=Decimal('0.0000003'); OUT=Decimal('0.000001'); MAXBODY=8*1024*1024
FILES={'DENSE_RANKS.json','PRIVATE_PARENT_HISTORY.json','FILE_HISTORY_COUNTS.json','EPISODIC_SIGNALS.json','COCHANGE_TOP1.json','SIP_REQUEST.json','CANDIDATE_MAP.json','CANDIDATE_UNIVERSE.json'}
need=v6.need; hf=v6.sha; load=v6.load

def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def put(p,x):write(p,canonical(x))
def pinned_zip(p,d,n):
 need(hf(p)==d,'ZIP_PIN')
 with zipfile.ZipFile(p) as z:
  need(z.testzip() is None,'ZIP_CRC');return json.loads(z.read(n))
def contract(req,mp,n):
 need(req['model']==v6.MODEL and req['provider']=={'order':[v6.ROUTE],'allow_fallbacks':False,'require_parameters':True} and req['temperature']==0 and req['max_tokens']==16384 and req['stream'] is False,'REQUEST_ROUTE')
 need(set(req)=={'model','messages','temperature','max_tokens','stream','response_format','provider'} and len(req['messages'])==1 and set(req['messages'][0])=={'role','content'} and req['messages'][0]['role']=='user' and isinstance(req['messages'][0]['content'],str),'REQUEST_SHAPE')
 need(req['response_format']['type']=='json_schema' and req['response_format']['json_schema']['strict'] is True,'SCHEMA_CONTRACT')
 need(set(mp)==set(range(1,n+1)) and len(set(mp.values()))==n,'MAP_CONTRACT')

def inputs(wp):
 rep=pinned_zip(H/'V20_SAFE.zip',V20,'REPORT.json');old=pinned_zip(H/'V6_SAFE.zip',V6,'SIP_RESULT.json')
 need(old['usage']['prompt_tokens']==13014 and old['usage']['completion_tokens']==172 and Decimal(str(old['usage']['cost']))==IN*13014+OUT*172,'HISTORICAL_RATE')
 need(rep['status']=='OFFLINE_SIGNALS_COMPLETE_SIP_SEALED_DEVELOPMENT_ONLY' and rep['admission']=='DEVELOPMENT_ONLY' and not rep['confirmatory'] and rep['gold_read'] is False and rep['sip_requests_sealed']==10 and rep['offline_seal_sha256']==SEAL and rep['graph_mode']=='OFF_EXPLICIT_DEVELOPMENT_TRANSFER','V20_REPORT')
 need(hf(H/'ROSTER.json')==ROSTER,'ROSTER_DRIFT');roster=load(H/'ROSTER.json')['tasks'];ts=rep['tasks'];need(len(ts)==10 and [x['instance_id'] for x in ts]==[x['instance_id'] for x in roster] and all(x['parent']==y['base_commit'] for x,y in zip(ts,roster)),'ROSTER_IDENTITY')
 root=wp/'audit_results'/'T11_DJANGO_OFFLINE_SIGNALS_V20_20261126'/'0700e788660a';p=root/'OFFLINE_SEAL.json';need(hf(p)==SEAL,'SEAL_DRIFT');need(load(p)=={k:v for k,v in rep.items() if k not in ('offline_seal_sha256','wall_seconds')},'SEAL_REPORT_MISMATCH')
 src=wp/'active'/'d7-r4-integration'/'src';need(all(hf(src/(n.replace('.','/')+'.py'))==h for n,h in rep['source_pins'].items()),'SOURCE_DRIFT');v6.load_model(H/'deployment_artifact.json')
 for t in ts:
  d=root/t['instance_id'];need(set(t['files_sha256'])==FILES and all(hf(d/n)==h for n,h in t['files_sha256'].items()),'TASK_FILE_DRIFT');req=load(d/'SIP_REQUEST.json');mp={int(k):v for k,v in load(d/'CANDIDATE_MAP.json').items()};contract(req,mp,t['files']);need(len(req['messages'][0]['content'].encode())==t['sip_prompt_bytes'],'PROMPT_BYTES');uni=load(d/'CANDIDATE_UNIVERSE.json');need(set(mp.values())=={x['path'] for x in uni} and len(uni)==t['files'],'UNIVERSE_MAP')
 return rep,root,src

def estimate(p):return IN*(p.stat().st_size+1024)+OUT*16384

def usage(body):
 u=body.get('usage');need(isinstance(u,dict) and all(type(u.get(k)) is int and u[k]>=0 for k in ('prompt_tokens','completion_tokens','total_tokens')) and u['total_tokens']==u['prompt_tokens']+u['completion_tokens'],'USAGE')
 need(type(u.get('cost')) in (int,float) and math.isfinite(u['cost']) and u['cost']>=0,'USAGE_COST');return u

def scan(root,out,tasks):
 rows=[];known=Decimal(0);reserve=Decimal(0);pending=Decimal(0);queue=[]
 for t in tasks:
  i=t['instance_id'];p=root/i/'SIP_REQUEST.json';d=out/i;bound=estimate(p);r={'instance_id':i,'request_sha256':hf(p),'local_guard_estimate_usd':str(bound)}
  if not d.exists():r['state']='UNSENT';queue.append(i);pending+=bound
  else:
   need(d.is_dir() and (d/'ATTEMPT_STARTED.json').is_file(),'ORPHAN_ATTEMPT');a=load(d/'ATTEMPT_STARTED.json');need(a['request_sha256']==r['request_sha256'] and a['instance_id']==i and a['max_posts']==1,'ATTEMPT_DRIFT');r['state']='ATTEMPTED_NO_REPLAY';r['attempt_sha256']=hf(d/'ATTEMPT_STARTED.json')
   if (d/'HTTP_STATUS.json').exists():
    s=load(d/'HTTP_STATUS.json');r.update(http=s['status'],latency_sec=s.get('latency_sec'),http_receipt_sha256=hf(d/'HTTP_STATUS.json'));raw=d/'RAW_RESPONSE.bin'
    if 'response_sha256' in s:
     need(hf(raw)==s['response_sha256'],'RAW_DRIFT');r['response_sha256']=s['response_sha256']
     try:u=usage(load(raw));c=Decimal(str(u['cost']));known+=c;r.update(usage=u,known_cost_usd=str(c));r['price_guard_pass']=c<=IN*u['prompt_tokens']+OUT*u['completion_tokens']+Decimal('0.00000001') and u['completion_tokens']<=16384
     except (ValueError,RuntimeError,TypeError,KeyError):reserve+=bound
    else:reserve+=bound
   else:reserve+=bound
  rows.append(r)
 return rows,queue,known,reserve,pending

def report(a,rep,root,out,phase,extra=None):
 rows,queue,known,reserve,pending=scan(root,out,rep['tasks']);obj={'status':phase,'admission':'DEVELOPMENT_ONLY','confirmatory':False,'graph_mode':'OFF_EXPLICIT_DEVELOPMENT_TRANSFER','gold_read':False,'new_embedding_posts':0,'repair_e2e':'NOT_RUN','embedding_billing_complete':False,'known_prior_embedding_cost_usd':'0.04154247','local_artifacts':str(out),'v20_seal_sha256':SEAL,'frozen_classifier_sha256':hf(H/'deployment_artifact.json'),'threshold':0.2,'known_sip_cost_usd':str(known),'unknown_sip_cost_reserve_estimate_usd':str(reserve),'unsent_sip_guard_estimate_usd':str(pending),'known_plus_reserved_plus_unsent_usd':str(known+reserve+pending),'sip_budget_usd':str(BUDGET),'billing_complete':False,'unsent':queue,'tasks':rows,'ledger_sha256':sha(canonical(rows))}
 if extra:obj.update(extra)
 a.download.mkdir(parents=True,exist_ok=True);p=a.download/f'{NAME}_SAFE_RESULT_{uuid.uuid4().hex[:12]}.zip'
 with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',canonical(obj))
 print(json.dumps(obj,indent=2),flush=True);print(f'SAFE_RESULT={p} SHA256={hf(p)}',flush=True);return obj

def budget_gate(rows,known,reserve,pending):
 need(not any(r.get('price_guard_pass') is False for r in rows),'PRICE_DRIFT_REVIEW');need(known+reserve+pending<=BUDGET,'BUDGET_ESTIMATE')

class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None

def dispatch(p,d,i,key):
 d.mkdir(parents=True,exist_ok=False);raw_req=p.read_bytes();put(d/'ATTEMPT_STARTED.json',{'instance_id':i,'request_sha256':sha(raw_req),'max_posts':1,'status':'POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY'});start=time.monotonic()
 try:
  req=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',data=raw_req,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST');op=urllib.request.build_opener(NoRedirect())
  try:
   with op.open(req,timeout=600) as resp:status=resp.status;raw=resp.read(MAXBODY+1)
  except urllib.error.HTTPError as e:status=e.code;raw=e.read(MAXBODY+1)
  write(d/'RAW_RESPONSE.bin',raw);put(d/'HTTP_STATUS.json',{'status':status,'latency_sec':time.monotonic()-start,'response_sha256':sha(raw),'response_bytes':len(raw)})
  need(status==200 and len(raw)<=MAXBODY,'HTTP_OR_OVERSIZE_NO_REPLAY');body=json.loads(raw);u=usage(body);need(body.get('model')==v6.MODEL and body.get('provider')=='DeepInfra','RESPONSE_ROUTE');need(Decimal(str(u['cost']))<=IN*u['prompt_tokens']+OUT*u['completion_tokens']+Decimal('0.00000001') and u['completion_tokens']<=16384,'PRICE_DRIFT_REVIEW')
 except Exception:
  if not (d/'HTTP_STATUS.json').exists():put(d/'HTTP_STATUS.json',{'status':'TRANSPORT_UNKNOWN_NO_REPLAY','latency_sec':time.monotonic()-start})
  raise

def score_task(root,out,t,mods,model):
 started=time.monotonic();i=t['instance_id'];d=root/i;a=out/i;http=load(a/'HTTP_STATUS.json');need(http['status']==200 and hf(a/'RAW_RESPONSE.bin')==http['response_sha256'] and http['response_bytes']<=MAXBODY,'NO_VALID_HTTP200');body=load(a/'RAW_RESPONSE.bin');u=usage(body);mp={int(k):v for k,v in load(d/'CANDIDATE_MAP.json').items()};sparse,_=v6.validate_response(body,mods['p1_evaluation'],mp);paths=sorted(mp.values());rows=load(d/'DENSE_RANKS.json');need(len(rows)==len(paths) and {x['path'] for x in rows}==set(paths) and [x['dense_rank'] for x in rows]==list(range(1,len(paths)+1)),'RANK_COVERAGE')
 records=load(d/'PRIVATE_PARENT_HISTORY.json');counts=load(d/'FILE_HISTORY_COUNTS.json');hist=mods['history'];th=hist.TaskHistory.__new__(hist.TaskHistory);th.repo='django';th.parent=t['parent'];th._universe=frozenset(paths);th.commits={r['sha']:hist.CommitRecord(r['sha'],r['subject'],r['body'],tuple(r['paths'])) for r in records};th.history_change_count=counts;need(len(records)==len(th.commits)==t['production_changing_commits'] and set(counts)==set(paths),'HISTORY_COVERAGE');recounts=collections.Counter(p for r in records for p in set(r['paths'])&th._universe);need(counts=={p:recounts[p] for p in paths},'HISTORY_COUNTS')
 # The V6 scorer is unchanged; only its case identifier is rebound for each serial task.
 prior=v6.TASK;v6.TASK=i
 try:res=v6.score(mods,th,paths,rows,load(d/'EPISODIC_SIGNALS.json'),load(d/'COCHANGE_TOP1.json'),sparse,model)
 finally:v6.TASK=prior
 uni={x['path']:int(x['bytes']) for x in load(d/'CANDIDATE_UNIVERSE.json')};res.update(instance_id=i,parent=t['parent'],threshold=model['threshold'],classifier_sha256=hf(H/'deployment_artifact.json'),request_sha256=t['files_sha256']['SIP_REQUEST.json'],response_sha256=http['response_sha256'],graph_mode='OFF_EXPLICIT_DEVELOPMENT_TRANSFER',gold_read=False,usage=u)
 p=a/'RMCSS_SELECTION.json';b=canonical(res)
 if p.exists():need(p.read_bytes()==b,'SELECTION_DRIFT')
 else:write(p,b)
 return {'instance_id':i,'status':'SELECTED','sip_files':len(sparse),'rmcss_files':len(res['selected_files']),'candidate_count':res['candidate_count'],'selected_bytes':sum(uni[x] for x in res['selected_files']),'selected_files':res['selected_files'],'selection_sha256':hf(p),'offline_score_seconds':time.monotonic()-started}

def run(a):
 rep,root,src=inputs(a.wp2);out=a.wp2/'audit_results'/NAME/SEAL[:12];out.mkdir(parents=True,exist_ok=True);lock=out/'SESSION.lock';need(not lock.exists(),'SESSION_ACTIVE')
 if a.mode=='preflight':
  with v6.offline_guard():v6.source_modules(src);rows,q,k,r,p=scan(root,out,rep['tasks']);budget_gate(rows,k,r,p);obj=report(a,rep,root,out,'SIP_READY' if q else 'NO_UNSENT_SIP');print('UNSENT_COUNT='+str(len(q)));print('LEDGER_SHA256='+obj['ledger_sha256']);return 0
 if a.mode=='paid':
  key=os.environ.get('OPENROUTER_API_KEY','');need(a.auth==AUTH and key.strip(),'AUTH_KEY');write(lock,b'ACTIVE');posted=0;stop=None
  try:
   rows,q,k,r,p=scan(root,out,rep['tasks']);need(sha(canonical(rows))==a.ledger,'LEDGER_DRIFT');budget_gate(rows,k,r,p)
   for i in q:
    rows2,q2,k,r,p=scan(root,out,rep['tasks']);budget_gate(rows2,k,r,p);need(i in q2,'NO_REPLAY');print('SIP_POST='+i,flush=True);posted+=1;dispatch(root/i/'SIP_REQUEST.json',out/i,i,key);time.sleep(3)
  except Exception as e:stop=str(e) if str(e).startswith('STOP_') else type(e).__name__
  finally:lock.unlink()
  report(a,rep,root,out,'SIP_DISPATCH_STOP_REVIEW' if stop else 'SIP_DISPATCH_FINISHED',{'new_model_posts':posted,'stop':stop});return 23 if stop else 0
 with v6.offline_guard():
  mods=v6.source_modules(src);model=v6.load_model(H/'deployment_artifact.json');results=[];rows,q,k,r,p=scan(root,out,rep['tasks'])
  for t,row in zip(rep['tasks'],rows):
   try:
    need(row['state']!='UNSENT','UNSENT');need(row.get('price_guard_pass') is True,'USAGE_PRICE_REVIEW');results.append(score_task(root,out,t,mods,model))
   except Exception as e:results.append({'instance_id':t['instance_id'],'status':'NOT_SELECTED_OPERATIONAL','stop':str(e) if str(e).startswith('STOP_') else type(e).__name__})
  n=sum(x['status']=='SELECTED' for x in results);report(a,rep,root,out,'SIP_RMCSS_COMPLETE_DEVELOPMENT_ONLY' if n==10 else 'SIP_RMCSS_PARTIAL_REVIEW',{'new_model_posts':0,'scored_tasks':n,'assigned_tasks':10,'selections':results});return 0 if n==10 else 23
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--mode',choices=['preflight','paid','finalize'],required=True);p.add_argument('--wp2',type=Path,required=True);p.add_argument('--download',type=Path,required=True);p.add_argument('--auth',default='');p.add_argument('--ledger',default='');a=p.parse_args()
 try:sys.exit(run(a))
 except Exception as e:print(str(e) if str(e).startswith('STOP_') else 'STOP_'+type(e).__name__,flush=True);sys.exit(23)
