"""V55: revalidate embeddings, run frozen local dense/history signals, keyless SIP endpoint GET only."""
import argparse, collections, hashlib, importlib, json, math, os, re, socket, statistics, sys, time, uuid, zipfile
from pathlib import Path as P
from decimal import Decimal as D
from unittest.mock import patch
H=P(__file__).resolve().parent
PIN54='aba482efb75d9c361c6e669ff26ef0cdb75784a33294669f4e2bd963ce530e05'
PIN53='ae44c573efce0b17a9e17f0f6511aab5b3e64da1fd1ef9895f3142d0f1783a4a'
MAN54='e9a71a99056fdbcc089c7c4459d2c76222dc19594b41df6f22cd94e0cc49904d'
SEAL='ef0170b03d2b04ba1fedf63f6f4d09a05aa175958beaf7463ce17dcabb88f804'
NAME='T11_V55_RQ3_DENSE_HISTORY_PREFLIGHT'
AUTH='AUTHORIZE_V55_LOCAL_DENSE_HISTORY_AND_KEYLESS_SIP_GET_NO_PAID_CALLS'
FIELDS=('id','kind','usage','vectors_file_sha256','response_sha256','transport_sha256','normalized_telemetry')
def need(ok,s):
 if not ok:raise RuntimeError('STOP_'+s)
def hf(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def load(p,h):
 need(hf(p)==h,'SOURCE_PIN')
 with zipfile.ZipFile(p) as z:
  need(z.namelist()==['REPORT.json'] and z.testzip() is None,'SOURCE_ZIP');return json.loads(z.read('REPORT.json'))
def summary(r):
 need(r['status']=='V54_EMBEDDINGS_COMPLETE_EXPLORATORY_BILLING_PENDING' and r['source_sha256']==PIN53 and r['selection_seal_sha256']==SEAL and r['accepted_groups']==r['new_embedding_posts']==r['new_model_posts']==127 and r['accepted_new_code_units']==491 and r['accepted_query_vectors']==19 and r['verified_cached_units']==19471 and not r['billing_complete'] and not r['automatic_retry'] and not r['fallback'] and D(r['unresolved_attempt_guard_usd'])==0 and all(r[k]==0 for k in ('new_repair_posts','new_sip_posts','new_image_pulls','new_behavioral_test_runs')),'V54_STATE')
 rows=r['accepted_usage_receipts'];need(len(rows)==127 and [x['id'] for x in rows]==[f'C{j:04d}' for j in range(1,109)]+[f'Q{j:02d}' for j in range(1,20)],'RECEIPT_ORDER');need(len({x['normalized_telemetry']['response_id'] for x in rows})==127,'DUPLICATE_RESPONSE')
 for x in rows:
  u=x['usage'];t=x['normalized_telemetry'];need(set(x)==set(FIELDS) and x['kind']==('CODE' if x['id'].startswith('C') else 'QUERY') and u['prompt_tokens']==t['input_tokens']==u['total_tokens']==t['total_tokens'] and D(u['cost_usd'])==D(str(t['cost_usd'])) and u['reported_provider']==t['reported_provider']=='DeepInfra' and u['reported_model']==t['reported_model']=='Qwen/Qwen3-Embedding-8B','USAGE_JOIN')
 def agg(rows):
  t=[x['normalized_telemetry'] for x in rows];v=sorted(x['response_wall_seconds'] for x in t);return {'requests':len(rows),'input_tokens':sum(x['input_tokens'] for x in t),'cost_usd':str(sum((D(x['usage']['cost_usd']) for x in rows),D(0))),'api_sum_seconds':sum(v),'api_mean_seconds':statistics.mean(v),'api_median_seconds':statistics.median(v),'api_p95_nearest_rank_seconds':v[math.ceil(.95*len(v))-1],'api_max_seconds':v[-1]}
 total=agg(rows);need(D(total['cost_usd'])==D(r['known_cost_usd'])==D('.01286304') and total['input_tokens']==1286304,'TOTALS')
 return {'source_sha256':PIN54,'source_v53_sha256':PIN53,'selection_seal_sha256':SEAL,'status':r['status'],'billing_complete':False,'confirmatory':False,'cached_units':19471,'new_code_units':491,'query_vectors':19,'total_code_units':19962,'by_kind':{k:agg([x for x in rows if x['kind']==k]) for k in ('CODE','QUERY')},'total':total,'wall_seconds':r['wall_seconds'],'cooldown_seconds':r['measured_cooldown_seconds'],'client_cpu_seconds':r['client_cpu_seconds'],'client_process_resources':r['client_process_resources'],'planning_cap_usd':r['planning_cap_usd'],'remaining_planning_allowance_usd':str(D(r['planning_cap_usd'])-D(total['cost_usd'])),'endpoint':r['endpoint'],'new_embedding_posts':127,'new_sip_posts':0,'new_repair_posts':0,'provider_ram_bytes':None,'provider_vram_bytes':None,'scope':'Report-level recomputation; local raw receipt validation in V55.'}
def dep(wp):
 k=wp/'kits'/'T11_V54_RQ3_EMBEDDING_ACQUISITION';need(hf(k/'SHA256SUMS.txt')==MAN54,'V54_MANIFEST');seen=set()
 for l in (k/'SHA256SUMS.txt').read_text().splitlines():
  a=re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9_.-]+)',l);need(a is not None and a[2] not in seen and hf(k/a[2])==a[1],'V54_FILE');seen.add(a[2])
 sys.path.insert(0,str(k));import acquire54 as a, preflight53 as p, telemetry36 as tm
 for m in (a,p,tm):need(P(m.__file__).resolve().parent==k.resolve(),'IMPORT_DRIFT')
 return a,p,tm

def matrix(plan,specs,report,base,r,p,o,tm):
 import numpy as np
 cached=plan['cached_unit_sources'];missing=plan['missing_unit_utf8_lengths'];keys=sorted(set(cached)|set(missing));idx={k:j for j,k in enumerate(keys)};need(len(cached)==19471 and len(missing)==491 and len(keys)==19962,'MATRIX_KEYS');mat=np.empty((len(keys),4096),np.float32);seen=set();queries={}
 def add(k,v,n):
  need(k in idx and k not in seen,'MATRIX_DUPLICATE_OR_UNKNOWN');mat[idx[k]]=(v.astype(np.float64)/n).astype(np.float32);seen.add(k)
 files=collections.defaultdict(list)
 for k,e in cached.items():files[e['vector_file']].append((k,e))
 for file,entries in files.items():
  f=P(file);p.pin(f,entries[0][1]['vector_sha256']);need(all(e['vector_sha256']==entries[0][1]['vector_sha256'] for k,e in entries),'CACHE_HASH');ks,vs,ns=o.checked_array(p.read(f))
  for k,e in entries:
   j=e['row'];need(ks[j]==k,'CACHE_ROW');add(k,vs[j],ns[j])
 groups=base/'groups';need({x.name for x in groups.iterdir()}=={s['id'] for s in specs},'GROUP_LAYOUT')
 for s,e in zip(specs,report['accepted_usage_receipts'],strict=True):
  d=groups/s['id'];need(not d.is_symlink() and not any(x.is_symlink() for x in d.iterdir()),'GROUP_SYMLINK');a=p.read(d/'ACCEPTED.json');need({k:a[k] for k in FIELDS}==e and all(a[k]==v for k,v in s.items()),'ACCEPTED_JOIN');need(p.read(d/'ATTEMPT_STARTED.json')=={'id':s['id'],'request_sha256':s['request_sha256'],'source_seal_sha256':SEAL,'max_posts':1},'ATTEMPT_LOCK');raw=d/'RAW_RESPONSE.bin';tr=d/'TRANSPORT.json';vf=d/'PRIVATE_UNIT_VECTORS.json';p.pin(raw,e['response_sha256']);p.pin(tr,e['transport_sha256']);p.pin(vf,e['vectors_file_sha256']);t=p.read(tr);need(t['http']==200 and t['response_sha256']==e['response_sha256'] and t['request_bytes']==s['bytes'] and t['response_bytes']==raw.stat().st_size,'TRANSPORT');b=raw.read_bytes();vectors,u=r.validate(b,s);need(u==a['usage'] and tm.normalized(json.loads(b),t)==a['normalized_telemetry'],'RAW_USAGE');obj=p.read(vf);need(obj=={'unit_hashes':s['keys'],'vectors':vectors},'RAW_VECTOR_JOIN');ks,vs,ns=o.checked_array(obj)
  if s['kind']=='QUERY':need(len(ks)==1 and ks[0] not in queries,'QUERY_DUPLICATE');queries[ks[0]]=vs[0]
  else:
   for k,v,n in zip(ks,vs,ns,strict=True):add(k,v,n)
 need(seen==set(keys) and set(queries)==set(plan['maps']),'MATRIX_COVERAGE');return mat,idx,queries

def endpoint(data,specs):
 need(data['id']=='qwen/qwen3-coder','SIP_MODEL');rows=[e for e in data['endpoints'] if e.get('tag')=='deepinfra/turbo'];need(len(rows)==1,'SIP_ROUTE');e=rows[0];need(e.get('status')==0,'SIP_ENDPOINT_UNAVAILABLE');price=e['pricing'];need(0<=D(price['prompt'])<=D('.0000003') and 0<=D(price['completion'])<=D('.000001') and D(price.get('request','0'))==0,'SIP_RATE');n=max(x['context_screen_tokens'] for x in specs);need(type(e['context_length']) is int and n+16384<=e['context_length'] and type(e['max_completion_tokens']) is int and e['max_completion_tokens']>=16384 and (e.get('max_prompt_tokens') is None or n<=e['max_prompt_tokens']),'SIP_CONTEXT');need({'max_tokens','temperature','response_format'}<=set(e.get('supported_parameters',[])),'SIP_PARAMETERS');return {'tag':e['tag'],'status':e['status'],'prompt_rate':price['prompt'],'completion_rate':price['completion'],'context_length':e['context_length'],'max_completion_tokens':e['max_completion_tokens'],'max_proxy_prompt':n,'context_screen_only':True}

def offline(wp,source53,report,out,a,p,tm,result):
 root,specs,r=a.inputs(wp,source53);plan=p.read(root/'PRIVATE_PLAN.json');seal=p.read(root/'SELECTION_SEAL.json');k,_,v34,_,_,o,_,v6=p.deps(wp);base=wp/'audit_results'/a.NAME/'da678f51ea07';need(p.read(base/'AUTHORIZATION.json')=={'authorization':a.AUTH,'cap_usd':str(a.CAP),'source_sha256':a.SOURCE,'seal_sha256':a.SEAL,'max_posts':127},'AUTHORIZATION');r.sanitize_git();os.environ.update(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_ALLOW_PROTOCOL='');source=wp/'active'/'d7-r4-integration'/'src';need(len(seal['source_pins'])==11,'SOURCE_COUNT')
 for n,h in seal['source_pins'].items():p.pin(wp/n,h)
 mods=v6.source_modules(source);extra={}
 for n,h in o.EXTRA.items():
  f=source/(n.replace('.','/')+'.py');p.pin(f,h);m=importlib.import_module(n);need(P(m.__file__).resolve()==f.resolve(),'DENSE_IMPORT');extra[n]=m
 p.pin(k/'deployment_artifact.json',seal['classifier_sha256']);v6.load_model(k/'deployment_artifact.json');st=time.perf_counter();mat,idx,queries=matrix(plan,specs,report,base,r,p,o,tm);result['matrix_validation_seconds']=time.perf_counter()-st;print('VERIFIED_MATRIX=19962 CODE + 19 QUERY',flush=True)
 rows=p.roster(wp);src=wp/'audit_results'/'T11_V50_2_PARENT_RECOVERY'/p.RID;sip=seal['sip_requests'];need(sip==plan['sip_specs'] and len(sip)==19 and [x['instance_id'] for x in sip]==[x['instance_id'] for x in rows],'SIP_ORDER');private=[]
 for j,(x,s) in enumerate(zip(rows,sip,strict=True),1):
  i=x['instance_id'];repo=src/'parents'/i/'repo';issue=src/'public'/i/'request.txt';p.verify_parent(repo,x);p.pin(issue,x['issue_sha256']);inv=plan['maps'][i];folder=root/'tasks'/i;need(p.read(folder/'INVENTORY.json')==inv,'INVENTORY');need(inv['query']['sha256']==x['issue_sha256'],'ISSUE_LINK')
  for n,h in inv['bm25_evidence_sha256'].items():p.pin(folder/n,h)
  for n,h in [('SIP_REQUEST.json','request_sha256'),('CANDIDATE_MAP.json','map_sha256'),('CANDIDATE_UNIVERSE.json','universe_sha256')]:p.pin(folder/n,s[h])
  st=time.perf_counter();cpu=time.process_time();f=out/i;print('DENSE_HISTORY_TASK='+str(j)+'/19',flush=True);rec=o.task_signals({'instance_id':i,'base_commit':x['parent']},repo,inv,issue.read_bytes().decode('utf8'),queries[i],mat,idx,mods,extra['benchmark.issue_grounded.dense'],extra['benchmark.signal.swrank_adapter'],x['ancestor_count'],f)
  for n,h in [('SIP_REQUEST.json','request_sha256'),('CANDIDATE_MAP.json','map_sha256'),('CANDIDATE_UNIVERSE.json','universe_sha256')]:p.pin(f/n,s[h])
  need(rec['files']==len(inv['files']) and rec['sip_prompt_bytes']==s['prompt_utf8_bytes'],'TASK_LINK');rec['bm25_top5']=inv['bm25_top5'];rec['sip_spec']=s;private.append(rec);result['tasks'].append({'ordinal':j,'files':rec['files'],'unique_code_units':rec['unique_code_units'],'ancestor_count':rec['ancestor_count'],'production_changing_commits':rec['production_changing_commits'],'episode_files':rec['episode_files'],'cochange_top1_files':rec['cochange_top1_files'],'sip_prompt_bytes':rec['sip_prompt_bytes'],'wall_seconds':time.perf_counter()-st,'client_cpu_seconds':time.process_time()-cpu});print('TASK_READY='+str(j)+'/19',flush=True)
 need(len(private)==19 and sum(x['files'] for x in private)==15161,'FINAL_COUNTS');p.put(out/'OFFLINE_SEAL_LOCAL.json',{'status':'OFFLINE_SIGNALS_COMPLETE_SIP_NOT_AUTHORIZED','source_v54_sha256':PIN54,'source_v53_sha256':PIN53,'selection_seal_sha256':SEAL,'protocol_sha256':p.PROTOCOL,'roster_sha256':p.ROSTER,'source_pins':seal['source_pins'],'classifier_sha256':seal['classifier_sha256'],'tasks':private,'graph_mode':'OFF','dispatch_authorized':False});result.update(status='V55_DENSE_HISTORY_COMPLETE_SIP_NOT_AUTHORIZED',code_vectors=19962,query_vectors=19,sip_requests_sealed=19,offline_seal_sha256=hf(out/'OFFLINE_SEAL_LOCAL.json'),historical_sip_guard_usd=str(sum((D(x['historical_guard_usd']) for x in sip),D(0))));return r,sip

def main(args):
 st=time.perf_counter();cpu=time.process_time();rid=uuid.uuid4().hex[:12];out=args.wp2/'audit_results'/NAME/rid;out.mkdir(parents=True,exist_ok=False);rep={'status':'STOP_REVIEW','source_v54_sha256':PIN54,'source_v53_sha256':PIN53,'dispatch_authorized':False,'new_model_posts':0,'new_image_pulls':0,'new_behavioral_test_runs':0,'confirmatory':False,'gold_read':False,'tasks':[],'local_artifacts':str(out)}
 tm=None
 try:
  need(not os.environ.get('OPENROUTER_API_KEY') and not sys.flags.optimize,'KEY_OR_OPTIMIZE');report=load(args.v54,PIN54);need(summary(report)==json.loads((H/'V54_SUMMARY.json').read_bytes()),'SUMMARY_DRIFT');a,p,tm=dep(args.wp2);need(input('Type '+AUTH+' or ENTER to stop: ').strip()==AUTH,'OWNER_NOT_APPROVED');p.put(out/'AUTHORIZATION.json',{'authorization':AUTH,'source_v54_sha256':PIN54});
  with patch.object(socket.socket,'connect',p.no_net),patch.object(socket.socket,'connect_ex',p.no_net),patch.object(socket,'create_connection',p.no_net):r,sip=offline(args.wp2,args.v53,report,out,a,p,tm,rep)
  # Keyless GET only. A blocked endpoint does not invalidate already sealed local signals.
  try:
   raw,t=a.http(a.BASE+'models/qwen/qwen3-coder/endpoints',r);r.write(out/'SIP_ENDPOINT_RAW_LOCAL.json',raw);p.put(out/'SIP_ENDPOINT_TRANSPORT_LOCAL.json',t);rep['endpoint_receipt_sha256']=hf(out/'SIP_ENDPOINT_RAW_LOCAL.json');need(t['http']==200,'SIP_ENDPOINT_HTTP');data=json.loads(raw)['data'];rep['sip_endpoint_observed']=[{k:e.get(k) for k in ('tag','status','context_length','max_completion_tokens','pricing')} for e in data['endpoints'] if e.get('tag')=='deepinfra/turbo'];rep['sip_endpoint']=endpoint(data,sip);rep['sip_endpoint_gate']='PASS'
  except Exception as e:rep['sip_endpoint_gate']='BLOCKED';rep['sip_endpoint_stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
 except Exception as e:rep['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
 rep.update(wall_seconds=time.perf_counter()-st,client_cpu_seconds=time.process_time()-cpu,client_process_resources=tm.process_resources() if tm else None);(out/'REPORT.json').write_text(json.dumps(rep,indent=2),encoding='utf8');z=args.download/(NAME+'_SAFE_RESULT_'+rid+'.zip')
 with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',json.dumps(rep,sort_keys=True,indent=2))
 for k in ('status','stop','code_vectors','query_vectors','sip_requests_sealed','sip_endpoint_gate','sip_endpoint_stop','historical_sip_guard_usd'):print(k.upper()+'='+str(rep.get(k,'NONE')))
 print('SAFE_RESULT='+str(z)+' SHA256='+hf(z));print('NEW_MODEL_POSTS=0');return 0 if rep['status']=='V55_DENSE_HISTORY_COMPLETE_SIP_NOT_AUTHORIZED' else 55
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=P,required=True);ap.add_argument('--v53',type=P,required=True);ap.add_argument('--v54',type=P,required=True);ap.add_argument('--download',type=P,required=True);raise SystemExit(main(ap.parse_args()))
