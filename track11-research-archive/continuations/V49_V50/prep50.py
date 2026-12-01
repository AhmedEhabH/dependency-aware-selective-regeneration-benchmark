"""V50: fixed provisional cohort input preparation. No inference or tests."""
import argparse,collections,hashlib,json,os,re,shutil,sys,time,uuid,zipfile
from pathlib import Path
H=Path(__file__).resolve().parent
NAME='T11_V50_RQ3_INPUT_PREPARATION'
V49='T11_V49_RQ3_EXPOSURE_AUDIT'; RID='261646dad851'
V29='T11_DJANGO_FRESH_INPUT_PREP_V29_20261127'
PIN='be203f3b3360ad08107072bca809dace631ee60a56de414809d82a590fd4b9c5'
Q='1938e36a5eb54574006b02c4aca7e55a7c11c4e5a7ef939ec8a75a218c3b2e2a'
E='347624f9150bdc1475935e236ceabfe4516e3a73764cf40ce5802652ac7812b6'
DEPS={V49:'515353df0377d6a4d001d8c3e688b157716b5b338cbf5c8223ceeda0916583e9',V29:'3ea08ef68d80db63b949481d4e8b1f459561f6751416a27cf4ad32794f43936c'}
AUTH='ACCEPT_BOUNDED_EXPOSURE_UNCERTAINTY_PREPARE_20_NO_REPLACEMENTS'
NET='AUTHORIZE_PUBLIC_DATASET_AND_PARENT_FETCH_ONLY'
GIB=1024**3

def need(c,t):
 if not c:raise RuntimeError('STOP_'+t)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def write(p,x):
 with p.open('x',encoding='utf8',newline='\n') as f:json.dump(x,f,indent=2,sort_keys=True);f.write('\n')
def pin(p,h):need(sha(p)==h,'PIN_'+p.name)
def verify_manifest(k,h):
 f=k/'SHA256SUMS.txt';pin(f,h);seen=set()
 for line in f.read_text(encoding='utf8').splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_.-]+)',line);need(m is not None,'MANIFEST_FORMAT');n=m[2];need(n not in seen and n not in ('.','..'),'MANIFEST_NAME');seen.add(n);pin(k/n,m[1])
 return seen

def source(p):
 pin(p,PIN)
 with zipfile.ZipFile(p) as z:
  need(z.namelist()==['REPORT.json'] and z.testzip() is None,'SOURCE_ZIP');raw=z.read('REPORT.json');s=json.loads(raw)
 need(s['status']=='IDENTITY_SCREEN_COMPLETE_NOT_ADMITTED' and s['admission']=='NOT_ADMITTED' and not s['dispatch_authorized'] and not s['confirmatory'] and s['assigned_new_tasks']==s['new_docker_runs']==s['new_model_posts']==0,'SOURCE_STATE')
 need(s['candidate_pool_count']==197 and s['flagged_count']==30 and s['remaining_unique_count']==167 and s['provisional_queue_count']==20 and s['gap_count']==3301 and s['queue_sha256']==Q and s['private_evidence_sha256']==E,'SOURCE_COUNTS')
 return s,raw

def validate_queue(s,rows,queue_fn):
 q,dup,n=queue_fn(rows,set(s['flagged_ids']))
 need(len(rows)==197 and len(set(s['flagged_ids']))==30 and set(s['flagged_ids'])<={x['instance_id'] for x in rows},'FLAGGED_POOL')
 need(q==s['provisional_queue'] and dup==s['duplicate_candidate_ids'] and n==167 and len(q)==20,'QUEUE_DRIFT')
 for k in ('instance_id','issue_sha256','base_commit'):need(len({x[k] for x in q})==20,'QUEUE_DUPLICATE')
 return q

def validate_local(wp,s,raw,q):
 root=wp/'audit_results'/V49/RID
 need((root/'REPORT.json').read_bytes()==raw,'LOCAL_REPORT_DRIFT');pin(root/'PROVISIONAL_QUEUE.json',Q);pin(root/'PRIVATE_EXPOSURE_EVIDENCE.json',E)
 qo=read(root/'PROVISIONAL_QUEUE.json');ev=read(root/'PRIVATE_EXPOSURE_EVIDENCE.json')
 need(qo['status']=='PROVISIONAL_NOT_ASSIGNED' and qo['candidates']==q,'LOCAL_QUEUE')
 need(set(ev['flagged_ids'])==set(s['flagged_ids'])=={i for m in ev['matches'] for i in m['ids']} and len(ev['gaps'])==3301 and dict(collections.Counter(x['reason'] for x in ev['gaps']))==s['gap_counts'] and ev['partitions']==s['partitions'],'PRIVATE_EVIDENCE_CONTRACT')
 return {'matches':len(ev['matches']),'gaps':len(ev['gaps']),'kind_counts':dict(collections.Counter(x['kind'] for x in ev['matches']))}

def acquire(b,k,script,roster,out):
 out.mkdir(parents=True,exist_ok=False)
 b.cmd(b.docker('bridge')+['-e','HF_HUB_DISABLE_IMPLICIT_TOKEN=1','-e','HF_HUB_DISABLE_TELEMETRY=1']+b.mount(k/script,'/h/'+script)+b.mount(roster,'/roster.json')+b.mount(out,'/output',False)+[b.LANE,'python','-B','-E','/h/'+script],timeout=1800)

def validate_eval(priv,q):
 m=read(priv/'EVAL_MANIFEST.json');need(len(m)==len(q) and {x['instance_id'] for x in m}=={x['instance_id'] for x in q},'EVAL_ROSTER')
 ts={x['instance_id']:x for x in q}
 for x in m:
  i=x['instance_id'];d=priv/i;t=ts[i]
  need(set(x['hashes'])=={'eval.sh','gold.diff','row.json'} and {p.name for p in d.iterdir()}==set(x['hashes']),'EVAL_FILES')
  for n,h in x['hashes'].items():pin(d/n,h)
  row=read(d/'row.json');need(row['instance_id']==i and row['base_commit']==t['base_commit'] and hashlib.sha256(row['problem_statement'].encode()).hexdigest()==t['issue_sha256'] and row['patch'].encode()==(d/'gold.diff').read_bytes(),'EVAL_ROW')
  f,p=(json.loads(row[n]) for n in ('FAIL_TO_PASS','PASS_TO_PASS'));need(isinstance(f,list) and isinstance(p,list) and len(f)>0 and len(f)==len(set(f))==x['f2p_total'] and len(p)==len(set(p))==x['p2p_total'] and not set(f)&set(p) and all(isinstance(n,str) and n for n in f+p),'TEST_PARTITIONS')
 return m

def main(a):
 st=time.perf_counter();cpu=time.process_time();root=a.wp2/'audit_results'/NAME/RID;priv=a.wp2/'T11_V50_EVALUATOR_PRIVATE'/RID
 r={'status':'STOP_REVIEW','source_sha256':PIN,'source_queue_sha256':Q,'source_private_evidence_sha256':E,'admission':'NOT_ADMITTED','confirmatory':False,'dispatch_authorized':False,'assigned_new_tasks':0,'new_model_posts':0,'new_control_runs':0,'new_image_pulls':0,'local_artifacts':str(root),'tasks':[],'replacements':0}
 try:
  need(not os.environ.get('OPENROUTER_API_KEY'),'API_KEY_PRESENT');need(not root.exists() and not priv.exists(),'EXISTING_PREP_REVIEW_NO_AUTOMATIC_RERUN')
  s,raw=source(a.source);k49=a.wp2/'kits'/V49;k29=a.wp2/'kits'/V29
  for k in (k49,k29):verify_manifest(k,DEPS[k.name]);sys.path.insert(0,str(k))
  import audit49 as v49
  import run17 as b
  need(Path(v49.__file__).resolve()==(k49/'audit49.py').resolve() and Path(b.__file__).resolve()==(k29/'run17.py').resolve(),'IMPORT_ORIGIN')
  q=validate_queue(s,v49.pool(),v49.queue);r['identity_review']=validate_local(a.wp2,s,raw,q)
  roster=v49.load('V16','ROSTER.json');need(sha(a.wp2/'audit_results'/'T11_DJANGO_REPLICATION_V16_1_20261126'/'e547ed3a78f2'/'ROSTER.json')==b.ROSTER,'LOCAL_CATALOG')
  print('LOCAL_QUEUE_VERIFIED=20; GAPS=3301; NOT_ADMITTED',flush=True)
  print('Review any known exposure outside scanned locations. Continue only if no known prior exposure among the fixed queue (see private PROVISIONAL_QUEUE.json locally). No claim of contamination clearance.',flush=True)
  need(input('Type '+AUTH+' or ENTER to stop: ').strip()==AUTH,'OWNER_NOT_APPROVED')
  need(input('Public benchmark and exact parent fetch may use network and disk. Type '+NET+' or ENTER to stop: ').strip()==NET,'PUBLIC_FETCH_NOT_APPROVED')
  need(shutil.disk_usage(a.wp2).free>=15*GIB,'LOW_FREE_DISK_15GIB');need(json.loads(b.cmd(['docker','--context','desktop-linux','image','inspect',b.LANE]).stdout)[0]['Id']==b.LANE,'LANE_IMAGE')
  root.mkdir(parents=True,exist_ok=False);r['owner_authorization']=AUTH;r['public_acquisition_authorization']=NET
  rp=root/'PREP_ROSTER.json';write(rp,{'dataset':roster['dataset'],'revision':roster['revision'],'status':'PREPARATION_ONLY_NOT_ASSIGNED','source_queue_sha256':Q,'tasks':q});r['prep_roster_sha256']=sha(rp)
  write(root/'OWNER_DECISION.json',{'authorization':AUTH,'public_acquisition':NET,'queue_sha256':Q,'prep_roster_sha256':sha(rp),'private_evidence_sha256':E,'limitations':s['limitations'],'gap_count':3301,'confirmatory':False});r['decision_sha256']=sha(root/'OWNER_DECISION.json')
  pub=root/'public';acquire(b,k29,'public29.py',rp,pub)
  need({p.name for p in pub.iterdir()}=={x['instance_id'] for x in q},'PUBLIC_ROSTER')
  for t in q:
   d=pub/t['instance_id'];need({p.name for p in d.iterdir()}=={'request.txt'},'PUBLIC_FILES');pin(d/'request.txt',t['issue_sha256'])
  r['public_issues_verified']=20
  for pos,t in enumerate(q,1):
   print('PREPARE_PARENT='+str(pos)+'/20',flush=True);d=root/'parents'/t['instance_id'];d.mkdir(parents=True,exist_ok=False);x={'instance_id':t['instance_id'],'status':'STOP_REVIEW'};r['tasks'].append(x)
   need(shutil.disk_usage(root).free>=15*GIB,'LOW_FREE_DISK_15GIB');x['parent']=b.parent(a.wp2,d,t['base_commit']);x['status']='PARENT_READY';x['parent_receipt_sha256']=sha(d/'PARENT.json')
  acquire(b,k29,'eval_prepare.py',rp,priv);m=validate_eval(priv,q);r['evaluator_private_location']=str(priv);r['evaluator_manifest_sha256']=sha(priv/'EVAL_MANIFEST.json');r['evaluator_inputs_verified']=len(m);r['preservation_applicable_count']=sum(x['p2p_total']>0 for x in m);r['status']='V50_INPUTS_PREPARED_NOT_QUALIFIED'
 except Exception as e:r['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
 r.update(wall_seconds=time.perf_counter()-st,client_cpu_seconds=time.process_time()-cpu,parents_ready=sum(x['status']=='PARENT_READY' for x in r['tasks']))
 a.download.mkdir(parents=True,exist_ok=True);p=a.download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
 with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',json.dumps(r,indent=2,sort_keys=True))
 print('STATUS='+r['status']);print('STOP='+str(r.get('stop','NONE')));print('PARENTS_READY='+str(r['parents_ready']));print('EVALUATOR_INPUTS_VERIFIED='+str(r.get('evaluator_inputs_verified',0)));print('SAFE_RESULT='+str(p)+' SHA256='+sha(p));return 0 if r['status']=='V50_INPUTS_PREPARED_NOT_QUALIFIED' else 50
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=Path,required=True);p.add_argument('--download',type=Path,required=True);p.add_argument('--source',type=Path,required=True);raise SystemExit(main(p.parse_args()))
