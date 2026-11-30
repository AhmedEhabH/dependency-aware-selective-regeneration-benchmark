"""V40: sealed requests only, 144 independent attempts, no evaluation or replay."""
import argparse, collections, decimal, hashlib, json, os, pathlib, time, urllib.request, urllib.error, uuid, zipfile
import telemetry36 as tm
import contract as ct
P=pathlib.Path; H=P(__file__).resolve().parent
NAME='T11_DJANGO_FRESH_REPAIR_DISPATCH_V40_20261128'; RID='341ca4f934ca'
PIN='021147e0d53ca54bad4c47d8c5e37688f1382838f22306f0bc1eb027d0d737dc'
NON='a17778dfdc6af458cda0f66c3bc68be210e5a7f6886dabb38f5e9b7e0519c000'; FINAL='fce7794bdd2f9470a15c3a717b6f42171340356891a0d7340001363482826d11'; AMEND='1ba2a05417c9b33c36007a5814769850eb899d86e83fef919838e3164abcfe74'
D=decimal.Decimal; RATES={'QWEN':(D('.0000003'),D('.000001')),'CLAUDE':(D('.000002'),D('.00001'))}; BUDGET=D('10'); MAXOUT=16384; AUTH='AUTHORIZE_V40_1_UP_TO_144_SEALED_REPAIRS_USD_10'; ARMS=('BM25','RMCSS','SIP','DENSE_K5'); MODELS=('QWEN','CLAUDE'); MAXBODY=16*1024*1024; COOLDOWN=20
ROUTES={'QWEN':('qwen/qwen3-coder','deepinfra/turbo'),'CLAUDE':(ct.MODEL,'claude-on-aws')}
GET_SLUG={'QWEN':ROUTES['QWEN'][0],'CLAUDE':'anthropic/claude-sonnet-5.5'}
def need(ok,tag):
 if not ok:raise RuntimeError('STOP_'+tag)
def enc(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False).encode('utf8')
def sha(b):return hashlib.sha256(b).hexdigest()
def hf(p):return sha(p.read_bytes())
def pin(p,h):need(p.is_file() and hf(p)==h,'PIN_'+p.name)
def read(p):return json.loads(p.read_bytes())
def write(p,b):
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def put(p,x):write(p,enc(x))
def ensure(p,x):
 b=enc(x)
 if not p.exists():write(p,b)
 need(p.read_bytes()==b,'DRIFT_'+p.name)
def source():
 pin(H/'V39_SAFE.zip',PIN)
 with zipfile.ZipFile(H/'V39_SAFE.zip') as z:
  need(z.testzip() is None and z.namelist()==['REPORT.json'],'ZIP');r=json.loads(z.read('REPORT.json'))
 need(r['status']=='V39_144_HARD_REPAIR_REQUESTS_SEALED_EXPLORATORY_ONLY_NOT_AUTHORIZED' and r['dispatch_authorized'] is False and r['confirmatory'] is False and r['new_repair_posts']==0 and r['repair_requests_sealed']==144 and r['nonoracle_seal_sha256']==NON and r['final_seal_sha256']==FINAL and r['amendment_sha256']==AMEND,'V39_STATUS');return r
def expected_order(ids):return [(i,m,a) for j,i in enumerate(ids) for m in (MODELS if j%2==0 else MODELS[::-1]) for a in ((ARMS[j%4:]+ARMS[:j%4]) if j%2==0 else (ARMS[j%4:]+ARMS[:j%4])[::-1])]
def validate(raw,m):
 q=json.loads(raw);need(set(q)=={'model','provider','temperature','max_tokens','usage','messages'} and q['model']==ROUTES[m][0] and q['temperature']==0 and q['max_tokens']==MAXOUT and q['usage']=={'include':True},'REQUEST_OPTIONS');need(q['provider']==({'order':['deepinfra/turbo'],'allow_fallbacks':False} if m=='QWEN' else ct.PROVIDER),'ROUTE');need([x['role'] for x in q['messages']]==['system','user'] and all(set(x)=={'role','content'} and isinstance(x['content'],str) for x in q['messages']),'MESSAGES');return q
def guard(n,m):a,b=RATES[m];return D(n+1024)*a+D(MAXOUT)*b
def reqpath(prior,e):return prior/e['instance_id']/e['arm']/e['model']/'request.json'
def inputs(wp):
 r=source();prior=wp/'audit_results'/'T11_DJANGO_BASELINE_EXTENSION_V39_20261128'/RID
 for f,h in [('NONORACLE_SEAL.json',NON),('FINAL_SEAL.json',FINAL),('PROTOCOL_AMENDMENT.json',AMEND)]:pin(prior/f,h)
 need(read(prior/'FINAL_SEAL.json')=={k:v for k,v in r.items() if k not in ('final_seal_sha256','wall_seconds','host_client_cpu_seconds','client_process_resources')},'FINAL_CONTENT');s=read(prior/'NONORACLE_SEAL.json');ids=[x['instance_id'] for x in r['tasks']];need(len(ids)==len(set(ids))==18 and s['tasks']==r['tasks'] and s['cohort']==ids and s['amendment_sha256']==AMEND and s['policy']=='HARD_SCOPED_CONTEXT_AND_WRITE','SEAL_CONTENT');e=s['entries'];need(len(e)==144 and [(x['instance_id'],x['model'],x['arm']) for x in e]==expected_order(ids),'ORDER');by={x['instance_id']:x for x in r['tasks']}
 # Existing local embedding tokenizer: proxy estimates only, no downloads. Never truncate.
 from tokenizers import Tokenizer
 tbase=wp/'audit_results'/'T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124';p=tbase/'TOKENIZER_RECEIPT.json';pin(p,'52b030067c9021021cbcdf8d548a44829afc5431db49697f578e07a76478301a');tr=read(p);pin(tbase/'tokenizer.json',tr['sha256']);tok=Tokenizer.from_file(str(tbase/'tokenizer.json'));tok.no_truncation();tok.no_padding();cache={};plan=[]
 for x in e:
  i,m,a=x['instance_id'],x['model'],x['arm'];ref=by[i]['requests'][a];need(x['request_sha256']==ref[m] and x['scope_sha256']==ref['scope_sha256'] and x['prompt_bytes']==ref['prompt_utf8_bytes'] and x['scope_count']==ref['scope_count'] and D(x['historical_rate_guard_usd'])==guard(x['prompt_bytes'],m),'ENTRY');p=reqpath(prior,x);pin(p,x['request_sha256']);pin(prior/i/a/'scope.txt',x['scope_sha256']);raw=p.read_bytes();q=validate(raw,m);n=sum(len(t['content'].encode()) for t in q['messages']);need(n==x['prompt_bytes'] and len(raw)==x['request_bytes'],'BYTES');h=sha(enc(q['messages']))
  if h not in cache:cache[h]=sum(len(tok.encode(t['content'],add_special_tokens=False).ids) for t in q['messages'])
  # Qwen3 embedding tokenizer is not a verified provider chat tokenizer; conservative proxy screen, not a guarantee.
  plan.append(dict(x,local_proxy_prompt_tokens=cache[h],context_screen_prompt_tokens=min(n+1024,2*cache[h]+2048),guard_usd=str(guard(n,m))))
 need(sum(D(x['guard_usd']) for x in plan)==D(r['historical_rate_guard_usd']),'TOTAL_GUARD');return prior,plan,tr['sha256']
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**k):return None
def opener():return urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
def endpoint_check(data,m,plan):
 need(data['id'] in (ROUTES[m][0],GET_SLUG[m]),'ENDPOINT_MODEL');rows=[x for x in data['endpoints'] if x.get('tag')==ROUTES[m][1]];need(len(rows)==1,'ENDPOINT_ROUTE');e=rows[0];need(e.get('status')==0,'ENDPOINT_UNAVAILABLE');need(m!='CLAUDE' or ct.MODEL in e.get('name',''),'CLAUDE_REVISION');p=e['pricing'];a,b=RATES[m];need(0<=D(p['prompt'])<=a and 0<=D(p['completion'])<=b and D(p.get('request','0'))==0,'RATE_DRIFT');need('max_tokens' in e.get('supported_parameters',[]),'MAXTOK_UNSUPPORTED');n=max(x['context_screen_prompt_tokens'] for x in plan if x['model']==m);need(type(e['context_length']) is int and n+MAXOUT<=e['context_length'] and type(e['max_completion_tokens']) is int and MAXOUT<=e['max_completion_tokens'] and (e.get('max_prompt_tokens') is None or n<=e['max_prompt_tokens']),'CONTEXT_SCREEN');return {'model':m,'tag':e['tag'],'endpoint':e,'max_proxy_screen_prompt':n,'context_screen_only':True,'temperature_advertised':'temperature' in e.get('supported_parameters',[])}
def get_routes(root,key,plan):
 checks=[];d=root/('ENDPOINT_CHECK_'+uuid.uuid4().hex[:12]);d.mkdir()
 for m in MODELS:
  st=time.perf_counter();req=urllib.request.Request('https://openrouter.ai/api/v1/models/'+GET_SLUG[m]+'/endpoints',headers={'Authorization':'Bearer '+key},method='GET')
  with opener().open(req,timeout=60) as resp:need(resp.status==200,'ENDPOINT_HTTP');raw=resp.read(MAXBODY+1)
  need(len(raw)<=MAXBODY and key.encode() not in raw,'ENDPOINT_BODY');write(d/(m+'.json'),raw);x=endpoint_check(json.loads(raw)['data'],m,plan);x.update(raw_sha256=sha(raw),wall_seconds=time.perf_counter()-st,utc=tm.utc());checks.append(x)
 put(d/'CHECKS.json',checks);return checks
def loc(root,e):return root/'attempts'/e['instance_id']/e['model']/e['arm']
def usage(x,m):
 u=x['usage'];need(all(type(u.get(k)) is int and u[k]>=0 for k in ('prompt_tokens','completion_tokens','total_tokens')) and u['total_tokens']==u['prompt_tokens']+u['completion_tokens'] and u['completion_tokens']<=MAXOUT,'USAGE');c=D(str(u['cost']));need(c.is_finite() and c>=0,'COST');return u
def route(x,m):return (x.get('model')=='qwen/qwen3-coder' and x.get('provider') in ('DeepInfra','DeepInfra Turbo','deepinfra/turbo')) if m=='QWEN' else (x.get('model') in (ct.MODEL,GET_SLUG[m]) and x.get('provider') in ('Claude AWS','Claude Platform on AWS','Claude on AWS','claude-on-aws'))
def scan(root,plan):
 rows=[]
 for e in plan:
  d=loc(root,e);r=dict(e,state='UNSENT');rows.append(r)
  if not d.exists():continue
  need(read(d/'LOCK.json')==e,'LOCK_DRIFT');r['state']='LOCKED_UNKNOWN_NO_REPLAY';p=d/'TRANSPORT.json'
  if not p.exists():continue
  t=read(p);need(t['request_sha256']==e['request_sha256'],'TRANSPORT_DRIFT');r.update(state='ATTEMPTED_NO_REPLAY',transport=t,transport_sha256=hf(p));h=t.get('response_sha256')
  if h is None:continue
  f=d/'RAW_RESPONSE.bin';pin(f,h)
  if t['http']!=200:continue
  try:
   x=read(f);u=usage(x,e['model']);r.update(usage=u,known_cost_usd=str(u['cost']),normalized_telemetry=tm.normalized(x,t['telemetry']),route_verified=route(x,e['model']),price_guard_pass=D(str(u['cost']))<=D(e['guard_usd']),response_contract_ok=isinstance(x.get('choices'),list) and bool(x['choices']) and not x.get('error'))
  except (ValueError,KeyError,TypeError,RuntimeError,decimal.InvalidOperation):r['usage_invalid']=True
 return rows
def accepted(r):return r.get('route_verified') is True and r.get('price_guard_pass') is True and r.get('response_contract_ok') is True and 'known_cost_usd' in r
def totals(rows):return (sum((D(x['known_cost_usd']) for x in rows if 'known_cost_usd' in x),D(0)),sum((D(x['guard_usd']) for x in rows if x['state']!='UNSENT' and 'known_cost_usd' not in x),D(0)),sum((D(x['guard_usd']) for x in rows if x['state']=='UNSENT'),D(0)))
def next_guard(rows):
 return next((D(x['guard_usd']) for x in rows if x['state']=='UNSENT'),D(0))
def affordable(rows):
 known,reserve,_=totals(rows)
 return known+reserve+next_guard(rows)<=BUDGET
def gate(rows,next_required=True):
 need(all(x['state']=='UNSENT' or accepted(x) for x in rows),'UNRESOLVED_ATTEMPT_NO_REPLAY')
 known,reserve,_=totals(rows);need(known+reserve<=BUDGET,'OBSERVED_OR_RESERVED_BUDGET_EXCEEDED')
 if next_required:need(affordable(rows),'BUDGET_GUARD')
def post(root,prior,e,key):
 p=reqpath(prior,e);raw=p.read_bytes();need(sha(raw)==e['request_sha256'] and key.encode() not in raw,'WIRE_DRIFT');validate(raw,e['model']);d=loc(root,e);d.mkdir(parents=True,exist_ok=False);put(d/'LOCK.json',e);st=time.perf_counter();cpu=time.process_time();utc=tm.utc();h=None;status=None;body=None;headers={};err=None
 try:
  req=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',data=raw,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST')
  try:
   with opener().open(req,timeout=600) as resp:h=time.perf_counter();status=resp.status;headers=tm.safe_headers(resp.headers);body=resp.read(MAXBODY+1)
  except urllib.error.HTTPError as ex:h=time.perf_counter();status=ex.code;headers=tm.safe_headers(ex.headers);body=ex.read(MAXBODY+1)
 except Exception as ex:err=type(ex).__name__;status=None
 end=time.perf_counter();t={'request_sha256':e['request_sha256'],'http':status,'error_type':err,'telemetry':{'started_utc':utc,'completed_utc':tm.utc(),'response_wall_seconds':end-st,'http_headers_seconds':None if h is None else h-st,'body_read_seconds':None if h is None else end-h,'client_cpu_seconds':time.process_time()-cpu,'request_bytes':len(raw),'provider_headers_raw':headers,'process_resources':tm.process_resources()}}
 if body is not None and key.encode() not in body and key not in json.dumps(t) and len(body)<=MAXBODY:write(d/'RAW_RESPONSE.bin',body);t.update(response_sha256=sha(body),response_bytes=len(body))
 else:
  t['telemetry']['provider_headers_raw']={}
  t.update(http=None,error_type='UNAVAILABLE_OR_UNSAFE_BODY',response_sha256=None)
 put(d/'TRANSPORT.json',t)
def main(a):
 st=time.perf_counter();cpu=time.process_time();root=a.wp2/'audit_results'/NAME/RID;root.mkdir(parents=True,exist_ok=True);r={'status':'STOP_REVIEW','phase':a.mode,'admission':'EXPLORATORY_ONLY','confirmatory':False,'human_review':'NOT_PERFORMED','policy':'HARD_SCOPED_CONTEXT_AND_WRITE','source_v39_sha256':PIN,'nonoracle_seal_sha256':NON,'amendment_sha256':AMEND,'local_artifacts':str(root),'new_embedding_posts':0,'new_sip_posts':0,'new_behavioral_test_runs':0,'billing_complete':False,'new_attempt_locks':0,'provider_context_guaranteed':False,'budget_revision':'V40.1','budget_policy':'KNOWN_PLUS_UNKNOWN_RESERVE_PLUS_NEXT_REQUEST_GUARD','original_request_lineage':NAME,'next_request_guard_usd':None};plan=None;initial=None;session=root/'SESSION.lock';held=False;wait=0
 try:
  key=os.environ.pop('OPENROUTER_API_KEY',None);need((a.mode=='preflight' and not key) or (a.mode=='paid' and key and a.auth==AUTH),'AUTH_OR_KEY');prior,plan,tok=inputs(a.wp2);ensure(root/'PLAN.json',plan);r['plan_sha256']=hf(root/'PLAN.json');r['tokenizer_sha256']=tok;rows=scan(root,plan);initial=sum(x['state']!='UNSENT' for x in rows);gate(rows,False);ledger=sha(enc(rows));need(not session.exists(),'SESSION_ACTIVE')
  if a.mode=='preflight':r['status']='NO_UNSENT' if initial==144 else ('READY_NOT_AUTHORIZED' if affordable(rows) else 'BUDGET_PAUSED_NO_POST')
  else:
   need(a.ledger==ledger and initial<144,'LEDGER_OR_EMPTY');gate(rows);write(session,b'V40 active\n');held=True;r['endpoint_checks']=get_routes(root,key,plan)
   for e,row in zip(plan,rows):
    if accepted(row):continue
    current=scan(root,plan);gate(current,False)
    if not affordable(current):r['status']='BUDGET_PAUSED_NO_POST';break
    need(next(x for x in current if x['state']=='UNSENT')['request_sha256']==e['request_sha256'],'QUEUE_DRIFT')
    t=time.perf_counter();time.sleep(COOLDOWN);wait+=time.perf_counter()-t
    current=scan(root,plan);gate(current,False)
    if not affordable(current):r['status']='BUDGET_PAUSED_NO_POST';break
    need(current[plan.index(e)]['state']=='UNSENT' and next(x for x in current if x['state']=='UNSENT')==current[plan.index(e)],'QUEUE_DRIFT')
    print('REPAIR_POST='+e['instance_id']+' '+e['model']+' '+e['arm'],flush=True);post(root,prior,e,key);current=scan(root,plan);gate(current,False)
    known,reserve,_=totals(current);print('KNOWN_REPAIR_COST_USD='+str(known)+' REMAINING_AFTER_RESERVE_USD='+str(BUDGET-known-reserve),flush=True)
   else:r['status']='V40_144_REPAIR_RESPONSES_COMPLETE_EXPLORATORY_ONLY'
 except BaseException as ex:r['stop']=str(ex) if str(ex).startswith('STOP_') else type(ex).__name__
 finally:
  if held:session.unlink()
  if plan is not None:
   try:
    rows=scan(root,plan);n=sum(x['state']!='UNSENT' for x in rows);r.update(tasks=rows,ledger_sha256=sha(enc(rows)),unsent_count=144-n,cumulative_attempt_locks=n,new_attempt_locks=None if initial is None else n-initial,accepted_count=sum(accepted(x) for x in rows),http_200_count=sum(x.get('transport',{}).get('http')==200 for x in rows));r['known_cost_usd'],r['unknown_cost_reserve_estimate_usd'],r['unsent_guard_estimate_usd']=map(str,totals(rows));r['guard_total_usd']=str(sum(totals(rows)));known,reserve,_=totals(rows);r['next_request_guard_usd']=str(next_guard(rows));r['remaining_after_reserve_usd']=str(BUDGET-known-reserve);r['next_request_affordable']=affordable(rows);r['full_remaining_guard_is_diagnostic_only']=True;r['resource_summary']={m:{a:tm.aggregate([x for x in rows if x['model']==m and x['arm']==a]) for a in ARMS} for m in MODELS};r['all_attempt_transport_summary']={k:tm.describe([x['transport']['telemetry'][k] for x in rows if x.get('transport',{}).get('telemetry',{}).get(k) is not None],n) for k in ('response_wall_seconds','http_headers_seconds','body_read_seconds','client_cpu_seconds')}
   except Exception:r['status']='STOP_REVIEW';r['rescan']='BLOCKED'
  r.update(stage_wall_seconds=time.perf_counter()-st,stage_cpu_seconds=time.process_time()-cpu,measured_cooldown_seconds=wait,process_resources=tm.process_resources(),planning_budget_usd=str(BUDGET),evaluation='NOT_RUN');a.download.mkdir(parents=True,exist_ok=True);p=a.download/('T11_DJANGO_FRESH_REPAIR_DISPATCH_V40_1_20261128_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
  with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',enc(r))
  print(json.dumps(r,indent=2));print('SAFE_RESULT='+str(p)+' SHA256='+hf(p));print('DISPATCH_READY='+('YES' if r['status']=='READY_NOT_AUTHORIZED' else 'NO'));print('UNSENT_COUNT='+str(r.get('unsent_count',-1)));print('LEDGER_SHA256='+str(r.get('ledger_sha256','NONE')))
 return 0 if r['status'] in ('READY_NOT_AUTHORIZED','NO_UNSENT','BUDGET_PAUSED_NO_POST','V40_144_REPAIR_RESPONSES_COMPLETE_EXPLORATORY_ONLY') else 40
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);p.add_argument('--mode',choices=['preflight','paid'],required=True);p.add_argument('--auth');p.add_argument('--ledger');raise SystemExit(main(p.parse_args()))
