"""V53: offline-only selector inventory and exact selection request preparation.
No model transport, evaluator files, test outcomes, image pulls, or repair execution.
"""
import argparse,collections,hashlib,importlib.util,json,os,re,socket,subprocess,sys,time,uuid,zipfile,shutil
from pathlib import Path as P
from decimal import Decimal
from unittest.mock import patch
import telemetry36 as tm
H=P(__file__).resolve().parent
NAME=H.name; RID='261646dad851'
ADMISSION='ce29dcd302ddcaa349b28a0dba8c49422285e89c1e4769782ecf0909e45da713'
ROSTER='04e88dacd175dce082f8eb1ce8fa281fbec07ec29c3c4bdaae995cb80af2dff1'
PROTOCOL='d426107ae950ddb6053754ffb6e98c6f9887bd76b5ae227b4f029e0613584c94'
V35='T11_DJANGO_FRESH_OFFLINE_SIGNALS_V35_20261128'
MAN35='6e370a029f742c2d114779fea5d49ac67b1c2982e8009e50a8391fa28509fd85'
AUTH='AUTHORIZE_V53_OFFLINE_SELECTION_PREFLIGHT_NO_PAID_CALLS'
V34='T11_DJANGO_FRESH_EMBEDDING_EXECUTION_V34_20261128'
LANE='sha256:d992cc33ef83cacbc16291c1179a30f78520e437fceea3ae45e393d0d7068d33'
BM25='575ca7fa7d0550bfc5a93ea6f59fad5f2082c94a6b46f7e7f6dd0f9c7624b656'
LOCATORS={'main:32:docs:direct','main:32:paths:direct','main:32:scores:tuple_1','main:32:top:direct'}
def need(x,s):
 if not x:raise RuntimeError('STOP_'+s)
def sha(b):return hashlib.sha256(b).hexdigest()
def hf(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def pin(p,h):need(p.is_file() and not p.is_symlink() and hf(p)==h,'PIN_'+p.name)
def read(p):return json.loads(p.read_bytes())
def put(p,x):
 with p.open('xb') as f:f.write(json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode());f.flush();os.fsync(f.fileno())
def manifest(k,expected):
 m=k/'SHA256SUMS.txt';pin(m,expected);seen=set()
 for line in m.read_text().splitlines():
  a=re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9_.-]+)',line);need(a is not None and a[2] not in seen,'MANIFEST_FORMAT');seen.add(a[2]);pin(k/a[2],a[1])
 return seen
def roster(wp):
 root=wp/'audit_results'/'T11_V52_RQ3_PROTOCOL_FREEZE'/RID;pin(root/'ADMISSION.json',ADMISSION);pin(root/'PUBLIC_INPUT_ROSTER_LOCAL.json',ROSTER);a=read(root/'ADMISSION.json');b=read(root/'PUBLIC_INPUT_ROSTER_LOCAL.json');pin(wp/'kits'/'T11_V52_RQ3_PROTOCOL_FREEZE'/'PROTOCOL.md',PROTOCOL)
 need(a['status']=='V52_EXPLORATORY_DESIGN_FROZEN_NOT_DISPATCH_AUTHORIZED' and a['authorization']=='AUTHORIZE_V52_19_EXPLORATORY_TASKS_FREEZE_DESIGN_NO_PAID_CALLS' and a['protocol_sha256']==PROTOCOL and a['public_input_roster_sha256']==ROSTER and a['qualified']==19 and a['excluded']==1 and a['replacements']==0 and a['dispatch_authorized'] is False and a['confirmatory'] is False,'ADMISSION')
 rows=b['tasks'];need(b['status']=='EXPLORATORY_PLANNING_ONLY' and len(rows)==19 and all(len({x[k] for x in rows})==19 for k in ('instance_id','parent','issue_sha256')),'ROSTER')
 for x in rows:
  need(set(x)=={'instance_id','parent','tree','ancestor_count','issue_sha256'} and re.fullmatch(r'django__django-[0-9]+',x['instance_id']) and all(re.fullmatch('[0-9a-f]{40}',x[k]) for k in ('parent','tree')) and re.fullmatch('[0-9a-f]{64}',x['issue_sha256']) and type(x['ancestor_count']) is int and x['ancestor_count']>0,'ROSTER_ROW')
 return rows

def env():
 e={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ('API_KEY','TOKEN','SECRET','PASSWORD','GIT_','PYTHONOPTIMIZE'))};e.update(GIT_TERMINAL_PROMPT='0',GIT_NO_REPLACE_OBJECTS='1',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='');return e
def git(repo,*args):
 p=subprocess.run(['git','--no-optional-locks','-c','safe.directory=*','-c','core.autocrlf=false','-C',str(repo),*args],env=env(),capture_output=True,timeout=300);need(p.returncode==0,'GIT_'+args[0]);return p.stdout.decode('utf8').strip()
def verify_parent(repo,x):
 need(git(repo,'rev-parse','HEAD')==x['parent'] and git(repo,'rev-parse','HEAD^{tree}')==x['tree'],'PARENT_IDENTITY');need(git(repo,'rev-parse','--is-shallow-repository')=='false' and not git(repo,'status','--porcelain','--untracked-files=all') and not git(repo,'remote') and not git(repo,'for-each-ref','--format=%(refname)'),'PARENT_STATE');need(not (repo/'.git'/'objects'/'info'/'alternates').exists() and not list((repo/'.git'/'objects'/'pack').glob('*.promisor')),'EXTERNAL_OBJECTS');need(int(git(repo,'rev-list','--count','HEAD'))==x['ancestor_count'],'ANCESTRY')
def no_net(*a,**kw):raise RuntimeError('STOP_OFFLINE_NETWORK')
def mount(p,t,ro=True):return ['--mount',f'type=bind,source={p.resolve()},target={t}'+(',readonly' if ro else '')]
def run_bm25(repo,req,out,script,trace,n=None):
 out.mkdir(parents=True,exist_ok=False);cmd=['docker','--context','desktop-linux','run','--rm','--pull','never','--network','none','--memory','6g','--cpus','4','--pids-limit','1024','--cap-drop','ALL','--security-opt','no-new-privileges']+mount(script,'/h/select_bm25.py')+mount(trace,'/h/trace_universe.py')+mount(repo,'/repo')+mount(req,'/request.txt')+mount(out,'/out',False)+mount(H/'measure41.sh','/h/measure41.sh')+[LANE,'bash','/h/measure41.sh','python']
 cmd+=['/h/select_bm25.py'] if n is None else ['/h/trace_universe.py','/h/select_bm25.py',str(n),'/out/trace.json'];cmd+=['--repo','/repo','--request','/request.txt','--k',str(5 if n is None else n),'--out','/out/scope.txt','--ranking-out','/out/ranking.json'];st=time.perf_counter()
 with (out/'stdout.log').open('xb') as so,(out/'stderr.log').open('xb') as se:
  try:ec=subprocess.run(cmd,env=env(),stdout=so,stderr=se,timeout=600).returncode
  except subprocess.TimeoutExpired:ec=-1
 tail=(out/'stdout.log').read_bytes();matches=re.findall(rb'(?m)^V41_CGROUP (NA|[0-9]+) (NA|[0-9]+)\r?$',tail);mem,usage=matches[-1] if len(matches)==1 else (b'NA',b'NA');rec={'exit':ec,'wall_seconds':time.perf_counter()-st,'docker_peak_ram_bytes':int(mem) if mem!=b'NA' else None,'docker_cpu_seconds':int(usage)/1e6 if usage!=b'NA' else None,'stdout_sha256':hf(out/'stdout.log'),'stderr_sha256':hf(out/'stderr.log'),'network':'none','image':LANE};put(out/'RUN.json',rec);need(ec==0,'BM25_EXIT_'+str(ec));return rec
def deps(wp):
 k=wp/'kits'/V35;manifest(k,MAN35);sys.path.insert(0,str(k));import run19 as r,run34 as v34,plan18 as p,plan31 as p31,offline20 as o,signals35 as s35,run_v6 as v6
 for m in (r,v34,p,p31,o,s35,v6):need(P(m.__file__).resolve().parent==k.resolve(),'IMPORT_DRIFT')
 return k,r,v34,p,p31,o,s35,v6

def cache_index(wp,r,v34,o,s35):
 # Reuse exactly the prior verified V34 union, not a broad unverified cache scan.
 final=s35.final_report();_,seal,plan=v34.preflight(wp);base=wp/'audit_results'/V34/'sealed_222c18638cc8';need(not (base/'SESSION.lock').exists(),'V34_ACTIVE');idx=dict(plan['cached_unit_sources']);need(len(idx)==18274,'CACHE_BASE_COUNT');need(v34.verify_cache(plan)==18274,'CACHE_VERIFY');specs=seal['requests'];expected=final['accepted_usage_receipts'];need(len(specs)==len(expected)==204 and {x.name for x in (base/'groups').iterdir()}=={x['id'] for x in specs},'CACHE_GROUPS')
 for s,e in zip(specs,expected):
  a=v34.receipt(base,s);need(a is not None and {k:a[k] for k in e}==e,'CACHE_RECEIPT');f=base/'groups'/s['id']/'PRIVATE_UNIT_VECTORS.json';ks,_,_=o.checked_array(read(f));need(ks==s['keys'] and hf(f)==a['vectors_file_sha256'],'CACHE_KEYS')
  if s['kind']=='CODE':
   for j,key in enumerate(ks):need(key not in idx,'CACHE_DUPLICATE');idx[key]={'vector_file':str(f),'vector_sha256':a['vectors_file_sha256'],'row':j}
 need(len(idx)==19982 and set(idx)==set(plan['cached_unit_sources'])|set(plan['missing_unit_utf8_lengths']) and not (base/'SESSION.lock').exists(),'CACHE_UNION');return idx

def make_plan(wp,out,report):
 rows=roster(wp);k,r,v34,p,p31,o,s35,v6=deps(wp);r.sanitize_git();os.environ.update(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_ALLOW_PROTOCOL='')
 _,_,_,old=v34.chain();source=wp/'active'/'d7-r4-integration'/'src';source_pins={n:h for n,h in old['source_pins'].items() if n.startswith('active/d7-r4-integration/src/')};need(len(source_pins)==11,'SELECTOR_PINS')
 for n,h in source_pins.items():pin(wp/n,h)
 pin(k/'deployment_artifact.json','7e9f82bc4d0a4acba114e80000a4246cb05e9f9b01a1ca2ce3c7c0a672dc4171');mods=v6.source_modules(source);v6.load_model(k/'deployment_artifact.json');exfile=source/'benchmark'/'signal'/'code_units.py';spec=importlib.util.spec_from_file_location('frozen_v53_code_units',exfile);ex=importlib.util.module_from_spec(spec);sys.modules[spec.name]=ex;spec.loader.exec_module(ex);tok,tokhash=r.tokenizer(wp);script=wp/'track11_swe_lane'/'swe_lane'/'select_bm25.py';pin(script,BM25);trace=k/'trace_universe.py';pin(trace,'6a2dd73294bfcf50017ce880e2f1e9ef59108524f36f81978a9e255b8ba446d6')
 a31,_=v34.g.receipt(31);anchor=a31['full_k_diagnostics'][0];need(anchor['instance_id']=='anchor' and anchor['universe_count']==801 and set(anchor['accepted_locators'])==LOCATORS and anchor['top5_match'],'ANCHOR_LOCATORS');p.ANCHOR_LOCATORS.clear();p.ANCHOR_LOCATORS.update(LOCATORS)
 src=wp/'audit_results'/'T11_V50_2_PARENT_RECOVERY'/RID
 for x in rows:
  i=x['instance_id'];verify_parent(src/'parents'/i/'repo',x);pin(src/'public'/i/'request.txt',x['issue_sha256'])
 print('PUBLIC_INPUTS_VERIFIED=19/19',flush=True)
 im=subprocess.run(['docker','--context','desktop-linux','image','inspect',LANE],capture_output=True,env=env(),timeout=30);need(im.returncode==0,'LANE_MISSING_NO_PULL');images=json.loads(im.stdout);need(len(images)==1 and images[0]['Id']==LANE and images[0]['Os']=='linux' and images[0]['Architecture']=='amd64','LANE_ID')
 need(shutil.disk_usage(wp).free>=15*1024**3,'DISK_RESERVE');print('VERIFY_PREVIOUS_19982_CODE_VECTOR_CACHE',flush=True);st=time.perf_counter();idx=cache_index(wp,r,v34,o,s35);report['cache_validation_seconds']=time.perf_counter()-st;report['verified_previous_code_units']=len(idx)
 lengths={};missing={};queries={};maps={};sip_specs=[];tot_files=0;tot_bytes=0
 for j,x in enumerate(rows,1):
  st=time.perf_counter();cpu=time.process_time();i=x['instance_id'];repo=src/'parents'/i/'repo';req=src/'public'/i/'request.txt';folder=out/'tasks'/i;folder.mkdir(parents=True);print('OFFLINE_TASK='+str(j)+'/19',flush=True);top_metrics=run_bm25(repo,req,folder/'top5',script,trace);n,top=p.scope_info(folder/'top5'/'scope.txt');need(len(top)==5,'BM25_TOP5');full_metrics=run_bm25(repo,req,folder/'full',script,trace,n);new=p.scope_info(folder/'full'/'scope.txt');paths,locators=p.recover_universe((n,top),new,read(folder/'full'/'trace.json'));need(len(paths)==n,'UNIVERSE_COUNT');files,keys=p31.inventory(repo,paths,ex,lengths,missing,idx);queries[i]=req.read_bytes().decode('utf8');maps[i]={'files':files,'query':{'sha256':x['issue_sha256'],'bytes':req.stat().st_size},'bm25_top5':top,'bm25_evidence_sha256':{str(f.relative_to(folder)).replace(os.sep,'/'):hf(f) for f in (folder/'top5'/'scope.txt',folder/'top5'/'ranking.json',folder/'top5'/'RUN.json',folder/'full'/'scope.txt',folder/'full'/'ranking.json',folder/'full'/'trace.json',folder/'full'/'RUN.json')}}
  uni=[]
  for path,raw in r.blobs(repo,paths):
   f=files[path];need(sha(raw)==f['blob_sha256'],'BLOB_DRIFT');ks=f['units'];uni.append({'path':path,'sha256':f['blob_sha256'],'bytes':str(len(raw)),'n_code_units':str(len(ks)),'n_unique_units':str(len(set(ks)))})
  sip,mapping=o.sip(mods['p1_evaluation'],{'instance_id':i,'base_commit':x['parent']},paths,uni,queries[i]);r.put(folder/'SIP_REQUEST.json',sip);r.put(folder/'CANDIDATE_MAP.json',mapping);r.put(folder/'CANDIDATE_UNIVERSE.json',uni);r.put(folder/'INVENTORY.json',maps[i]);sp=sip['messages'][0]['content'];pt=len(tok.encode(sp,add_special_tokens=False).ids);pb=len(sp.encode());screen=min(pb+1024,2*pt+2048);need(screen+16384<=262144,'SIP_CONTEXT_SCREEN');sip_specs.append({'instance_id':i,'request_sha256':hf(folder/'SIP_REQUEST.json'),'map_sha256':hf(folder/'CANDIDATE_MAP.json'),'universe_sha256':hf(folder/'CANDIDATE_UNIVERSE.json'),'prompt_utf8_bytes':pb,'local_proxy_input_tokens':pt,'context_screen_tokens':screen,'historical_rate_proxy_input_usd':str(Decimal(pt)*Decimal('0.0000003')),'historical_guard_usd':str(Decimal(pb+1024)*Decimal('0.0000003')+Decimal(16384)*Decimal('0.000001'))})
  size=sum(int(f['bytes']) for f in uni);tot_files+=n;tot_bytes+=size;rec={'ordinal':j,'candidate_files':n,'candidate_source_bytes':size,'unique_code_units':len(keys),'cache_hits':len(keys&idx.keys()),'missing_units':len(keys-idx.keys()),'bm25_exported':len(new[1]),'nonexported':n-len(new[1]),'trace_locators':locators,'bm25_top5_timing':top_metrics,'bm25_full_timing':full_metrics,'wall_seconds':time.perf_counter()-st,'client_cpu_seconds':time.process_time()-cpu};report['tasks'].append(rec);put(folder/'SUMMARY.json',rec)
 need(len(maps)==19 and set(lengths)==(set(lengths)&idx.keys())|set(missing),'INVENTORY_COVERAGE');specs,ct,qt=p31.build_requests(missing,queries,tok,out/'embedding_requests');hits={k:idx[k] for k in sorted(set(lengths)&idx.keys())};need([x['keys'][0] for x in specs if x['kind']=='QUERY']==list(queries) and len(specs)>=19,'QUERY_ORDER');plan={'status':'PLANNING_ONLY_NOT_AUTHORIZED','admission_sha256':ADMISSION,'roster_sha256':ROSTER,'protocol_sha256':PROTOCOL,'model':r.MODEL,'provider':r.PROVIDER,'dimension':4096,'allow_fallbacks':False,'cached_unit_sources':hits,'missing_unit_utf8_lengths':{k:lengths[k] for k in missing},'query_requests':{i:maps[i]['query'] for i in maps},'maps':maps,'code_batch_keys':[s['keys'] for s in specs if s['kind']=='CODE'],'sip_specs':sip_specs};put(out/'PRIVATE_PLAN.json',plan);guard=sum((v34.guard(s) for s in specs),Decimal(0));seal={'status':'SEALED_NOT_AUTHORIZED','plan_sha256':hf(out/'PRIVATE_PLAN.json'),'roster_sha256':ROSTER,'protocol_sha256':PROTOCOL,'tokenizer_sha256':tokhash,'source_pins':source_pins,'bm25_source_sha256':BM25,'bm25_trace_sha256':hf(trace),'prior_harness_manifest_sha256':MAN35,'classifier_sha256':hf(k/'deployment_artifact.json'),'model':r.MODEL,'provider':r.PROVIDER,'no_fallback':True,'requests':specs,'sip_requests':sip_specs,'dispatch_authorized':False};put(out/'SELECTION_SEAL.json',seal)
 report.update(status='V53_SELECTION_INPUTS_SEALED_NOT_AUTHORIZED',qualified=19,unique_code_units=len(lengths),unique_cache_hits=len(hits),unique_missing_code_units=len(missing),candidate_file_incidences=tot_files,candidate_source_bytes=tot_bytes,embedding_code_requests=len(specs)-19,embedding_query_requests=19,local_code_tokens=ct,local_query_tokens=qt,historical_embedding_estimate_usd=str(Decimal(ct+qt)*r.RATE),historical_embedding_guard_usd=str(guard),sip_requests=19,sip_local_proxy_input_tokens=sum(x['local_proxy_input_tokens'] for x in sip_specs),historical_sip_input_only_estimate_usd=str(sum((Decimal(x['historical_rate_proxy_input_usd']) for x in sip_specs),Decimal(0))),historical_sip_guard_usd=str(sum((Decimal(x['historical_guard_usd']) for x in sip_specs),Decimal(0))),private_plan_sha256=seal['plan_sha256'],selection_seal_sha256=hf(out/'SELECTION_SEAL.json'),repair_requests_per_model=95,repair_cost_estimate=None,repair_cost_status='PENDING_DENSE_AND_SIP_RESULTS_AND_FINAL_R_S',resource_measurement='Host stage wall/CPU and process memory; Docker wall and cgroup-v2 CPU/RAM where exposed; no provider telemetry before execution.')

def main(a):
 start=time.perf_counter();cpu=time.process_time();rid=uuid.uuid4().hex[:12];out=a.wp2/'audit_results'/'T11_V53_RQ3_OFFLINE_SELECTION_PREFLIGHT'/rid;out.mkdir(parents=True,exist_ok=False);report={'status':'STOP_REVIEW','admission_sha256':ADMISSION,'roster_sha256':ROSTER,'protocol_sha256':PROTOCOL,'confirmatory':False,'dispatch_authorized':False,'new_embedding_posts':0,'new_sip_posts':0,'new_repair_posts':0,'new_model_posts':0,'new_image_pulls':0,'new_behavioral_test_runs':0,'gold_read':False,'private_evaluator_files_read':False,'billing_complete':False,'graph_mode':'OFF','selector_threshold':'0.20','adaptive_threshold':'1/3','local_artifacts':str(out),'tasks':[]}
 try:
  need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT');need(not sys.flags.optimize,'OPTIMIZED_PYTHON');roster(a.wp2);need(input('Type '+AUTH+' or ENTER to stop: ').strip()==AUTH,'OWNER_NOT_APPROVED');put(out/'AUTHORIZATION.json',{'authorization':AUTH,'admission_sha256':ADMISSION,'roster_sha256':ROSTER});
  with patch.object(socket.socket,'connect',no_net),patch.object(socket.socket,'connect_ex',no_net),patch.object(socket,'create_connection',no_net):make_plan(a.wp2,out,report)
 except Exception as e:report['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
 report.update(wall_seconds=time.perf_counter()-start,client_cpu_seconds=time.process_time()-cpu,client_process_resources=tm.process_resources());put(out/'REPORT.json',report);a.download.mkdir(parents=True,exist_ok=True);z=a.download/('T11_V53_RQ3_OFFLINE_SELECTION_PREFLIGHT_SAFE_RESULT_'+rid+'.zip')
 with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',json.dumps(report,sort_keys=True,indent=2))
 for k in ('status','stop','qualified','verified_previous_code_units','unique_code_units','unique_cache_hits','unique_missing_code_units','embedding_code_requests','embedding_query_requests','historical_embedding_estimate_usd','historical_embedding_guard_usd','sip_requests','historical_sip_guard_usd','repair_cost_status'):print(k.upper()+'='+str(report.get(k,'NONE')))
 print('SAFE_RESULT='+str(z)+' SHA256='+hf(z));print('NEW_MODEL_POSTS=0');return 0 if report['status']=='V53_SELECTION_INPUTS_SEALED_NOT_AUTHORIZED' else 53
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);raise SystemExit(main(p.parse_args()))
