"""Offline inventory and focused exposure review. No API, evaluator or repair calls."""
import argparse,csv,hashlib,json,os,re,sys,subprocess,zipfile,uuid,importlib.util,collections,socket
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
H=Path(__file__).resolve().parent; NAME='T11_DJANGO_REUSE_PLAN_V18_2_20261126'; V17='T11_DJANGO_BATCH_PREP_V17_20261126'; V5='T11_DJ13658_LAST_VECTOR_MEMORY_RECOVERY_V5_20261124'; OLD='T11_DJ13658_SOURCE_PARENT_V1_20261123'; V16='T11_DJANGO_REPLICATION_V16_1_20261126'; RID='b2e7be9b85d7'; RS='bc00280528b2e54a6e2276058ac83ca32c689ae4d88858cb2eabdb0a5f231a7c'
V5_MANIFEST='f5e3b3ce22945c0302a150d27c5fd8409c443ff244b70ac6187af469e54aff49'
def need(v,s):
 if not v:raise RuntimeError('STOP_'+s)
def sha(b):return hashlib.sha256(b).hexdigest()
def hashfile(p):return sha(p.read_bytes())
def load(p):return json.loads(p.read_bytes())
def save(p,o):
 with p.open('x',encoding='utf8') as f:json.dump(o,f,indent=2,sort_keys=True)
def git(repo,*a):
 q=subprocess.run(['git','-c','safe.directory=*','-c','core.autocrlf=false','-C',str(repo),*a],capture_output=True,timeout=300);need(q.returncode==0,'GIT_'+a[0]);return q.stdout

def blobs(repo,paths):
 # One git process per inventory, not thousands of Windows subprocesses.
 tree=git(repo,'ls-tree','-r','-z','HEAD');valid={}
 for entry in tree.split(b'\x00'):
  if not entry:continue
  meta,path=entry.split(b'\t',1);mode,typ,oid=meta.split();
  if typ==b'blob' and mode in (b'100644',b'100755'):valid[path.decode('utf8')]=oid
 need(all(p in valid and '\n' not in p and '\r' not in p for p in paths),'NONREGULAR_PARENT_PATH')
 q=subprocess.run(['git','-c','safe.directory=*','-C',str(repo),'cat-file','--batch'],input=b''.join(valid[p]+b'\n' for p in paths),capture_output=True,timeout=300);need(q.returncode==0,'GIT_BATCH');data=q.stdout;off=0
 for p in paths:
  end=data.index(b'\n',off);oid,typ,n=data[off:end].split();n=int(n);need(oid==valid[p] and typ==b'blob' and n>=0,'GIT_BATCH_HEADER');off=end+1;raw=data[off:off+n];off+=n;need(data[off:off+1]==b'\n','GIT_BATCH_BOUNDARY');off+=1;yield p,raw
 need(off==len(data),'GIT_BATCH_TRAILING')

def paths_from_ranking(data,n):
 # Accept only unambiguous full ranking evidence; no guessed universe.
 candidates=[]
 def visit(x):
  if isinstance(x,list):
   p=[]
   for v in x:
    if isinstance(v,str):p.append(v)
    elif isinstance(v,dict):p.append(v.get('path',v.get('file_path',v.get('file'))))
    elif isinstance(v,list) and v:p.append(v[0])
    else:p.append(None)
   if len(p)==n and all(isinstance(v,str) and v.endswith('.py') and not v.startswith('/') and '\\' not in v and '..' not in v.split('/') for v in p) and len(set(p))==n:candidates.append(frozenset(p))
   for v in x:
    if isinstance(v,(dict,list)):visit(v)
  elif isinstance(x,dict):
   if len(x)==n and all(v.endswith('.py') and not v.startswith('/') and '\\' not in v and '..' not in v.split('/') for v in x):candidates.append(frozenset(x))
   for v in x.values():
    if isinstance(v,(dict,list)):visit(v)
 visit(data);need(len(set(candidates))==1,'FULL_RANKING_UNIVERSE_UNAVAILABLE_OR_AMBIGUOUS');return sorted(candidates[0])
LANE='sha256:d992cc33ef83cacbc16291c1179a30f78520e437fceea3ae45e393d0d7068d33'
BM25_SHA='575ca7fa7d0550bfc5a93ea6f59fad5f2082c94a6b46f7e7f6dd0f9c7624b656'
def scope_info(p):
 s=p.read_text(encoding='utf-8-sig');m=re.search(r'\bcandidates=(\d+)\b',s);need(m is not None,'BM25_CANDIDATE_COUNT');n=int(m.group(1));paths=[v.strip() for v in s.splitlines() if v.strip() and not v.lstrip().startswith('#')];need(5<=n<=50000 and len(paths)==len(set(paths)) and all(v.endswith('.py') and not v.startswith('/') and '\\' not in v and '..' not in v.split('/') and ':' not in v for v in paths),'BM25_SCOPE_FORMAT');return n,paths

def validate_full(old,new):
 n,top=old;m,full=new;need(len(top)==5 and m==n and len(full)==n and full[:5]==top,'FULL_K_COUNT_OR_TOP5_DRIFT');return sorted(full)

def mount(p,t,ro=True):return ['--mount',f'type=bind,source={p.resolve()},target={t}'+(',readonly' if ro else '')]

ANCHOR_LOCATORS=set()
def recover_universe(old,new,records,anchor_expected=None):
 n,top=old;m,full=new;need(len(top)==5 and m==n and full[:5]==top and 5<=len(full)<=n,'FULL_K_COUNT_OR_TOP5_DRIFT')
 # Evidence comes from collections observed inside the original source, not a guessed path filter.
 good=[]
 for r in records:
  p=r['paths'];need(len(p)==n and len(set(p))==n and p==sorted(p) and all(isinstance(x,str) and x.endswith('.py') and not x.startswith('/') and '\\' not in x and ':' not in x and not any(y in ('','.','..') for y in x.split('/')) for x in p),'TRACE_PATHS');need(r['sha256']==sha(('\n'.join(p)+'\n').encode()),'TRACE_HASH')
  if set(full)<=set(p):good.append(r)
 if anchor_expected is not None:
  matches=[r for r in good if set(r['paths'])==anchor_expected];need(matches,'ANCHOR_TRACE_UNAVAILABLE');ANCHOR_LOCATORS.clear();ANCHOR_LOCATORS.update(r['locator'] for r in matches);return sorted(anchor_expected),sorted(ANCHOR_LOCATORS)
 matches=[r for r in good if r['locator'] in ANCHOR_LOCATORS];need(matches,'ANCHOR_LOCATOR_NOT_FOUND');sets={tuple(r['paths']) for r in matches};need(len(sets)==1,'TRACE_UNIVERSE_AMBIGUOUS');return list(next(iter(sets))),sorted({r['locator'] for r in matches})

def full_scope(wp,repo,req,folder,out,diagnostics):
 script=wp/'track11_swe_lane'/'swe_lane'/'select_bm25.py';need(hashfile(script)==BM25_SHA,'BM25_SOURCE_DRIFT');orig=scope_info(folder/'scope.txt');n,top=orig;out.mkdir(parents=True,exist_ok=False)
 diagnostic={'instance_id':out.name,'original_candidate_count':n,'old_scope_sha256':hashfile(folder/'scope.txt'),'old_ranking_sha256':hashfile(folder/'ranking.json'),'requested_k':n};diagnostics.append(diagnostic)
 e={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('API_KEY','TOKEN','SECRET','PASSWORD'))}
 cmd=['docker','--context','desktop-linux','run','--rm','--pull','never','--network','none','--memory','6g','--cpus','4','--pids-limit','1024','--cap-drop','ALL','--security-opt','no-new-privileges']+mount(script,'/h/select_bm25.py')+mount(H/'trace_universe.py','/h/trace_universe.py')+mount(repo,'/repo')+mount(req,'/request.txt')+mount(out,'/out',False)+[LANE,'python','/h/trace_universe.py','/h/select_bm25.py',str(n),'/out/trace.json','--repo','/repo','--request','/request.txt','--k',str(n),'--out','/out/scope.txt','--ranking-out','/out/ranking.json']
 q=subprocess.run(cmd,env=e,capture_output=True,timeout=600);diagnostic.update(exit=q.returncode,stdout_sha256=sha(q.stdout),stderr_sha256=sha(q.stderr));(out/'stdout.log').write_bytes(q.stdout);(out/'stderr.log').write_bytes(q.stderr);need(q.returncode==0,'TRACE_SELECTOR_EXIT')
 new=scope_info(out/'scope.txt');records=load(out/'trace.json');diagnostic.update(exported_count=len(new[1]),reported_candidate_count=new[0],top5_match=new[1][:5]==top,full_scope_sha256=hashfile(out/'scope.txt'),trace_sha256=hashfile(out/'trace.json'),trace_locators=sorted({r['locator'] for r in records}));expected={x['path'] for x in csv.DictReader((H/'ANCHOR_UNIVERSE.csv').open(encoding='utf8'))} if out.name=='anchor' else None
 paths,locators=recover_universe(orig,new,records,expected);diagnostic.update(full_universe_sha256=sha(('\n'.join(paths)+'\n').encode()),universe_count=len(paths),nonexported_count=len(paths)-len(new[1]),accepted_locators=locators);return paths

def exposure(wp,ids):
 # Read only bounded metadata from the exact prior shortlist family; do not read evaluator artifacts.
 folder=wp/'audit_results'/'T11_N2_BLIND_SHORTLIST_20261122';p=folder/'ROSTER_ID_ONLY.csv';need(hashfile(p)=='ec5e4bd12b41b3d98941c50a230fd7604c3d15cda17f1d0eb3def6b31935ae36','SHORTLIST_DRIFT');
 with p.open(encoding='utf-8-sig',newline='') as f:
  reader=csv.DictReader(f);rows=list(reader);fields=reader.fieldnames or []
 mentions={i:sum(any(i==str(v).strip() for v in row.values()) for row in rows) for i in ids};records=[];n=0;skipped=0;errors=0;clipped=False
 # All shortlist/N2 named directories under these immediate roots. File names and hashes only, never text.
 for base in [wp/'audit_results',wp/'handoffs',wp/'runs',wp/'kits']:
  if not base.is_dir():continue
  for root in sorted(base.iterdir()):
   if not root.is_dir() or not re.search(r'(?i)(?:\bN2\b|_N2_|SHORTLIST|TRACK.?1[._-]?3)',root.name):continue
   for d,ds,fs in os.walk(root,followlinks=False):
    ds[:]=[x for x in ds if x.lower() not in {'.git','.venv','venv','repo','source','src','evalonly','private','gold','hidden','node_modules','__pycache__'} and not Path(d,x).is_symlink() and not getattr(Path(d,x),'is_junction',lambda:False)()]
    for f in fs:
     n+=1
     if n>30000:clipped=True;break
     q=Path(d,f)
     if q==p or q.is_symlink():continue
     # Search manifest/attempt/receipt/roster/status/summary/results metadata only.
     if q.suffix.lower() not in ('.json','.jsonl','.csv','.md','.txt') or not re.search(r'(?i)manifest|receipt|attempt|summary|report|result|ledger|roster|status|plan',f):continue
     try:
      if q.stat().st_size>32*1024*1024:skipped+=1;continue
      b=q.read_bytes();hits=sorted(i for i in ids if i.encode() in b or i in q.as_posix())
      if hits:records.append({'path':q.relative_to(wp).as_posix(),'ids':hits,'sha256':sha(b),'record_type':'MENTION_REVIEW_REQUIRED'})
     except OSError:errors+=1
    if clipped:break
   if clipped:break
  if clipped:break
 return {'shortlist_sha256':hashfile(p),'shortlist_columns':fields,'shortlist_row_count':len(rows),'exact_cell_id_mentions':mentions,'related_metadata_matches':records,'files_seen':n,'large_skipped':skipped,'read_errors':errors,'clipped':clipped,'admission':'OWNER_REVIEW_REQUIRED','limitations':'Focused N2/shortlist metadata only; V17 global scan clipped; archives, raw prompts, model-training and prior unseen records not cleared. Mention is not execution evidence.'}

def cache(wp,src):
 # Verify prior accepted groups using the original V5 logic, rather than trust matching filenames.
 kit=wp/'kits'/V5; manifest=kit/'SHA256SUMS.txt';need(hashfile(manifest)==V5_MANIFEST,'V5_MANIFEST');
 for line in manifest.read_text(encoding='utf-8-sig').splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_.-]+)',line);need(m is not None,'V5_MANIFEST_FORMAT');need(hashfile(kit/m[2])==m[1],'V5_FILE_DRIFT')
 sys.path.insert(0,str(kit));import recover_v5 as v;import batch02 as b;import consolidated as c
 a=SimpleNamespace(repo=wp/'runs'/OLD,original_src=src,root=wp/'audit_results')
 texts,query,done,oldbase,v4,base,accepted,target,count,recovered,blocked=v.classify(a);need(recovered and not blocked,'V5_LAST_VECTOR')
 entries={}
 def add(folder,keys):
  p=folder/'PRIVATE_UNIT_VECTORS.json';r=load(folder/'SAFE_RECEIPT.json');need(hashfile(p)==r['vectors_file_sha256'],'CACHE_VECTOR_DRIFT');o=load(p);need(o['unit_hashes']==list(keys),'CACHE_KEY_ORDER');
  for idx,k in enumerate(keys):
   need(k not in entries,'CACHE_DUPLICATE');entries[k]={'vector_file':str(p),'vector_sha256':r['vectors_file_sha256'],'row':idx}
 for n in range(2,17):
  folder=c.old_series.batch_dir(a.root,n) if n!=2 else a.root/'T11_DJ13658_QWEN_EMBED_BATCH002_ALIAS_LOCK_V1_20261123';add(folder,sorted(texts)[(n-1)*64:n*64])
 for g in done:
  if g.kind!='ISSUE_QUERY':add(oldbase/'groups'/g.id,g.keys)
 for g in accepted+[target]:add((base if g.id==v.NEW else v4)/'groups'/g.id,g.keys)
 need(set(entries)==set(texts) and len(entries)==8694,'CACHE_COVERAGE');return entries,b.load_extractor(src)
def groups(lengths):
 out=[];cur=[];total=0
 for k,n in sorted(lengths.items()):
  if n>32768:
   if cur:out.append(cur);cur=[];total=0
   out.append([k]);continue
  if len(cur)==64 or total+n>120000:out.append(cur);cur=[];total=0
  cur.append(k);total+=n
 if cur:out.append(cur)
 return out

def main():
 a=argparse.ArgumentParser();a.add_argument('--wp2',type=Path,required=True);a.add_argument('--download',type=Path,required=True);a=a.parse_args();wp=a.wp2;rid=uuid.uuid4().hex[:12];out=wp/'audit_results'/NAME/rid;out.mkdir(parents=True);report={'status':'STOP_REVIEW','new_model_posts':0,'new_embedding_posts':0,'repair_e2e':'NOT_RUN','confirmatory':False,'tasks':[],'roster_sha256':RS}
 try:
  need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT');
  for k in list(os.environ):
   if k.upper().startswith(('GIT_CONFIG','GIT_ALTERNATE','GIT_OBJECT','GIT_INDEX','GIT_DIR','GIT_WORK_TREE')):os.environ.pop(k,None)
  os.environ.update(GIT_NO_REPLACE_OBJECTS='1',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0');need(hashfile(H/'V17_SAFE.zip')=='26b344f7418ca39f4cb85a17d228d31f354e927c4221a6fdf7e205c03ab38d4b','V17_PIN');need(hashfile(H/'ROSTER.json')==RS,'ROSTER_PIN')
  with zipfile.ZipFile(H/'V17_SAFE.zip') as z:r=json.loads(z.read('REPORT.json'))
  roster=load(H/'ROSTER.json');ts=roster['tasks'];ids=[t['instance_id'] for t in ts];need(len(ids)==10 and len(set(ids))==10 and r['roster_sha256']==RS,'ROSTER');need(r['status']=='BATCH_INPUTS_PREPARED_REVIEW_REQUIRED','V17_STATUS')
  need(hashfile(H/'V18_SAFE.zip')=='8646f56ebcd5a0f32ece00369735f2712d6059c8da2e6dca5becf73f887ab75d','V18_PIN')
  with zipfile.ZipFile(H/'V18_SAFE.zip') as z: prior=json.loads(z.read('REPORT.json'))
  need(prior['roster_sha256']==RS and prior['new_model_posts']==prior['new_embedding_posts']==0,'V18_CONTRACT');need(hashfile(wp/'audit_results'/'T11_N2_BLIND_SHORTLIST_20261122'/'ROSTER_ID_ONLY.csv')==prior['exposure']['shortlist_sha256'],'SHORTLIST_DRIFT');report['exposure']=prior['exposure'];report['exposure_review_reused']=True;report['admission']='DEVELOPMENT_PLANNING_ONLY_NOT_AUTHORIZED';print('EXPOSURE_RECEIPT_VERIFIED',flush=True)
  need(hashfile(H/'V18_1_SAFE.zip')=='15f9cb746e604b48e78363d3f58d0cafc5228e38133f5a739e35de005e4ccfad','V18_1_PIN')
  with zipfile.ZipFile(H/'V18_1_SAFE.zip') as z: p18=json.loads(z.read('REPORT.json'))
  need(p18['roster_sha256']==RS and p18['verified_cached_units']==8694 and p18['anchor_full_universe_match'] and p18['new_model_posts']==p18['new_embedding_posts']==0 and p18['stop']=='STOP_FULL_K_COUNT_OR_TOP5_DRIFT','V18_1_CONTRACT');report['prior_cache_verified']=8694
  src=wp/'active'/'d7-r4-integration'/'src';need(all(hashfile(src/n)==h for n,h in load(H/'SOURCE_PINS.json').items()),'SOURCE_DRIFT');need(hashfile(H/'deployment_artifact.json')=='7e9f82bc4d0a4acba114e80000a4246cb05e9f9b01a1ca2ce3c7c0a672dc4171','MODEL_DRIFT')
  anchor=wp/'audit_results'/V17/'anchor'/RID;anchor_repo=wp/'runs'/OLD;anchor_req=wp/'swe_lane_work'/'tasks'/'django__django-13658'/'request.txt';need(git(anchor_repo,'rev-parse','HEAD').decode().strip()=='0773837e15bb632afffb6848a58c59a791008fa1' and git(anchor_repo,'rev-parse','HEAD^{tree}').decode().strip()=='b2891298b75e864c23de86c20b74ea440f690744','ANCHOR_PARENT');need(hashfile(anchor_req)=='764f9340434a4ec85588c26979702eceac011b8e753ca0165b78bbdefae98bb5','ANCHOR_ISSUE');need(hashfile(H/'ANCHOR_UNIVERSE.csv')=='c8747ea0f909db5eed73bfc349f430aadf62386c1e6b044d23ca5bfc85ece653','ANCHOR_UNIVERSE_PIN');expected={x['path'] for x in csv.DictReader((H/'ANCHOR_UNIVERSE.csv').open(encoding='utf8'))};report['full_k_diagnostics']=[];print('FULL_K=ANCHOR',flush=True);need(set(full_scope(wp,anchor_repo,anchor_req,anchor,out/'full'/'anchor',report['full_k_diagnostics']))==expected and len(expected)==801,'ANCHOR_UNIVERSE');report['anchor_full_universe_match']=True
  print('VERIFY_EXISTING_8694_VECTOR_CACHE',flush=True)
  with patch.object(socket.socket,'connect',side_effect=RuntimeError('STOP_NETWORK')),patch.object(socket.socket,'connect_ex',side_effect=RuntimeError('STOP_NETWORK')),patch.object(socket,'create_connection',side_effect=RuntimeError('STOP_NETWORK')):entries,extractor=cache(wp,src)
  report['verified_cached_units']=len(entries);print('CACHE_VERIFIED='+str(len(entries)),flush=True);all_units={};missing={};queries={};maps={};v17={t['instance_id']:t for t in r['tasks']};inp=wp/'audit_results'/V16/'e547ed3a78f2'/'inputs'
  for t in ts:
   i=t['instance_id'];print('PLAN='+i,flush=True);d=wp/'audit_results'/V17/'parents'/i;repo=d/'repo';v=v17[i];need(v['status']=='PARENT_AND_BM25_READY','PARENT_NOT_READY');need(git(repo,'rev-parse','HEAD').decode().strip()==t['base_commit'] and git(repo,'rev-parse','HEAD^{tree}').decode().strip()==v['parent']['verified']['tree'],'PARENT_DRIFT');need(not git(repo,'status','--porcelain').strip(),'DIRTY_PARENT');folder=d/'bm25'/RID;need(hashfile(folder/'scope.txt')==v['bm25_scope_sha256'],'SCOPE_DRIFT');req=inp/i/'request.txt';need(hashfile(req)==t['issue_sha256'],'ISSUE_DRIFT');paths=full_scope(wp,repo,req,folder,out/'full'/i,report['full_k_diagnostics']);report['full_k_diagnostics'][-1]['instance_id']=i;files={};unitset=set()
   for p,raw in blobs(repo,paths):
    text=raw.decode('utf8');ks=[]
    for u in extractor.extract_code_units(text):
     if not u.strip():continue
     b=u.encode('utf8');k=extractor.sha256_text(u);need(k==sha(b),'UNIT_HASH');n=len(b);need(k not in all_units or all_units[k]==n,'HASH_LENGTH_CONFLICT');all_units[k]=n;ks.append(k);unitset.add(k)
    files[p]={'blob_sha256':sha(raw),'units':ks}
   query=(inp/i/'request.txt').read_bytes();need(sha(query)==t['issue_sha256'],'ISSUE_DRIFT');queries[i]={'sha256':sha(query),'bytes':len(query)};maps[i]={'files':files,'query':queries[i]};new=unitset-set(entries);missing.update({k:all_units[k] for k in new});record={'instance_id':i,'files':len(paths),'unique_code_units':len(unitset),'cache_hits':len(unitset&set(entries)),'missing_vs_anchor_cache':len(new),'status':'INVENTORY_READY'};need(i!='django__django-11740' or all(record[k]==p18['tasks'][0][k] for k in ('files','unique_code_units','cache_hits','missing_vs_anchor_cache')),'V18_1_INVENTORY_DRIFT');checkpoint=out/'inventories';checkpoint.mkdir(exist_ok=True);save(checkpoint/(i+'.json'),{'inventory':maps[i],'unit_utf8_lengths':{k:all_units[k] for k in sorted(unitset)},'summary':record});record['inventory_sha256']=hashfile(checkpoint/(i+'.json'));report['tasks'].append(record);print('INVENTORY_READY='+i+'; CACHE_HITS='+str(record['cache_hits'])+'; MISSING='+str(len(new)),flush=True)
  batch=groups(missing);plan={'model':'qwen/qwen3-embedding-8b','provider':'DeepInfra','dimension':4096,'encoding_format':'float','allow_fallbacks':False,'cached_unit_sources':{k:entries[k] for k in sorted(set(all_units)&set(entries))},'missing_unit_utf8_lengths':missing,'code_batch_keys':batch,'query_requests':queries,'maps':maps,'status':'PLANNING_ONLY_NOT_AUTHORIZED'};save(out/'PRIVATE_PLAN.json',plan);report.update(status='REUSE_PLAN_READY_ADMISSION_PENDING',unique_code_units_across_tasks=len(all_units),unique_cache_hits=len(set(all_units)&set(entries)),unique_missing_code_units=len(missing),missing_utf8_bytes=sum(missing.values()),sum_per_task_missing=sum(x['missing_vs_anchor_cache'] for x in report['tasks']),planned_code_batches=len(batch),long_singletons=sum(n>32768 for n in missing.values()),planned_query_calls=len(queries),plan_sha256=hashfile(out/'PRIVATE_PLAN.json'),local_private_plan=str(out/'PRIVATE_PLAN.json'),limits='Batch plan is provisional until tokenizer/context limit and provider routing checks; not a bill cap. No paid dispatch or evaluator access.');
 except Exception as e:
  report['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__;report['error_type']=type(e).__name__
 report['local_private_artifacts']=str(out)
 # Source-only diagnostic, never task contents or evaluator data.
 source=wp/'track11_swe_lane'/'swe_lane'/'select_bm25.py';source_ok=False
 if report['status']=='STOP_REVIEW' and source.is_file() and hashfile(source)==BM25_SHA:
  source_ok=not re.search(rb'sk-or-v1-[A-Za-z0-9_-]{18,}|sk-ant-[A-Za-z0-9_-]{18,}|ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{30,}|AKIA[A-Z0-9]{16}|-----BEGIN .*PRIVATE KEY-----',source.read_bytes())
 report['diagnostic_selector_source_exported']=source_ok
 save(out/'REPORT.json',report);dest=a.download/f'{NAME}_SAFE_RESULT_{rid}.zip'
 with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
  z.write(out/'REPORT.json','REPORT.json')
  if source_ok:z.write(source,'diagnostics/select_bm25.py')
 print(json.dumps(report,indent=2));print('SAFE_RESULT='+str(dest)+' SHA256='+hashfile(dest));return 0 if report['status']=='REUSE_PLAN_READY_ADMISSION_PENDING' else 23
if __name__=='__main__':sys.exit(main())
