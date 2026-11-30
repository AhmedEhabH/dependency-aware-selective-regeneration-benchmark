"""Eighteen frozen SIP requests and offline RM-CSS scoring. No gold, embedding or repair access."""
import argparse, collections, hashlib, json, math, os, re, sys, time, urllib.request, urllib.error, uuid, zipfile
from decimal import Decimal
from pathlib import Path
import run_v6 as v6
import telemetry36 as tm
H=Path(__file__).resolve().parent
NAME='T11_DJANGO_FRESH_SIP_RMCSS_TELEMETRY_V36_20261128'
V35='91247f995977f9c698a5509092deea13c1a8dc086a3ea7040c3a5b288b39ebe9'
SEAL='c097b67cb975708aa6fc4e5acb3fee6cb024bece5e03b96547c796bc7afd80c4'
AUTH='AUTHORIZE_V36_18_SEALED_SIP_ONLY_USD_0_60'
BUDGET=Decimal('0.60'); IN=Decimal('0.0000003'); OUT=Decimal('0.000001'); MAXBODY=8*1024*1024
FILES={'DENSE_RANKS.json','PRIVATE_PARENT_HISTORY.json','FILE_HISTORY_COUNTS.json','EPISODIC_SIGNALS.json','COCHANGE_TOP1.json','SIP_REQUEST.json','CANDIDATE_MAP.json','CANDIDATE_UNIVERSE.json'}
need=v6.need; hf=v6.sha; load=v6.load
EXPECTED_REQUESTS={}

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

PROTOCOL='d3dbf1e41c495ab6196138143032548d92e0e3fdd3c760d68a678ddc1e79f131'
def chain():
 rep=pinned_zip(H/'V35_SAFE.zip',V35,'REPORT.json')
 p=pinned_zip(H/'V33_SAFE.zip','4bf9ace458effb6f6f6dbed359aca21b5fb50229a0bf70706ad4511611c9006f','PROTOCOL_FREEZE.json')
 with zipfile.ZipFile(H/'V33_SAFE.zip') as z:need(sha(z.read('PROTOCOL_FREEZE.json'))==PROTOCOL,'PROTOCOL_PIN')
 need(rep['status']=='FRESH_OFFLINE_SIGNALS_COMPLETE_SIP_SEALED_EXPLORATORY_ONLY' and rep['admission']=='EXPLORATORY_ONLY' and rep['confirmatory'] is False and rep['dispatch_authorized'] is False and rep['gold_read'] is False and rep['sip_requests_sealed']==18 and rep['offline_seal_sha256']==SEAL and rep['graph_mode']=='OFF' and rep['protocol_sha256']==PROTOCOL,'V35_REPORT')
 need(p['status']=='EXPLORATORY_PROTOCOL_FROZEN' and p['cohort_ids']==[t['instance_id'] for t in rep['tasks']] and p['confirmatory'] is False and p['human_review_status']=='NOT_PERFORMED','PROTOCOL_COHORT')
 sel=p['phase1']['selection'];need(sel['model']==v6.MODEL and sel['provider']==v6.ROUTE and sel['max_sip_calls']==18 and sel['threshold']==.2 and sel['graph']=='OFF' and sel['classifier_sha256']==hf(H/'deployment_artifact.json'),'PROTOCOL_SELECTION')
 return rep,p

def inputs(wp):
 rep,p=chain();ts=rep['tasks'];EXPECTED_REQUESTS.update({t['instance_id']:t['files_sha256']['SIP_REQUEST.json'] for t in ts});root=wp/'audit_results'/'T11_DJANGO_FRESH_OFFLINE_SIGNALS_V35_20261128'/'c20af8b521ed';f=root/'OFFLINE_SEAL.json';need(hf(f)==SEAL,'SEAL_DRIFT');need(load(f)=={k:v for k,v in rep.items() if k not in ('offline_seal_sha256','wall_seconds')},'SEAL_REPORT_MISMATCH')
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
  i=t['instance_id'];p=root/i/'SIP_REQUEST.json';d=out/i;bound=estimate(p);r={'instance_id':i,'request_sha256':hf(p),'local_guard_estimate_usd':str(bound),'request_bytes':p.stat().st_size}
  if not d.exists():r['state']='UNSENT';queue.append(i);pending+=bound
  else:
   need(d.is_dir() and (d/'ATTEMPT_STARTED.json').is_file(),'ORPHAN_ATTEMPT');a=load(d/'ATTEMPT_STARTED.json');need(a['request_sha256']==r['request_sha256'] and a['instance_id']==i and a['max_posts']==1,'ATTEMPT_DRIFT');r['state']='ATTEMPTED_NO_REPLAY';r['attempt_sha256']=hf(d/'ATTEMPT_STARTED.json')
   if (d/'HTTP_STATUS.json').exists():
    s=load(d/'HTTP_STATUS.json');r.update(http=s['status'],latency_sec=s.get('latency_sec'),http_receipt_sha256=hf(d/'HTTP_STATUS.json'),transport_telemetry=s.get('telemetry'));raw=d/'RAW_RESPONSE.bin'
    if 'response_sha256' in s:
     need(hf(raw)==s['response_sha256'],'RAW_DRIFT');r['response_sha256']=s['response_sha256'];r['transport_telemetry']=s.get('telemetry');r['response_bytes']=s.get('response_bytes')
     try:u=usage(load(raw));c=Decimal(str(u['cost']));known+=c;r.update(usage=u,known_cost_usd=str(c),normalized_telemetry=tm.normalized(load(raw),s.get('telemetry') or {}));r['price_guard_pass']=c<=IN*u['prompt_tokens']+OUT*u['completion_tokens']+Decimal('0.00000001') and u['completion_tokens']<=16384 and load(raw).get('model')==v6.MODEL and load(raw).get('provider')=='DeepInfra'
     except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,IndexError):reserve+=bound
    else:reserve+=bound
   else:reserve+=bound
  rows.append(r)
 return rows,queue,known,reserve,pending

def report(a,rep,root,out,phase,extra=None):
 rows,queue,known,reserve,pending=scan(root,out,rep['tasks']);obj={'status':phase,'admission':'EXPLORATORY_ONLY','confirmatory':False,'graph_mode':'OFF','gold_read':False,'new_embedding_posts':0,'repair_e2e':'NOT_RUN','embedding_billing_complete':False,'known_incremental_embedding_cost_usd':rep['known_incremental_embedding_cost_usd'],'known_incremental_embedding_tokens':rep['known_incremental_embedding_tokens'],'query_embedding_cost_usd':rep['query_embedding_cost_usd'],'query_embedding_tokens':rep['query_embedding_tokens'],'protocol_sha256':PROTOCOL,'human_review':'NOT_PERFORMED','semantic_test_relevance':'NOT_INDEPENDENTLY_VERIFIED','new_sip_posts':0,'new_repair_posts':0,'new_behavioral_test_runs':0,'resource_summary':tm.aggregate(rows),'process_resources':tm.process_resources(),'local_artifacts':str(out),'v35_seal_sha256':SEAL,'frozen_classifier_sha256':hf(H/'deployment_artifact.json'),'threshold':0.2,'known_sip_cost_usd':str(known),'unknown_sip_cost_reserve_estimate_usd':str(reserve),'unsent_sip_guard_estimate_usd':str(pending),'known_plus_reserved_plus_unsent_usd':str(known+reserve+pending),'sip_budget_usd':str(BUDGET),'billing_complete':False,'unsent':queue,'tasks':rows,'ledger_sha256':sha(canonical(rows))}
 if extra:obj.update(extra)
 obj['preflight_stage_receipts']=[load(p) for p in sorted(out.glob('PREFLIGHT_STAGE_*.json'))];obj['cumulative_attempt_locks']=sum(r['state']!='UNSENT' for r in rows);obj['http_200_count']=sum(r.get('http')==200 for r in rows)
 obj['known_sip_plus_query_cost_usd']=str(known+Decimal(rep['query_embedding_cost_usd']));obj['known_sip_plus_incremental_embedding_cost_usd']=str(known+Decimal(rep['known_incremental_embedding_cost_usd']))
 ep=out/'V34_TELEMETRY.json';obj['embedding_telemetry_sha256']=hf(ep) if ep.is_file() else None
 if ep.is_file():obj['embedding_telemetry_summary']=load(ep)['summary']
 a.download.mkdir(parents=True,exist_ok=True);p=a.download/f'{NAME}_SAFE_RESULT_{uuid.uuid4().hex[:12]}.zip'
 with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:
  z.writestr('REPORT.json',canonical(obj))
  if ep.is_file():z.write(ep,'V34_TELEMETRY.json')
 print(json.dumps(obj,indent=2),flush=True);print(f'SAFE_RESULT={p} SHA256={hf(p)}',flush=True);return obj

def budget_gate(rows,known,reserve,pending):
 need(not any(r['state']!='UNSENT' and (r.get('http')!=200 or r.get('price_guard_pass') is not True) for r in rows),'UNRESOLVED_ATTEMPT_NO_REPLAY');need(known+reserve+pending<=BUDGET,'BUDGET_ESTIMATE')

class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None

def dispatch(p,d,i,key):
 raw_req=p.read_bytes();need(sha(raw_req)==EXPECTED_REQUESTS[i] if i in EXPECTED_REQUESTS else False,'REQUEST_DRIFT');need(key.encode() not in raw_req,'SECRET_REQUEST');d.mkdir(parents=True,exist_ok=False);put(d/'ATTEMPT_STARTED.json',{'instance_id':i,'request_sha256':sha(raw_req),'max_posts':1,'status':'POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY'});start=time.perf_counter();cpu=time.process_time();utc=tm.utc();header=None
 try:
  req=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',data=raw_req,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST');op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
  try:
   with op.open(req,timeout=600) as resp:
    header=time.perf_counter();status=resp.status;header_fields=tm.safe_headers(resp.headers);raw=resp.read(MAXBODY+1)
  except urllib.error.HTTPError as e:
   header=time.perf_counter();status=e.code;header_fields=tm.safe_headers(e.headers);raw=e.read(MAXBODY+1)
  end=time.perf_counter();t={'started_utc':utc,'completed_utc':tm.utc(),'http_headers_seconds':header-start,'body_read_seconds':end-header,'response_wall_seconds':end-start,'client_cpu_seconds':time.process_time()-cpu,'request_bytes':len(raw_req),'provider_headers_raw':header_fields,'process_resources':tm.process_resources()}
  need(key.encode() not in raw and key not in json.dumps(t),'SECRET_RESPONSE');write(d/'RAW_RESPONSE.bin',raw);put(d/'HTTP_STATUS.json',{'status':status,'latency_sec':end-start,'response_sha256':sha(raw),'response_bytes':len(raw),'telemetry':t})
  need(status==200 and len(raw)<=MAXBODY,'HTTP_OR_OVERSIZE_NO_REPLAY');body=json.loads(raw);u=usage(body);need(body.get('model')==v6.MODEL and body.get('provider')=='DeepInfra','RESPONSE_ROUTE');need(Decimal(str(u['cost']))<=IN*u['prompt_tokens']+OUT*u['completion_tokens']+Decimal('0.00000001') and u['completion_tokens']<=16384,'PRICE_DRIFT_REVIEW')
 except BaseException:
  if not (d/'HTTP_STATUS.json').exists():put(d/'HTTP_STATUS.json',{'status':'TRANSPORT_UNKNOWN_NO_REPLAY','latency_sec':time.perf_counter()-start,'telemetry':{'started_utc':utc,'completed_utc':tm.utc(),'http_headers_seconds':None if header is None else header-start,'response_wall_seconds':time.perf_counter()-start,'client_cpu_seconds':time.process_time()-cpu,'process_resources':tm.process_resources()}})
  raise

def score_task(root,out,t,mods,model):
 started=time.monotonic();cpu=time.process_time();i=t['instance_id'];d=root/i;a=out/i;http=load(a/'HTTP_STATUS.json');need(http['status']==200 and hf(a/'RAW_RESPONSE.bin')==http['response_sha256'] and http['response_bytes']<=MAXBODY,'NO_VALID_HTTP200');body=load(a/'RAW_RESPONSE.bin');u=usage(body);mp={int(k):v for k,v in load(d/'CANDIDATE_MAP.json').items()};sparse,_=v6.validate_response(body,mods['p1_evaluation'],mp);paths=sorted(mp.values());rows=load(d/'DENSE_RANKS.json');need(len(rows)==len(paths) and {x['path'] for x in rows}==set(paths) and [x['dense_rank'] for x in rows]==list(range(1,len(paths)+1)),'RANK_COVERAGE')
 records=load(d/'PRIVATE_PARENT_HISTORY.json');counts=load(d/'FILE_HISTORY_COUNTS.json');hist=mods['history'];th=hist.TaskHistory.__new__(hist.TaskHistory);th.repo='django';th.parent=t['parent'];th._universe=frozenset(paths);th.commits={r['sha']:hist.CommitRecord(r['sha'],r['subject'],r['body'],tuple(r['paths'])) for r in records};th.history_change_count=counts;need(len(records)==len(th.commits)==t['production_changing_commits'] and set(counts)==set(paths),'HISTORY_COVERAGE');recounts=collections.Counter(p for r in records for p in set(r['paths'])&th._universe);need(counts=={p:recounts[p] for p in paths},'HISTORY_COUNTS')
 # The V6 scorer is unchanged; only its case identifier is rebound for each serial task.
 prior=v6.TASK;v6.TASK=i
 try:res=v6.score(mods,th,paths,rows,load(d/'EPISODIC_SIGNALS.json'),load(d/'COCHANGE_TOP1.json'),sparse,model)
 finally:v6.TASK=prior
 uni={x['path']:int(x['bytes']) for x in load(d/'CANDIDATE_UNIVERSE.json')};res.update(instance_id=i,parent=t['parent'],threshold=model['threshold'],classifier_sha256=hf(H/'deployment_artifact.json'),request_sha256=t['files_sha256']['SIP_REQUEST.json'],response_sha256=http['response_sha256'],graph_mode='OFF',gold_read=False,usage=u)
 p=a/'RMCSS_SELECTION.json';b=canonical(res)
 if p.exists():need(p.read_bytes()==b,'SELECTION_DRIFT')
 else:write(p,b)
 return {'instance_id':i,'status':'SELECTED','sip_files':len(sparse),'rmcss_files':len(res['selected_files']),'candidate_count':res['candidate_count'],'selected_bytes':sum(uni[x] for x in res['selected_files']),'selected_files':res['selected_files'],'selection_sha256':hf(p),'offline_score_seconds':time.monotonic()-started,'offline_score_cpu_seconds':time.process_time()-cpu,'client_process_resources':tm.process_resources()}

def embedding_telemetry(wp,out):
 # Read completed receipts only. No network, no vectors written, no evaluator access.
 rep=pinned_zip(H/'V34_SAFE.zip','4ee5db209b3bfe24b5ac1676288bb619bd25c9a3fc6fcf5a83a1b56eda95bcc1','REPORT.json')
 need(rep['accepted_groups']==204 and rep['status']=='FRESH_EMBEDDINGS_COMPLETE_EXPLORATORY_ONLY_BILLING_PENDING','V34_CHAIN')
 base=wp/'audit_results'/'T11_DJANGO_FRESH_EMBEDDING_EXECUTION_V34_20261128'/'sealed_222c18638cc8'/'groups';rows=[]
 for e in rep['accepted_usage_receipts']:
  d=base/e['id'];row={'id':e['id'],'kind':e['kind'],'reported_usage':e['usage'],'response_sha256':e['response_sha256'],'response_wall_seconds':None,'timing_receipt_sha256':None,'raw_usage':None,'status':'UNAVAILABLE'}
  try:
   raw=(d/'RAW_RESPONSE.bin').read_bytes();need(sha(raw)==e['response_sha256'],'V34_RAW_DRIFT');body=json.loads(raw);http=load(d/'HTTP_STATUS.json');need(http['status']==200,'V34_HTTP');u=body.get('usage');need(isinstance(u,dict) and u.get('prompt_tokens')==e['usage']['prompt_tokens'] and u.get('total_tokens')==e['usage']['total_tokens'],'V34_USAGE');row.update(raw_usage=u,response_wall_seconds=tm.number(http.get('latency_sec')),timing_receipt_sha256=hf(d/'HTTP_STATUS.json'),status='LOCAL_TIMING_RECEIPT_READ_RAW_RESPONSE_HASH_VERIFIED')
  except Exception as ex:row['status']='UNAVAILABLE_OR_DRIFT_'+type(ex).__name__
  rows.append(row)
 stats={}
 for kind in ('ALL','CODE','QUERY'):
  a=[r for r in rows if kind=='ALL' or r['kind']==kind];v=[r['response_wall_seconds'] for r in a if r['response_wall_seconds'] is not None];stats[kind]=tm.describe(v,len(a))
 obj={'source':'V34 completed local HTTP_STATUS.json; response bytes checked against safe report, timings themselves not previously sealed by the safe report','summary':stats,'rows':rows,'unavailable_count':sum(r['response_wall_seconds'] is None for r in rows),'no_new_posts':True}
 p=out/'V34_TELEMETRY.json'
 if p.exists():need(load(p)==obj,'V34_TELEMETRY_DRIFT')
 else:put(p,obj)
 return obj

def run(a):
 stage_start=time.perf_counter();stage_cpu=time.process_time();rep,root,src=inputs(a.wp2);out=a.wp2/'audit_results'/NAME/SEAL[:12];out.mkdir(parents=True,exist_ok=True);lock=out/'SESSION.lock';need(not lock.exists(),'SESSION_ACTIVE')
 if a.mode=='preflight':
  with v6.offline_guard():v6.source_modules(src);embedding_telemetry(a.wp2,out);rows,q,k,r,p=scan(root,out,rep['tasks']);budget_gate(rows,k,r,p);stage={'stage_wall_seconds':time.perf_counter()-stage_start,'stage_cpu_seconds':time.process_time()-stage_cpu,'stage_process_resources':tm.process_resources()};put(out/('PREFLIGHT_STAGE_'+uuid.uuid4().hex[:12]+'.json'),stage);obj=report(a,rep,root,out,'SIP_READY' if q else 'NO_UNSENT_SIP',stage);print('UNSENT_COUNT='+str(len(q)));print('LEDGER_SHA256='+obj['ledger_sha256']);return 0
 if a.mode=='paid':
  key=os.environ.get('OPENROUTER_API_KEY','');need(a.auth==AUTH and key.strip(),'AUTH_KEY');write(lock,b'ACTIVE');posted=0;stop=None
  try:
   rows,q,k,r,p=scan(root,out,rep['tasks']);need(sha(canonical(rows))==a.ledger,'LEDGER_DRIFT');budget_gate(rows,k,r,p)
   for ix,i in enumerate(q):
    rows2,q2,k,r,p=scan(root,out,rep['tasks']);budget_gate(rows2,k,r,p);need(i in q2,'NO_REPLAY');print('SIP_POST='+i,flush=True);posted+=1;dispatch(root/i/'SIP_REQUEST.json',out/i,i,key)
    if ix+1<len(q):time.sleep(3)
  except Exception as e:stop=str(e) if str(e).startswith('STOP_') else type(e).__name__
  finally:lock.unlink()
  paid={'new_model_posts':posted,'new_sip_posts':posted,'stop':stop,'stage_wall_seconds':time.perf_counter()-stage_start,'stage_cpu_seconds':time.process_time()-stage_cpu,'stage_process_resources':tm.process_resources()};put(out/('PAID_STAGE_'+uuid.uuid4().hex[:12]+'.json'),paid);report(a,rep,root,out,'SIP_DISPATCH_STOP_REVIEW' if stop else 'SIP_DISPATCH_FINISHED',paid);return 23 if stop else 0
 with v6.offline_guard():
  mods=v6.source_modules(src);model=v6.load_model(H/'deployment_artifact.json');results=[];rows,q,k,r,p=scan(root,out,rep['tasks'])
  for t,row in zip(rep['tasks'],rows):
   try:
    need(row['state']!='UNSENT','UNSENT');need(row.get('price_guard_pass') is True,'USAGE_PRICE_REVIEW');results.append(score_task(root,out,t,mods,model))
   except Exception as e:results.append({'instance_id':t['instance_id'],'status':'NOT_SELECTED_OPERATIONAL','stop':str(e) if str(e).startswith('STOP_') else type(e).__name__})
  n=sum(x['status']=='SELECTED' for x in results);report(a,rep,root,out,'FRESH_SIP_RMCSS_COMPLETE_EXPLORATORY_ONLY' if n==18 else 'SIP_RMCSS_PARTIAL_REVIEW',{'new_model_posts':0,'scored_tasks':n,'assigned_tasks':18,'selections':results,'paid_stage_receipts':[load(p) for p in sorted(out.glob('PAID_STAGE_*.json'))],'stage_wall_seconds':time.perf_counter()-stage_start,'stage_cpu_seconds':time.process_time()-stage_cpu});return 0 if n==18 else 23
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--mode',choices=['preflight','paid','finalize'],required=True);p.add_argument('--wp2',type=Path,required=True);p.add_argument('--download',type=Path,required=True);p.add_argument('--auth',default='');p.add_argument('--ledger',default='');a=p.parse_args()
 try:sys.exit(run(a))
 except Exception as e:print(str(e) if str(e).startswith('STOP_') else 'STOP_'+type(e).__name__,flush=True);sys.exit(23)
