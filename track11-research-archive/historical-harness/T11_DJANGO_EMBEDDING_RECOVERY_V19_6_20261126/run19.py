"""Frozen V18.2 plan -> offline token-counted request seal -> explicitly authorized embeddings.
No repair, no SIP, no evaluator or Gold access. No automatic retry, redirect, or fallback.
"""
import argparse, collections, contextlib, hashlib, importlib.util, json, math, os, re, socket, subprocess, sys, time, urllib.request, urllib.error, uuid, zipfile
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
H=Path(__file__).resolve().parent
NAME=H.name
MODEL='qwen/qwen3-embedding-8b'; PROVIDER='DeepInfra'; ALIAS='Qwen/Qwen3-Embedding-8B'; RATE=Decimal('0.00000001'); LIMIT=32760; AUTH='AUTHORIZE_V19_DEVELOPMENT_EMBEDDINGS'
RS='bc00280528b2e54a6e2276058ac83ca32c689ae4d88858cb2eabdb0a5f231a7c'; PLAN_SHA='e8451b6e67ddaa6d56d8cb69b7149b8da25f2547035b89641c8979693b0630f9'; V17='T11_DJANGO_BATCH_PREP_V17_20261126'; V18='T11_DJANGO_REUSE_PLAN_V18_2_20261126'; V4='T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124'; V16='T11_DJANGO_REPLICATION_V16_1_20261126'; REV='9782d53e3666059d2a989a8868adccebf465d5f0'
def need(v,s):
 if not v:raise RuntimeError('STOP_'+s)
def sha(b):return hashlib.sha256(b).hexdigest()
def hf(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def load(p):return json.loads(p.read_bytes())
def canonical(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def write(p,b):
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def put(p,o):write(p,canonical(o))
def report_zip(a,report):
 a.download.mkdir(exist_ok=True,parents=True);p=a.download/f'{NAME}_SAFE_RESULT_{uuid.uuid4().hex[:12]}.zip'
 with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',canonical(report))
 print(json.dumps(report,indent=2),flush=True);print(f'SAFE_RESULT={p} SHA256={hf(p)}',flush=True)
def git(repo,*args):
 p=subprocess.run(['git','-c','safe.directory=*','-c','core.autocrlf=false','-C',str(repo),*args],capture_output=True,timeout=300);need(p.returncode==0,'GIT_'+args[0]);return p.stdout
def sanitize_git():
 for k in list(os.environ):
  if k.upper().startswith(('GIT_CONFIG','GIT_ALTERNATE','GIT_OBJECT','GIT_INDEX','GIT_DIR','GIT_WORK_TREE')):os.environ.pop(k,None)
 os.environ.update(GIT_NO_REPLACE_OBJECTS='1',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0')
def safe_path(p):return isinstance(p,str) and p.endswith('.py') and not p.startswith('/') and '\\' not in p and ':' not in p and not any(x in ('','.','..') for x in p.split('/'))
def blobs(repo,paths):
 valid={}
 for e in git(repo,'ls-tree','-r','-z','HEAD').split(b'\0'):
  if not e:continue
  m,p=e.split(b'\t',1);mode,typ,oid=m.split()
  if typ==b'blob' and mode in (b'100644',b'100755'):valid[p.decode('utf8')]=oid
 need(all(safe_path(p) and p in valid for p in paths),'PARENT_PATH')
 q=subprocess.run(['git','-c','safe.directory=*','-C',str(repo),'cat-file','--batch'],input=b''.join(valid[p]+b'\n' for p in paths),capture_output=True,timeout=300);need(q.returncode==0,'BLOB_BATCH');off=0
 for p in paths:
  end=q.stdout.index(b'\n',off);oid,typ,n=q.stdout[off:end].split();n=int(n);need(oid==valid[p] and typ==b'blob' and n>=0,'BLOB_HEADER');off=end+1;raw=q.stdout[off:off+n];off+=n;need(q.stdout[off:off+1]==b'\n','BLOB_BOUNDARY');off+=1;yield p,raw
 need(off==len(q.stdout),'BLOB_TRAILING')
def receipt(n,d):
 p=H/n;need(hf(p)==d,'RECEIPT_PIN')
 with zipfile.ZipFile(p) as z:return json.loads(z.read('REPORT.json'))
def inputs(wp):
 r=receipt('V18_2_SAFE.zip','ef3876a6bf9383a3653ac53eb5900f04b63eb071707a2bad6bca88c850d4696d');v17=receipt('V17_SAFE.zip','26b344f7418ca39f4cb85a17d228d31f354e927c4221a6fdf7e205c03ab38d4b');need(r['status']=='REUSE_PLAN_READY_ADMISSION_PENDING' and r['plan_sha256']==PLAN_SHA and r['new_model_posts']==r['new_embedding_posts']==0 and not r['confirmatory'],'V18_STATUS');need(hf(H/'ROSTER.json')==RS and r['roster_sha256']==v17['roster_sha256']==RS,'ROSTER_PIN');roster=load(H/'ROSTER.json')['tasks'];prior=wp/'audit_results'/V18/'6524e87aad24';p=prior/'PRIVATE_PLAN.json';need(hf(p)==PLAN_SHA,'PRIVATE_PLAN_DRIFT');plan=load(p)
 need(plan['model']==MODEL and plan['provider']==PROVIDER and plan['dimension']==4096 and plan['encoding_format']=='float' and plan['allow_fallbacks'] is False,'MODEL_CONTRACT')
 ids=[t['instance_id'] for t in roster];missing=plan['missing_unit_utf8_lengths'];cached=plan['cached_unit_sources'];need(len(ids)==len(set(ids))==10 and set(ids)==set(plan['maps'])==set(plan['query_requests']) and len(missing)==10068 and len(cached)==8669 and not set(missing)&set(cached),'PLAN_COVERAGE');flat=[k for g in plan['code_batch_keys'] for k in g];need(len(flat)==len(set(flat))==10068 and set(flat)==set(missing) and len(plan['code_batch_keys'])==256,'BATCH_COVERAGE')
 src=wp/'active'/'d7-r4-integration'/'src';need(all(hf(src/n)==h for n,h in load(H/'SOURCE_PINS.json').items()),'SELECTOR_SOURCE_DRIFT');need(hf(H/'deployment_artifact.json')=='7e9f82bc4d0a4acba114e80000a4246cb05e9f9b01a1ca2ce3c7c0a672dc4171','CLASSIFIER_DRIFT');f=src/'benchmark'/'signal'/'code_units.py';need(hf(f)=='10167e90c5233198a8a123fe7d38cff7bafe0c7221e96e87ac4bf89a5bc84426','EXTRACTOR_DRIFT');spec=importlib.util.spec_from_file_location('frozen_v19_code_units',f);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
 # Verify all reused vector source files, row mappings and key identities, once per file.
 byfile=collections.defaultdict(list);root=(wp/'audit_results').resolve()
 for k,e in cached.items():
  q=Path(e['vector_file']).resolve();need(q.is_relative_to(root) and q.name=='PRIVATE_UNIT_VECTORS.json','CACHE_PATH');byfile[q].append((k,e))
 for q,es in byfile.items():
  need(len({e['vector_sha256'] for k,e in es})==1 and hf(q)==es[0][1]['vector_sha256'],'CACHE_FILE_DRIFT');obj=load(q);ks=obj['unit_hashes'];vs=obj['vectors'];need(len(ks)==len(vs),'CACHE_ROW_COUNT')
  for k,e in es:
   j=e['row'];need(type(j)is int and 0<=j<len(ks) and ks[j]==k and len(vs[j])==4096,'CACHE_ROW_DRIFT')
 print('VERIFIED_REUSED_CODE_UNITS=8669',flush=True)
 texts={};queries={};seen=set();allkeys=set(missing)|set(cached);rr={t['instance_id']:t for t in r['tasks']};vv={t['instance_id']:t for t in v17['tasks']}
 for t in roster:
  i=t['instance_id'];print('RECONSTRUCT='+i,flush=True);mp=plan['maps'][i];inv=prior/'inventories'/(i+'.json');need(hf(inv)==rr[i]['inventory_sha256'] and load(inv)['inventory']==mp,'INVENTORY_DRIFT');repo=wp/'audit_results'/V17/'parents'/i/'repo';need(git(repo,'rev-parse','HEAD').decode().strip()==t['base_commit'] and git(repo,'rev-parse','HEAD^{tree}').decode().strip()==vv[i]['parent']['verified']['tree'],'PARENT_DRIFT');need(not git(repo,'status','--porcelain').strip(),'DIRTY_PARENT')
  files=mp['files'];need(len(files)==rr[i]['files'],'FILE_COUNT');local=set()
  for path,raw in blobs(repo,sorted(files)):
   e=files[path];need(sha(raw)==e['blob_sha256'],'BLOB_DRIFT');ks=[]
   for u in m.extract_code_units(raw.decode('utf8')):
    if not u.strip():continue
    b=u.encode();k=sha(b);need(m.sha256_text(u)==k and k in allkeys,'UNIT_DRIFT');ks.append(k);local.add(k)
    if k in missing:
     need(len(b)==missing[k] and (k not in texts or texts[k]==u),'UNIT_LENGTH_OR_CONTENT');texts[k]=u
   need(ks==e['units'],'UNIT_SEQUENCE_DRIFT')
  need(len(local)==rr[i]['unique_code_units'] and len(local&cached.keys())==rr[i]['cache_hits'],'TASK_COVERAGE');seen.update(local)
  q=(wp/'audit_results'/V16/'e547ed3a78f2'/'inputs'/i/'request.txt').read_bytes();need(sha(q)==t['issue_sha256']==plan['query_requests'][i]['sha256'] and len(q)==plan['query_requests'][i]['bytes'],'QUERY_DRIFT');queries[i]=q.decode('utf8')
 need(set(texts)==set(missing) and seen==set(missing)|set(cached),'GLOBAL_COVERAGE');return plan,texts,queries

def tokenizer(wp):
 from tokenizers import Tokenizer
 base=wp/'audit_results'/V4;p=base/'tokenizer.json';r=base/'TOKENIZER_RECEIPT.json';need(hf(r)=='52b030067c9021021cbcdf8d548a44829afc5431db49697f578e07a76478301a','TOKENIZER_RECEIPT')
 digest=hf(p);need(load(r)=={'revision':REV,'sha256':digest,'url':f'https://huggingface.co/Qwen/Qwen3-Embedding-8B/resolve/{REV}/tokenizer.json'},'TOKENIZER_DRIFT');t=Tokenizer.from_file(str(p));t.no_truncation();t.no_padding();return t,digest

def split_batches(groups,counts,lengths):
 result=[]
 for original in groups:
  cur=[];n=0;nb=0
  for k in original:
   c=counts[k];b=lengths[k];need(0<c<=LIMIT,'UNIT_CONTEXT_LIMIT')
   if cur and (n+c>LIMIT or len(cur)>=64 or nb+b>120000):result.append(cur);cur=[];n=0;nb=0
   cur.append(k);n+=c;nb+=b
  if cur:result.append(cur)
 return result

def body_for(texts):
 return canonical({'model':MODEL,'provider':{'order':[PROVIDER],'allow_fallbacks':False},'encoding_format':'float','input':texts})

def seal_plan(wp,base):
 need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT_IN_PREFLIGHT');sanitize_git()
 def no_net(*a,**kw):raise RuntimeError('STOP_NETWORK_OFFLINE')
 with patch.object(socket.socket,'connect',no_net),patch.object(socket.socket,'connect_ex',no_net),patch.object(socket,'create_connection',no_net):
  plan,texts,queries=inputs(wp);t,digest=tokenizer(wp)
  counts={k:len(t.encode(v,add_special_tokens=True).ids) for k,v in texts.items()};qc={k:len(t.encode(v,add_special_tokens=True).ids) for k,v in queries.items()}
  blocked=[{'unit_sha256':k,'tokens':n} for k,n in counts.items() if not 0<n<=LIMIT];blocked += [{'query_id':k,'tokens':n} for k,n in qc.items() if not 0<n<=LIMIT]
  if blocked:return None,{'status':'STOP_CONTEXT_LIMIT','blocked':blocked,'new_embedding_posts':0}
  groups=split_batches(plan['code_batch_keys'],counts,plan['missing_unit_utf8_lengths']);flat=[k for g in groups for k in g];need(len(flat)==len(set(flat))==10068 and set(flat)==set(texts),'SEALED_CODE_COVERAGE')
  specs=[];bodies={}
  def add(gid,kind,keys,inp,ns):
   b=body_for(inp);specs.append({'id':gid,'kind':kind,'keys':keys,'local_tokens':ns,'request_sha256':sha(b),'bytes':len(b)});bodies[gid]=b
  for j,keys in enumerate(groups,1):add(f'C{j:04d}','CODE',keys,[texts[k] for k in keys],sum(counts[k] for k in keys))
  for j,i in enumerate(queries,1):add(f'Q{j:02d}','QUERY',[i],[queries[i]],qc[i])
  total=sum(s['local_tokens'] for s in specs);est=Decimal(total)*RATE
  seal={'status':'SEALED_DEVELOPMENT_ONLY','roster_sha256':RS,'v18_plan_sha256':PLAN_SHA,'model':MODEL,'provider':PROVIDER,'no_fallback':True,'tokenizer_sha256':digest,'tokenizer_revision':REV,'local_token_limit':LIMIT,'code_units':len(texts),'query_count':len(queries),'code_calls':len(groups),'total_calls':len(specs),'local_code_tokens':sum(counts.values()),'local_query_tokens':sum(qc.values()),'local_tokens_total':total,'estimate_usd_at_0_01_per_million':str(est),'requests':specs,'confirmatory':False}
  raw=canonical(seal);p=base/'SEALED_PLAN.json';req=base/'requests';req.mkdir(exist_ok=True)
  if p.exists():need(p.read_bytes()==raw,'EXISTING_SEAL_DRIFT')
  else:need(not (base/'groups').exists(),'GROUPS_WITHOUT_SEAL')
  for s in specs:
   f=req/(s['id']+'.json');b=bodies[s['id']]
   if f.exists():need(hf(f)==s['request_sha256'],'REQUEST_DRIFT')
   else:need(not p.exists(),'SEALED_REQUEST_MISSING');write(f,b)
  if not p.exists():write(p,raw)
  return seal,{'status':'SEALED_DEVELOPMENT_ONLY','seal_sha256':hf(p),'local_artifacts':str(base),'code_units':len(texts),'code_calls':len(groups),'query_calls':len(qc),'max_total_posts':len(specs),'local_code_tokens':sum(counts.values()),'local_query_tokens':sum(qc.values()),'local_tokens_total':total,'estimated_api_cost_usd':str(est),'max_single_input_tokens':max([*counts.values(),*qc.values()]),'new_embedding_posts':0,'budget_note':'Local tokenizer estimate at published rate, not guaranteed bill cap. No provider-price assertion until billed usage. No repair or SIP.'}

class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kw):return None

def dispatch(b,key):
 need(bool(key) and key.encode() not in b,'SECRET_GUARD');req=urllib.request.Request('https://openrouter.ai/api/v1/embeddings',data=b,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST');opener=urllib.request.build_opener(NoRedirect(),urllib.request.ProxyHandler({}))
 try:
  with opener.open(req,timeout=180) as r:
   raw=r.read(100*1024*1024+1);need(len(raw)<=100*1024*1024,'RESPONSE_SIZE');return int(r.status),raw
 except urllib.error.HTTPError as e:return int(e.code),b''
 except urllib.error.URLError:raise RuntimeError('STOP_NETWORK_AMBIGUOUS_NO_REPLAY') from None

def validate(raw,s):
 o=json.loads(raw);need(o.get('model') in (MODEL,ALIAS),'RESPONSE_MODEL');provider=o.get('provider');need(provider is None or provider==PROVIDER,'RESPONSE_PROVIDER');data=o.get('data');n=len(s['keys']);need(isinstance(data,list) and len(data)==n,'RESPONSE_COUNT');seen={}
 for x in data:
  i=x.get('index');v=x.get('embedding');need(type(i)is int and 0<=i<n and i not in seen and isinstance(v,list) and len(v)==4096 and all(type(y) in (int,float) and math.isfinite(y) for y in v) and any(y!=0 for y in v),'VECTOR_CONTRACT');seen[i]=v
 u=o.get('usage',{});t=u.get('prompt_tokens');tt=u.get('total_tokens');c=u.get('cost');need(type(t)is int and t>0 and type(tt)is int and tt>=t and type(c) in (int,float) and math.isfinite(c) and c>=0,'USAGE_UNKNOWN');cost=Decimal(str(c));need(t>=max(1,s['local_tokens']-16*n),'POSSIBLE_TRUNCATION');need(cost<=Decimal(t)*RATE+Decimal('0.00000001'),'BILLED_RATE_DRIFT')
 return [seen[i] for i in range(n)],{'prompt_tokens':t,'total_tokens':tt,'cost_usd':str(cost),'reported_model':o['model'],'reported_provider':provider,'provider_independently_verified':False,'token_count_check':'heuristic_not_proof_of_no_truncation'}

def retained(base,s):
 d=base/'groups'/s['id'];
 if not d.exists():return None
 need((d/'ATTEMPT_STARTED.json').is_file() and (d/'ACCEPTED.json').is_file() and (d/'PRIVATE_UNIT_VECTORS.json').is_file(),'PRIOR_UNRESOLVED_ATTEMPT_NO_REPLAY');m=load(d/'ATTEMPT_STARTED.json');r=load(d/'ACCEPTED.json');need(m['request_sha256']==r['request_sha256']==s['request_sha256'] and m['id']==r['id']==s['id'] and r['keys']==s['keys'] and hf(d/'PRIVATE_UNIT_VECTORS.json')==r['vectors_file_sha256'],'RETAINED_DRIFT');return r

def paid(base,seal,cap,key,report):
 specs=seal['requests'];done=[];todo=[];cost=Decimal(0);tokens=0;posts=0;groups=base/'groups';groups.mkdir(exist_ok=True)
 for s in specs:
  r=retained(base,s)
  if r is None:todo.append(s)
  else:done.append(r);cost+=Decimal(r['usage']['cost_usd']);tokens+=r['usage']['prompt_tokens']
 def update():
  report.update(accepted_groups=len(done),accepted_new_code_units=sum(len(r['keys']) for r in done if r['kind']=='CODE'),accepted_query_vectors=sum(len(r['keys']) for r in done if r['kind']=='QUERY'),known_total_embedding_cost_usd=str(cost),known_accepted_prompt_tokens=tokens,new_embedding_posts=posts,remaining_groups=len(specs)-len(done),budget_usd=str(cap))
 update();need(cost+sum((Decimal(s['local_tokens']+16*len(s['keys']))*RATE for s in todo),Decimal(0))<=cap,'BUDGET_TOO_LOW_FOR_REMAINING_PLAN_ESTIMATE')
 for s in todo:
  need(cost+Decimal(s['local_tokens']+16*len(s['keys']))*RATE<=cap,'BUDGET_PREPOST_STOP');b=(base/'requests'/(s['id']+'.json')).read_bytes();need(sha(b)==s['request_sha256'],'REQUEST_DRIFT');d=groups/s['id'];d.mkdir(exist_ok=False);put(d/'ATTEMPT_STARTED.json',{'id':s['id'],'request_sha256':s['request_sha256'],'status':'POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY','max_posts':1});posts+=1;update();print(f"POST={s['id']} {posts}/{len(todo)}",flush=True)
  start=time.monotonic();status,raw=dispatch(b,key);put(d/'HTTP_STATUS.json',{'status':status,'latency_sec':time.monotonic()-start});need(status==200,'HTTP_'+str(status)+'_NO_REPLAY');need(key.encode() not in raw,'SECRET_RESPONSE_QUARANTINE');put(d/'RESPONSE_HASH.json',{'sha256':sha(raw)});v,u=validate(raw,s);c=Decimal(u['cost_usd']);cost+=c;tokens+=u['prompt_tokens'];update();p=d/'PRIVATE_UNIT_VECTORS.json';put(p,{'unit_hashes':s['keys'],'vectors':v});r={**s,'usage':u,'vectors_file_sha256':hf(p)};put(d/'ACCEPTED.json',r);done.append(r);update();print('ACCEPTED='+s['id']+' COST_USD='+str(cost),flush=True);need(cost<=cap,'REPORTED_BUDGET_EXCEEDED');time.sleep(2)
 update();need(report['accepted_new_code_units']==10068 and report['accepted_query_vectors']==10,'FINAL_COVERAGE');report['status']='EMBEDDINGS_COMPLETE_DEVELOPMENT_ONLY'

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=Path,required=True);ap.add_argument('--download',type=Path,required=True);ap.add_argument('--execute',action='store_true');ap.add_argument('--authorized',default='');ap.add_argument('--seal-sha',default='');ap.add_argument('--budget',default='0');a=ap.parse_args();base=a.wp2/'audit_results'/NAME/'sealed_6524e87aad24';base.mkdir(parents=True,exist_ok=True);lock=base/'SESSION.lock';report={'status':'STOP_REVIEW','new_embedding_posts':0,'new_model_posts':0,'repair_e2e':'NOT_RUN','confirmatory':False,'admission':'DEVELOPMENT_ONLY','local_artifacts':str(base),'billing_complete':False};acquired=False
 try:
  write(lock,b'V19');acquired=True
  if not a.execute:
   seal,details=seal_plan(a.wp2,base);report.update(details)
  else:
   key=os.environ.get('OPENROUTER_API_KEY','').strip();need(a.authorized==AUTH and key,'AUTH_OR_KEY');p=base/'SEALED_PLAN.json';need(re.fullmatch('[a-f0-9]{64}',a.seal_sha) and hf(p)==a.seal_sha,'SEAL_DRIFT');seal=load(p);need(seal['v18_plan_sha256']==PLAN_SHA and seal['roster_sha256']==RS and seal['status']=='SEALED_DEVELOPMENT_ONLY' and seal['model']==MODEL and seal['provider']==PROVIDER and seal['no_fallback'] is True,'SEAL_CONTRACT');cap=Decimal(a.budget);need(cap.is_finite() and cap>0,'BUDGET');report['seal_sha256']=a.seal_sha;paid(base,seal,cap,key,report);report['accepted_usage_receipts_complete']=True
 except BaseException as e:
  report['status']='STOP_REVIEW';msg=str(e);report['stop']=msg if re.fullmatch(r'STOP_[A-Z0-9_]+',msg) else type(e).__name__;report['unknown_failed_attempt_cost_possible']=a.execute and report.get('new_embedding_posts',0)>0
 finally:
  if acquired:lock.unlink()
  report_zip(a,report)
 return 0 if report['status'] in ('SEALED_DEVELOPMENT_ONLY','EMBEDDINGS_COMPLETE_DEVELOPMENT_ONLY') else 23
if __name__=='__main__':sys.exit(main())
