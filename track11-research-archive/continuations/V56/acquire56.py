"""Frozen 19 SIP requests; no embedding, scoring, repair or evaluator access."""
import argparse, hashlib, json, math, os, re, sys, time, uuid, zipfile, urllib.request, urllib.error, socket
from unittest.mock import patch
from pathlib import Path as P
from decimal import Decimal as D
H=P(__file__).resolve().parent
NAME='T11_V56_RQ3_SIP_ACQUISITION'
PIN55='4c5e743fa748fdc3e896995d028faa8f479486c7a5161226591039373d81d9ff'
MAN55='9ac1c780f024c9ad516fd9e6cac7395377f6784cefa393b6bbca9dbe3c2fffdc'
SEAL55='65c83ef57a09256af368509638e734652c84d491df4bf26494c8dcd206989dfb'
PIN53='ae44c573efce0b17a9e17f0f6511aab5b3e64da1fd1ef9895f3142d0f1783a4a'
PIN54='aba482efb75d9c361c6e669ff26ef0cdb75784a33294669f4e2bd963ce530e05'
SEAL53='ef0170b03d2b04ba1fedf63f6f4d09a05aa175958beaf7463ce17dcabb88f804'
AUTH='AUTHORIZE_V56_19_SEALED_SIP_USD_0_60_NO_REPAIR'
CAP=D('.60'); IN=D('.0000003'); OUT=D('.000001'); URL='https://openrouter.ai/api/v1/'
FILES={'DENSE_RANKS.json','PRIVATE_PARENT_HISTORY.json','FILE_HISTORY_COUNTS.json','EPISODIC_SIGNALS.json','COCHANGE_TOP1.json','SIP_REQUEST.json','CANDIDATE_MAP.json','CANDIDATE_UNIVERSE.json'}
def need(ok,s):
 if not ok:raise RuntimeError('STOP_'+s)
def hf(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def pin(p,h):need(p.is_file() and not p.is_symlink() and hf(p)==h,'PIN_'+p.name)
def read(p):return json.loads(p.read_bytes())
def put(p,x):
 with p.open('xb') as f:f.write(json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode());f.flush();os.fsync(f.fileno())
def load(p,h):
 pin(p,h)
 with zipfile.ZipFile(p) as z:
  need(z.namelist()==['REPORT.json'] and z.testzip() is None,'ZIP');return json.loads(z.read('REPORT.json'))
def summary(r):
 need(r['status']=='V55_DENSE_HISTORY_COMPLETE_SIP_NOT_AUTHORIZED' and r['offline_seal_sha256']==SEAL55 and r['source_v53_sha256']==PIN53 and r['source_v54_sha256']==PIN54 and r['code_vectors']==19962 and r['query_vectors']==19 and r['sip_requests_sealed']==19 and r['new_model_posts']==0 and r['new_image_pulls']==0 and r['new_behavioral_test_runs']==0 and not r['dispatch_authorized'] and not r['gold_read'] and not r['confirmatory'],'V55_STATE')
 need([x['ordinal'] for x in r['tasks']]==list(range(1,20)) and sum(x['files'] for x in r['tasks'])==15161 and D(r['historical_sip_guard_usd'])==D('.5305978') and r['sip_endpoint_gate']=='PASS','V55_TOTALS')
 return {**{k:v for k,v in r.items() if k not in ('local_artifacts','tasks')},'source_report_sha256':PIN55,'tasks_ready':19,'candidate_file_incidences':15161,'sum_task_wall_seconds':sum(x['wall_seconds'] for x in r['tasks'])}
def deps(wp):
 k=wp/'kits'/'T11_V55_RQ3_DENSE_HISTORY_PREFLIGHT';m=k/'SHA256SUMS.txt';pin(m,MAN55);seen=set()
 for l in m.read_text().splitlines():
  a=re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9_.-]+)',l);need(a is not None and a[2] not in seen,'MANIFEST');pin(k/a[2],a[1]);seen.add(a[2])
 sys.path.insert(0,str(k));import prepare55 as v
 need(P(v.__file__).resolve().parent==k.resolve(),'IMPORT55');a,p,tm=v.dep(wp);return v,a,p,tm

def guard(s):return IN*(s['prompt_utf8_bytes']+1024)+OUT*16384

def contract(req,mp,uni,s,p1):
 need(set(req)=={'model','messages','temperature','max_tokens','stream','response_format','provider'} and req['model']=='qwen/qwen3-coder' and req['provider']=={'order':['deepinfra/turbo'],'allow_fallbacks':False,'require_parameters':True} and req['temperature']==0 and req['max_tokens']==16384 and req['stream'] is False,'ROUTE')
 msg=req['messages'];need(len(msg)==1 and set(msg[0])=={'role','content'} and msg[0]['role']=='user' and isinstance(msg[0]['content'],str) and len(msg[0]['content'].encode())==s['prompt_utf8_bytes'],'PROMPT')
 n=len(uni);need(set(mp)==set(range(1,n+1)) and len(set(mp.values()))==n and set(mp.values())=={x['path'] for x in uni},'MAP')
 need(req['response_format']=={'type':'json_schema','json_schema':{'name':'real_commit_p1_common','strict':True,'schema':p1.p1_common_schema(n)}},'SCHEMA')
 need(guard(s)==D(s['historical_guard_usd']) and s['context_screen_tokens']+16384<=262144,'GUARD')

def inputs(wp,source,v,a,p):
 rep=load(source,PIN55);need(summary(rep)==read(H/'V55_SUMMARY.json'),'SUMMARY');root=wp/'audit_results'/v.NAME/'b4a1c2a6c216';pin(root/'OFFLINE_SEAL_LOCAL.json',SEAL55);pin(root/'SIP_ENDPOINT_RAW_LOCAL.json',rep['endpoint_receipt_sha256']);seal=read(root/'OFFLINE_SEAL_LOCAL.json');need(seal['status']=='OFFLINE_SIGNALS_COMPLETE_SIP_NOT_AUTHORIZED' and seal['source_v53_sha256']==PIN53 and seal['source_v54_sha256']==PIN54 and seal['selection_seal_sha256']==SEAL53 and seal['protocol_sha256']==p.PROTOCOL and seal['roster_sha256']==p.ROSTER and seal['graph_mode']=='OFF' and not seal['dispatch_authorized'],'SEAL')
 old=wp/'audit_results'/'T11_V53_RQ3_OFFLINE_SELECTION_PREFLIGHT'/'da678f51ea07';pin(old/'SELECTION_SEAL.json',SEAL53);ss=read(old/'SELECTION_SEAL.json');need(seal['source_pins']==ss['source_pins'] and seal['classifier_sha256']==ss['classifier_sha256'] and len(ss['source_pins'])==11,'SELECTOR_PINS')
 rows=p.roster(wp);k,r,_,_,_,_,_,v6=p.deps(wp);p.pin(k/'deployment_artifact.json',seal['classifier_sha256']);v6.load_model(k/'deployment_artifact.json')
 for n,h in seal['source_pins'].items():p.pin(wp/n,h)
 mods=v6.source_modules(wp/'active'/'d7-r4-integration'/'src');p1=mods['p1_evaluation'];tasks=seal['tasks'];specs=ss['sip_requests'];need(len(tasks)==len(rows)==len(specs)==19,'COUNTS');queue=[]
 for j,(t,x,s,rr) in enumerate(zip(tasks,rows,specs,rep['tasks'],strict=True),1):
  i=x['instance_id'];need(t['instance_id']==s['instance_id']==i and t['sip_spec']==s and t['parent']==x['parent'] and t['ancestor_count']==x['ancestor_count'] and t['files']==rr['files'] and t['sip_prompt_bytes']==rr['sip_prompt_bytes'] and set(t['files_sha256'])==FILES,'TASK_JOIN');folder=root/i
  for n,h in t['files_sha256'].items():pin(folder/n,h)
  for n,h in [('SIP_REQUEST.json','request_sha256'),('CANDIDATE_MAP.json','map_sha256'),('CANDIDATE_UNIVERSE.json','universe_sha256')]:pin(folder/n,s[h]);pin(old/'tasks'/i/n,s[h])
  req=read(folder/'SIP_REQUEST.json');mp={int(k):v for k,v in read(folder/'CANDIDATE_MAP.json').items()};uni=read(folder/'CANDIDATE_UNIVERSE.json');contract(req,mp,uni,s,p1);need(len(mp)==t['files'],'FILE_COUNT');queue.append((s,folder,mp))
 need(sum((guard(s) for s,_,_ in queue),D(0))==D('.5305978'),'TOTAL_GUARD');print('SEALED_SIP_REQUESTS_VERIFIED=19; OFFLINE_SIGNALS_VERIFIED=19',flush=True);return queue,r,v6,p1

def transport(url,r,tm,key,body):
 need(url==URL+'chat/completions' and bool(key) and key.encode() not in body,'POST_ROUTE')
 req=urllib.request.Request(url,data=body,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST');op=urllib.request.build_opener(r.NoRedirect(),urllib.request.ProxyHandler({}));st=time.perf_counter();cpu=time.process_time()
 try:
  try:resp=op.open(req,timeout=600)
  except urllib.error.HTTPError as e:resp=e
  with resp:
   headers_at=time.perf_counter();raw=resp.read(100*1024*1024+1);code=int(resp.code);hs=tm.safe_headers(resp.headers)
  end=time.perf_counter();need(len(raw)<=100*1024*1024,'RESPONSE_SIZE');need(key.encode() not in raw and all(key not in x for x in hs.values()),'SECRET_RESPONSE')
  return raw,{'http':code,'response_wall_seconds':end-st,'http_headers_seconds':headers_at-st,'body_read_seconds':end-headers_at,'client_cpu_seconds':time.process_time()-cpu,'provider_headers_raw':hs,'response_sha256':hashlib.sha256(raw).hexdigest(),'response_bytes':len(raw),'request_bytes':len(body)}
 except urllib.error.URLError:raise RuntimeError('STOP_NETWORK_AMBIGUOUS_NO_REPLAY') from None

def check_endpoint(folder,queue,v,a,r,key=None):
 raw,t=a.http(URL+'models/qwen/qwen3-coder/endpoints',r,key);r.write(folder/'ENDPOINT_RAW.json',raw);put(folder/'ENDPOINT_TRANSPORT.json',t);need(t['http']==200,'ENDPOINT_HTTP');e=v.endpoint(json.loads(raw)['data'],[s for s,_,_ in queue]);put(folder/'ENDPOINT_CHECK.json',e);return e

def usage(obj):
 u=obj.get('usage');need(isinstance(u,dict) and all(type(u.get(k)) is int and u[k]>=0 for k in ('prompt_tokens','completion_tokens','total_tokens')) and u['total_tokens']==u['prompt_tokens']+u['completion_tokens'],'USAGE');c=u.get('cost');need(type(c) in (float,int) and math.isfinite(c) and c>=0,'COST');return u,D(str(c))
def execute(base,queue,v,a,r,v6,p1,tm,key,rep):
 base.mkdir(parents=True,exist_ok=False);put(base/'AUTHORIZATION.json',{'authorization':AUTH,'cap_usd':str(CAP),'source_sha256':PIN55,'offline_seal_sha256':SEAL55,'max_posts':19});rep['endpoint']=check_endpoint(base,queue,v,a,r,key);groups=base/'groups';groups.mkdir();cost=D(0);seen=set()
 for j,(s,folder,mp) in enumerate(queue,1):
  need(cost+sum((guard(t) for t,_,_ in queue[j-1:]),D(0))<=CAP,'BUDGET_GUARD');f=folder/'SIP_REQUEST.json';pin(f,s['request_sha256']);body=f.read_bytes();need(key.encode() not in body,'SECRET_BODY');d=groups/f'{j:02d}';d.mkdir();put(d/'ATTEMPT_STARTED.json',{'ordinal':j,'request_sha256':s['request_sha256'],'offline_seal_sha256':SEAL55,'max_posts':1});rep['new_model_posts']+=1;rep['new_sip_posts']+=1;rep['unresolved_attempt_guard_usd']=str(guard(s));print(f'SIP_POST={j}/19',flush=True)
  raw,t=transport(URL+'chat/completions',r,tm,key,body);r.write(d/'RAW_RESPONSE.bin',raw);put(d/'TRANSPORT.json',t);receipt={'ordinal':j,'request_sha256':s['request_sha256'],'response_sha256':hf(d/'RAW_RESPONSE.bin'),'transport_sha256':hf(d/'TRANSPORT.json'),'http':t['http'],'transport':t};rep['attempt_receipts'].append(receipt)
  try:
   obj=json.loads(raw);u,c=usage(obj);cost+=c;rep['known_cost_usd']=str(cost);rep['unresolved_attempt_guard_usd']='0';receipt.update(usage=u,normalized_telemetry=tm.normalized(obj,t),reported_cost_usd=str(c))
  except (ValueError,RuntimeError,TypeError,AttributeError):raise RuntimeError('STOP_HTTP_'+str(t['http'])+'_OR_USAGE_NO_REPLAY') from None
  need(t['http']==200,'HTTP_'+str(t['http'])+'_NO_REPLAY');need(len(raw)<=8*1024*1024,'RESPONSE_SIZE');need(c<=IN*u['prompt_tokens']+OUT*u['completion_tokens']+D('.00000001') and c<=guard(s) and cost<=CAP and u['completion_tokens']<=16384,'PRICE_GUARD');ids=obj.get('id');need(isinstance(ids,str) and bool(ids) and ids not in seen,'RESPONSE_ID');selected,verified=v6.validate_response(obj,p1,mp);need(verified==u,'USAGE_JOIN');seen.add(ids);receipt.update(sip_files=len(selected),accepted=True);put(d/'ACCEPTED.json',{**receipt,'selected_files':sorted(selected)});receipt['accepted_sha256']=hf(d/'ACCEPTED.json');rep['accepted_sip_requests']+=1;print(f'ACCEPTED={j}/19 KNOWN_COST_USD={cost}',flush=True)
  if j<len(queue):st=time.perf_counter();time.sleep(5);rep['cooldown_seconds']+=time.perf_counter()-st
 need(rep['accepted_sip_requests']==19,'FINAL_COUNT');rep['status']='V56_SIP_COMPLETE_EXPLORATORY_BILLING_PENDING'

def main(args):
 st=time.perf_counter();cpu=time.process_time();base=args.wp2/'audit_results'/NAME/'b4a1c2a6c216';rep={'status':'STOP_REVIEW','mode':args.mode,'source_v55_sha256':PIN55,'offline_seal_sha256':SEAL55,'new_model_posts':0,'new_sip_posts':0,'accepted_sip_requests':0,'new_embedding_posts':0,'new_repair_posts':0,'new_behavioral_test_runs':0,'new_image_pulls':0,'gold_read':False,'confirmatory':False,'billing_complete':False,'automatic_retry':False,'fallback':False,'planning_cap_usd':str(CAP),'known_cost_usd':'0','unresolved_attempt_guard_usd':'0','cooldown_seconds':0.,'attempt_receipts':[],'local_artifacts':str(base)};tm=None
 try:
  key=os.environ.pop('OPENROUTER_API_KEY',None);need(not sys.flags.optimize and ((args.mode=='preflight' and not key) or (args.mode=='paid' and bool(key) and args.authorization==AUTH)),'AUTH_KEY');need(not base.exists(),'EXISTING_DISPATCH_REVIEW_NO_REPLAY');v,a,p,tm=deps(args.wp2)
  with patch.object(socket.socket,'connect',p.no_net),patch.object(socket.socket,'connect_ex',p.no_net),patch.object(socket,'create_connection',p.no_net):queue,r,v6,p1=inputs(args.wp2,args.source,v,a,p)
  rep['historical_guard_usd']=str(sum((guard(s) for s,_,_ in queue),D(0)))
  if args.mode=='preflight':
   folder=base.parent/('preflight_'+uuid.uuid4().hex[:12]);folder.mkdir(parents=True);rep['endpoint']=check_endpoint(folder,queue,v,a,r);rep['endpoint_check_sha256']=hf(folder/'ENDPOINT_CHECK.json');rep['status']='V56_READY_NOT_AUTHORIZED'
  else:execute(base,queue,v,a,r,v6,p1,tm,key,rep)
 except BaseException as e:
  msg=str(e);rep['stop']=msg if re.fullmatch(r'STOP_[A-Za-z0-9_.-]+',msg) else type(e).__name__
 finally:
  rep.update(wall_seconds=time.perf_counter()-st,client_cpu_seconds=time.process_time()-cpu,client_process_resources=tm.process_resources() if tm else None,resource_summary=tm.aggregate(rep['attempt_receipts']) if tm else None,unsent_count=19-rep['new_sip_posts']);z=args.download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
  with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',json.dumps(rep,sort_keys=True,indent=2,allow_nan=False))
  for k in ('status','stop','new_model_posts','accepted_sip_requests','known_cost_usd','unresolved_attempt_guard_usd','unsent_count'):print(k.upper()+'='+str(rep.get(k,'NONE')))
  print('SAFE_RESULT='+str(z)+' SHA256='+hf(z));return 0 if rep['status'] in ('V56_READY_NOT_AUTHORIZED','V56_SIP_COMPLETE_EXPLORATORY_BILLING_PENDING') else 56
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=P,required=True);ap.add_argument('--source',type=P,required=True);ap.add_argument('--download',type=P,required=True);ap.add_argument('--mode',choices=['preflight','paid'],required=True);ap.add_argument('--authorization');raise SystemExit(main(ap.parse_args()))
