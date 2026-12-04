"""V54: exact sealed embeddings only. No SIP/repair, no fallback/retry, no evaluator access."""
import argparse, collections, json, os, re, sys, time, urllib.request, urllib.error, uuid, zipfile
from decimal import Decimal as D
from pathlib import Path as P
import preflight53 as p
import telemetry36 as tm
H=P(__file__).resolve().parent
NAME='T11_V54_RQ3_EMBEDDING_ACQUISITION'
SOURCE='ae44c573efce0b17a9e17f0f6511aab5b3e64da1fd1ef9895f3142d0f1783a4a'
SEAL='ef0170b03d2b04ba1fedf63f6f4d09a05aa175958beaf7463ce17dcabb88f804'
PLAN='0bc63f73761f6e158028d2468367ac53a7b37dbc2fb95eb9b1fe9a0c9758bb93'
AUTH='AUTHORIZE_V54_127_SEALED_EMBEDDINGS_USD_0_02_NO_SIP_OR_REPAIR'
CAP=D('.02'); RATE=D('.00000001'); BASE='https://openrouter.ai/api/v1/'
need=p.need

def guard(s):return D(s['local_tokens']+16*len(s['keys']))*RATE

def verify_specs(root,plan,seal,rows,r,tok):
 specs=seal['requests'];code=[s for s in specs if s['kind']=='CODE'];query=[s for s in specs if s['kind']=='QUERY'];ids=[x['instance_id'] for x in rows]
 need(len(specs)==127 and len(code)==108 and len(query)==19 and specs==code+query,'REQUEST_COUNT')
 need([s['id'] for s in code]==[f'C{j:04d}' for j in range(1,109)] and [s['id'] for s in query]==[f'Q{j:02d}' for j in range(1,20)],'REQUEST_ORDER')
 need([s['keys'] for s in code]==plan['code_batch_keys'] and [s['keys'] for s in query]==[[i] for i in ids],'KEY_ORDER')
 flat=[k for s in code for k in s['keys']];missing=plan['missing_unit_utf8_lengths'];hits=plan['cached_unit_sources'];need(len(flat)==len(set(flat))==len(missing)==491 and set(flat)==set(missing) and len(hits)==19471 and not set(hits)&set(missing),'CACHE_COVERAGE')
 need(set(plan['maps'])==set(ids)==set(plan['query_requests']),'MAPS')
 need({x.name for x in (root/'embedding_requests').iterdir()}=={s['id']+'.json' for s in specs},'REQUEST_LAYOUT')
 for s in specs:
  f=root/'embedding_requests'/(s['id']+'.json');p.pin(f,s['request_sha256']);b=f.read_bytes();q=json.loads(b);texts=q['input'];need(type(texts) is list and len(texts)==len(s['keys']) and all(isinstance(t,str) and t.strip() for t in texts),'TEXTS');need(len(b)==s['bytes'] and b==r.body_for(texts),'WIRE_CONTRACT')
  n=sum(len(tok.encode(t,add_special_tokens=True).ids) for t in texts);need(n==s['local_tokens'] and 0<n<=r.LIMIT,'TOKEN_COUNT')
  for k,t in zip(s['keys'],texts):
   bb=t.encode();need((p.sha(bb)==k and len(bb)==missing[k]) if s['kind']=='CODE' else (p.sha(bb)==plan['query_requests'][k]['sha256'] and len(bb)==plan['query_requests'][k]['bytes']),'TEXT_IDENTITY')
 need(sum(s['local_tokens'] for s in code)==1279550 and sum(s['local_tokens'] for s in query)==6244 and sum(map(guard,specs))==D('.01293954'),'TOKEN_GUARD')
 return specs

def inputs(wp,source):
 p.pin(source,SOURCE)
 with zipfile.ZipFile(source) as z:
  need(z.namelist()==['REPORT.json'] and z.testzip() is None,'SOURCE_ZIP');report=json.loads(z.read('REPORT.json'))
 need(report['status']=='V53_SELECTION_INPUTS_SEALED_NOT_AUTHORIZED' and report['qualified']==19 and report['new_model_posts']==0 and not report['dispatch_authorized'] and not report['gold_read'] and not report['private_evaluator_files_read'] and report['selection_seal_sha256']==SEAL and report['private_plan_sha256']==PLAN,'SOURCE_STATE')
 root=wp/'audit_results'/'T11_V53_RQ3_OFFLINE_SELECTION_PREFLIGHT'/'da678f51ea07';p.pin(root/'SELECTION_SEAL.json',SEAL);p.pin(root/'PRIVATE_PLAN.json',PLAN);seal=p.read(root/'SELECTION_SEAL.json');plan=p.read(root/'PRIVATE_PLAN.json');rows=p.roster(wp)
 need(seal['status']=='SEALED_NOT_AUTHORIZED' and seal['plan_sha256']==PLAN and seal['protocol_sha256']==p.PROTOCOL and seal['roster_sha256']==p.ROSTER and not seal['dispatch_authorized'] and seal['no_fallback'] is True,'SEAL_CONTRACT')
 k,r,v34,_,_,o,s35,_=p.deps(wp);need(seal['model']==plan['model']==r.MODEL and seal['provider']==plan['provider']==r.PROVIDER and plan['dimension']==4096 and plan['allow_fallbacks'] is False and plan['status']=='PLANNING_ONLY_NOT_AUTHORIZED','MODEL')
 tok,h=r.tokenizer(wp);need(h==seal['tokenizer_sha256'],'TOKENIZER');specs=verify_specs(root,plan,seal,rows,r,tok)
 # Verify the exact old vector union, not a substitute cache. No new BM25 or Docker work.
 idx=p.cache_index(wp,r,v34,o,s35);need(all(idx.get(k)==v for k,v in plan['cached_unit_sources'].items()),'CACHE_DRIFT')
 return root,specs,r

def endpoint(data,r,specs):
 need(data['id']==r.MODEL,'ENDPOINT_MODEL')
 rows=[e for e in data['endpoints'] if e.get('provider_name')==r.PROVIDER or e.get('tag','').split('/')[0].lower()=='deepinfra']
 need(len(rows)==1,'ENDPOINT_ROUTE_AMBIGUOUS_OR_MISSING');e=rows[0];need(e.get('status')==0,'ENDPOINT_UNAVAILABLE')
 price=e['pricing'];need(D(str(price['prompt'])).is_finite() and 0<=D(str(price['prompt']))<=RATE and D(str(price.get('request','0')))==0 and D(str(price.get('completion','0')))==0,'RATE_DRIFT')
 n=max(s['local_tokens'] for s in specs);need(type(e.get('context_length')) is int and e['context_length']>=n and (e.get('max_prompt_tokens') is None or e['max_prompt_tokens']>=n),'CONTEXT_SCREEN')
 return {'tag':e.get('tag'),'provider_name':e.get('provider_name'),'status':e['status'],'context_length':e['context_length'],'prompt_rate':str(price['prompt']),'max_local_batch_tokens':n}

def http(url,r,key=None,body=None):
 headers={'Accept':'application/json'}
 if key:headers['Authorization']='Bearer '+key
 if body is not None:headers['Content-Type']='application/json';need(bool(key) and key.encode() not in body,'KEY_OR_BODY')
 req=urllib.request.Request(url,data=body,headers=headers,method='POST' if body is not None else 'GET');op=urllib.request.build_opener(r.NoRedirect(),urllib.request.ProxyHandler({}));st=time.perf_counter();cpu=time.process_time();headers_at=None
 try:
  try:resp=op.open(req,timeout=180 if body is not None else 30)
  except urllib.error.HTTPError as e:resp=e
  with resp:
   headers_at=time.perf_counter();raw=resp.read(100*1024*1024+1);code=int(resp.code);hs=tm.safe_headers(resp.headers)
  end=time.perf_counter();need(len(raw)<=100*1024*1024,'RESPONSE_SIZE');need(not key or key.encode() not in raw,'SECRET_RESPONSE');need(not key or all(key not in x for x in hs.values()),'SECRET_HEADER')
  return raw,{'http':code,'response_wall_seconds':end-st,'http_headers_seconds':headers_at-st,'body_read_seconds':end-headers_at,'client_cpu_seconds':time.process_time()-cpu,'provider_headers_raw':hs,'response_sha256':p.sha(raw),'response_bytes':len(raw),'request_bytes':len(body) if body is not None else None}
 except urllib.error.URLError:raise RuntimeError('STOP_NETWORK_AMBIGUOUS_NO_REPLAY') from None

def get_check(folder,r,specs,key=None):
 raw,t=http(BASE+'models/'+r.MODEL+'/endpoints',r,key);r.write(folder/'ENDPOINT_RAW.json',raw);r.put(folder/'ENDPOINT_TRANSPORT.json',t);need(t['http']==200,'ENDPOINT_HTTP');check=endpoint(json.loads(raw)['data'],r,specs);r.put(folder/'ENDPOINT_CHECK.json',check);return check

def execute(root,base,specs,r,key,report):
 # No restart in this version: existing dispatch directory is a permanent review gate.
 base.mkdir(exist_ok=False,parents=True);r.put(base/'AUTHORIZATION.json',{'authorization':AUTH,'cap_usd':str(CAP),'source_sha256':SOURCE,'seal_sha256':SEAL,'max_posts':127});groups=base/'groups';groups.mkdir();report['endpoint']=get_check(base,r,specs,key);done=[];cost=D(0);cool=0.;report['known_cost_usd']='0';report['accepted_groups']=0
 for j,s in enumerate(specs):
  need(cost+sum(map(guard,specs[j:]))<=CAP,'REMAINING_BUDGET_GUARD');f=root/'embedding_requests'/(s['id']+'.json');p.pin(f,s['request_sha256']);body=f.read_bytes();need(key.encode() not in body,'SECRET_BODY');d=groups/s['id'];d.mkdir();r.put(d/'ATTEMPT_STARTED.json',{'id':s['id'],'request_sha256':s['request_sha256'],'source_seal_sha256':SEAL,'max_posts':1});report['new_embedding_posts']+=1;report['new_model_posts']+=1;report['unresolved_attempt_guard_usd']=str(guard(s));print('EMBEDDING_POST='+str(j+1)+'/127',flush=True)
  raw,t=http(BASE+'embeddings',r,key,body);r.write(d/'RAW_RESPONSE.bin',raw);r.put(d/'TRANSPORT.json',t);need(t['http']==200,'HTTP_'+str(t['http'])+'_NO_REPLAY');vectors,u=r.validate(raw,s);obj=json.loads(raw);c=D(u['cost_usd']);cost+=c;report['known_cost_usd']=str(cost);tele=tm.normalized(obj,t);vf=d/'PRIVATE_UNIT_VECTORS.json';r.put(vf,{'unit_hashes':s['keys'],'vectors':vectors});a={**s,'usage':u,'vectors_file_sha256':p.hf(vf),'response_sha256':p.sha(raw),'transport_sha256':p.hf(d/'TRANSPORT.json'),'normalized_telemetry':tele};r.put(d/'ACCEPTED.json',a);done.append(a);report['accepted_groups']=len(done);report['accepted_new_code_units']=sum(len(x['keys']) for x in done if x['kind']=='CODE');report['accepted_query_vectors']=sum(len(x['keys']) for x in done if x['kind']=='QUERY');report['unresolved_attempt_guard_usd']='0';report['accepted_usage_receipts']=[{k:x[k] for k in ('id','kind','usage','vectors_file_sha256','response_sha256','transport_sha256','normalized_telemetry')} for x in done];need(cost<=CAP,'REPORTED_CAP_EXCEEDED');need(c<=guard(s),'REQUEST_GUARD_EXCEEDED');print('ACCEPTED='+str(len(done))+' KNOWN_COST_USD='+str(cost),flush=True)
  if j+1<len(specs):st=time.perf_counter();time.sleep(5);cool+=time.perf_counter()-st;report['measured_cooldown_seconds']=cool
 need(report['accepted_groups']==127 and report['accepted_new_code_units']==491 and report['accepted_query_vectors']==19,'FINAL_COUNTS');report['status']='V54_EMBEDDINGS_COMPLETE_EXPLORATORY_BILLING_PENDING'

def main(a):
 st=time.perf_counter();cpu=time.process_time();base=a.wp2/'audit_results'/NAME/'da678f51ea07';report={'status':'STOP_REVIEW','mode':a.mode,'source_sha256':SOURCE,'selection_seal_sha256':SEAL,'protocol_sha256':p.PROTOCOL,'confirmatory':False,'billing_complete':False,'new_embedding_posts':0,'new_model_posts':0,'new_sip_posts':0,'new_repair_posts':0,'new_behavioral_test_runs':0,'new_image_pulls':0,'planning_cap_usd':str(CAP),'local_artifacts':str(base),'provider_vram_bytes':None,'provider_ram_bytes':None,'automatic_retry':False,'fallback':False}
 try:
  key=os.environ.pop('OPENROUTER_API_KEY',None);need((a.mode=='preflight' and not key) or (a.mode=='paid' and bool(key) and a.authorization==AUTH),'AUTH_OR_KEY');need(not base.exists(),'EXISTING_DISPATCH_REVIEW_NO_REPLAY');root,specs,r=inputs(a.wp2,a.source);report.update(verified_requests=len(specs),verified_cached_units=19471,historical_full_guard_usd=str(sum(map(guard,specs))));print('SEALED_REQUESTS_VERIFIED=127; CACHE_VERIFIED=19471',flush=True)
  if a.mode=='preflight':
   folder=base.parent/('preflight_'+uuid.uuid4().hex[:12]);folder.mkdir(parents=True);report['endpoint']=get_check(folder,r,specs);report['endpoint_receipt_sha256']=p.hf(folder/'ENDPOINT_CHECK.json');report['status']='V54_READY_NOT_AUTHORIZED'
  else:execute(root,base,specs,r,key,report)
 except BaseException as e:
  msg=str(e);report['stop']=msg if re.fullmatch(r'STOP_[A-Z0-9_]+',msg) else type(e).__name__
 finally:
  report.update(wall_seconds=time.perf_counter()-st,client_cpu_seconds=time.process_time()-cpu,client_process_resources=tm.process_resources());a.download.mkdir(parents=True,exist_ok=True);z=a.download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
  with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',json.dumps(report,sort_keys=True,indent=2))
  print('STATUS='+report['status']);print('STOP='+report.get('stop','NONE'));print('NEW_MODEL_POSTS='+str(report['new_model_posts']));print('SAFE_RESULT='+str(z)+' SHA256='+p.hf(z));print('V54_READY='+('YES' if report['status']=='V54_READY_NOT_AUTHORIZED' else 'NO'))
 return 0 if report['status'] in ('V54_READY_NOT_AUTHORIZED','V54_EMBEDDINGS_COMPLETE_EXPLORATORY_BILLING_PENDING') else 54
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=P,required=True);ap.add_argument('--source',type=P,required=True);ap.add_argument('--download',type=P,required=True);ap.add_argument('--mode',choices=['preflight','paid'],required=True);ap.add_argument('--authorization');raise SystemExit(main(ap.parse_args()))
