"""Bounded owner decision and source/evaluator preparation. No model transport, no new assignment."""
import argparse,collections,hashlib,json,os,pathlib,sys,time,uuid,zipfile,shutil,re
import run17 as b
P=pathlib.Path; H=P(__file__).resolve().parent; NAME='T11_DJANGO_FRESH_INPUT_PREP_V29_20261127'
Q='046fae8abab68a92ccfef9b35f1c2f1a304ae62e929242e7f50fb68b8a1fb0e1'; E='14933768cf508caa8c380550aafa74f18c34cfa5456a7c4806bd6cdaeb4f5af8'; O='76386a46fbacb29f2ca68d68bca40019f0282547220d244efe70e3e43488aabf'; WITHHOLD={'django__django-11490','django__django-16263'}
APPROVE='ACCEPT_BOUNDED_UNCERTAINTY_PREPARE_18_NO_REPLACEMENT'; DOWNLOAD='AUTHORIZE_PUBLIC_DATASET_AND_GIT_FETCH_ONLY'
def need(x,t):b.need(x,t)
def sha(p):return b.sha(p)
def load(p):return b.load(p)
def put(p,x):b.put(p,x)
def archive(n):
 with zipfile.ZipFile(H/n) as z:
  need(z.testzip() is None,'ZIP_CRC');return json.loads(z.read('REPORT.json'))
def pins():
 for n,h in load(H/'PINS.json').items():need(sha(H/n)==h,'KIT_PIN_'+n)
 v28=archive('V28_SAFE.zip');v27=archive('V27_SAFE.zip');v16=archive('V16_SAFE.zip');v17=archive('V17_SAFE.zip')
 with zipfile.ZipFile(H/'V16_SAFE.zip') as z:
  raw=z.read('ROSTER.json');need(hashlib.sha256(raw).hexdigest()==v16['roster_sha256']==b.ROSTER,'ROSTER_PIN');r=json.loads(raw)
 need(v28['status']=='FOCUSED_IDENTITY_REVIEW_COMPLETE_OWNER_DECISION_REQUIRED' and v28['admission']=='NOT_ADMITTED' and v28['queue_unchanged'] and v28['source_queue_sha256']==v27['provisional_queue_sha256']==Q and v28['private_evidence_sha256']==E and v28['owner_review_template_sha256']==O,'V28_STATE')
 need(v28['assigned_new_tasks']==v28['new_model_posts']==v28['new_embedding_posts']==v28['new_sip_posts']==v28['new_behavioral_test_runs']==0 and not v28['confirmatory'] and not v28['dispatch_authorized'],'V28_NO_RUNS')
 q=v27['provisional_queue'];need(len(q)==20 and q==r['eligible'][10:30] and len({x['instance_id'] for x in q})==20,'QUEUE_ORDER')
 need(set(v28['flagged_ids'])==WITHHOLD and v28['flagged_count']==2 and v28['no_detected_match_count']==18,'FLAGS')
 return v28,v27,r,v17

def review(wp,v28,v27):
 path=wp/'audit_results'/'T11_DJANGO_FRESH_COHORT_REVIEW_V28_20261127'/'d9bd81a88ea5'
 for n,h in [('PRIVATE_FOCUSED_EVIDENCE.json',E),('OWNER_REVIEW_TEMPLATE.json',O),('QUEUE_COPY_NOT_ASSIGNED.json',Q)]:need(sha(path/n)==h,'V28_LOCAL_'+n)
 with zipfile.ZipFile(H/'V28_SAFE.zip') as z:need((path/'REPORT.json').read_bytes()==z.read('REPORT.json'),'V28_LOCAL_REPORT')
 e=load(path/'PRIVATE_FOCUSED_EVIDENCE.json');q=load(path/'QUEUE_COPY_NOT_ASSIGNED.json');need(q['candidates']==v27['provisional_queue'] and e['queue_sha256']==Q and len(e['gaps'])==v28['gap_count'] and set(e['flagged_ids'])==WITHHOLD,'PRIVATE_EVIDENCE_CONTRACT')
 need({i for m in e['matches'] for i in m['ids']}==WITHHOLD,'MATCH_IDS')
 # Display paths to the owner locally, never include paths or record content in safe report.
 print('\nLOCAL REVIEW ONLY (do not upload this console if paths are private):')
 for m in e['matches']:print(','.join(m['ids']),m['kind'],json.dumps(m['location'],ensure_ascii=True))
 print('Residual gaps:',len(e['gaps']),'\nReview sources outside WP2 yourself. If any of the 18 were exposed, STOP. The two flagged identities will be withheld, not declared contaminated or replaced.')
 return dict(matches=len(e['matches']),kind_counts=dict(collections.Counter(m['kind'] for m in e['matches'])),gap_count=len(e['gaps']))

def proposed(r,v27):
 q=v27['provisional_queue']; t=[x for x in q if x['instance_id'] not in WITHHOLD];need(len(t)==18,'PREP_COUNT');return {'dataset':r['dataset'],'revision':r['revision'],'status':'PREPARATION_ONLY_NOT_ASSIGNED','source_queue_sha256':Q,'original_queue':q,'withheld_ids':sorted(WITHHOLD),'tasks':t}

def checked_run(s):
 run=s['run'];need(isinstance(run,str) and re.fullmatch(r'[a-f0-9]{12}',run),'RUN_ID');return run

def verify_public(path,tasks):
 need({p.name for p in path.iterdir()}=={x['instance_id'] for x in tasks},'PUBLIC_ROSTER')
 for t in tasks:
  p=path/t['instance_id'];need({x.name for x in p.iterdir()}=={'request.txt'} and sha(p/'request.txt')==t['issue_sha256'],'PUBLIC_ISSUE_PIN')

def prepare_parent(wp,d,base):
 # Reuse any known full historical parent object store; no changes to old repositories.
 if (d/'PARENT.json').exists():return b.parent(wp,d,base)
 choices=[wp/'audit_results'/'T11_DJ13658_PARENT_HISTORY_V2_20261124'/'parent_history.git']
 old=wp/'audit_results'/'T11_DJANGO_BATCH_PREP_V17_20261126'/'parents'
 if old.is_dir():choices.extend(x/'repo' for x in sorted(old.iterdir()) if x.is_dir())
 for src in choices:
  if not src.is_dir() or b.git(src,'cat-file','-e',base+'^{commit}',check=False).returncode!=0:continue
  if b.gout(src,'rev-parse','--is-shallow-repository')!='false':continue
  repo=d/'repo'
  if not repo.exists():repo.mkdir();b.git(repo,'init','-q')
  need((repo/'.git').is_dir(),'INCOMPLETE_GIT_INIT');b.git(repo,'config','core.autocrlf','false');b.git(repo,'config','core.longpaths','true');need(shutil.disk_usage(d).free>=2*1024**3,'LOW_FREE_DISK')
  b.git(repo,'fetch','--no-tags','--no-recurse-submodules',str(src),base);b.git(repo,'checkout','--detach','-q',base);v=b.verify_parent(repo,base)
  r={'parent':base,'verified':v,'source':'LOCAL_PARENT_ANCESTRY','history_rule':'HEAD ancestry only; no remote configured'};put(d/'PARENT.json',r);return r
 return b.parent(wp,d,base)

def pins_on_disk(wp,v17):
 src=wp/'active'/'d7-r4-integration'/'src';need(all((src/n).is_file() and sha(src/n)==h for n,h in load(H/'SOURCE_PINS.json').items()),'SELECTOR_SOURCE_DRIFT');b.load_model(H/'deployment_artifact.json')
 script=wp/'track11_swe_lane'/'swe_lane'/'select_bm25.py';need(sha(script)==v17['bm25_source_sha256'],'BM25_SOURCE_DRIFT');b.cmd(['docker','--context','desktop-linux','image','inspect',b.LANE]);return script

def acquire(root,roster,script,out):
 need(not out.exists(),'ACQUIRE_OUTPUT_EXISTS');out.mkdir(parents=True)
 b.cmd(b.docker('bridge')+['-e','HF_HUB_DISABLE_IMPLICIT_TOKEN=1','-e','HF_HUB_DISABLE_TELEMETRY=1']+b.mount(H/script,'/h/'+script)+b.mount(roster,'/roster.json')+b.mount(out,'/output',False)+[b.LANE,'python','-B','/h/'+script],timeout=1800)

def validate_evals(priv,tasks):
 meta=load(priv/'EVAL_MANIFEST.json');need(len(meta)==len(tasks) and {x['instance_id'] for x in meta}=={t['instance_id'] for t in tasks},'EVALUATOR_ROSTER');out=[]
 for x in meta:
  i=x['instance_id'];need(set(x['hashes'])=={'eval.sh','gold.diff','row.json'} and all(sha(priv/i/n)==h for n,h in x['hashes'].items()),'EVAL_PIN');p=b.cmd(['docker','--context','desktop-linux','image','inspect',x['image']],check=False);im=json.loads(p.stdout)[0] if p.returncode==0 else None;out.append({'instance_id':i,'image':x['image'],'image_present':im is not None,'image_id':im['Id'] if im else None,'repo_digests':im.get('RepoDigests',[]) if im else []})
 return out

def main():
 a=argparse.ArgumentParser();a.add_argument('--wp2',type=P,required=True);a.add_argument('--download',type=P,required=True);x=a.parse_args();wp=x.wp2;root=wp/'audit_results'/NAME/'d9bd81a88ea5';root.mkdir(parents=True,exist_ok=True);run=uuid.uuid4().hex[:12];start=time.perf_counter();r=dict(status='STOP_REVIEW',admission='NOT_ADMITTED',confirmatory=False,dispatch_authorized=False,assigned_new_tasks=0,new_model_posts=0,new_sip_posts=0,new_embedding_posts=0,new_behavioral_test_runs=0,local_artifacts=str(root),tasks=[])
 try:
  need(not os.environ.get('OPENROUTER_API_KEY'),'EXISTING_API_KEY');v28,v27,old,v17=pins();r['identity_review']=review(wp,v28,v27);plan=proposed(old,v27);r.update(original_queue_count=20,preparation_candidates=18,withheld_ids=sorted(WITHHOLD),replacements=0)
  print('\nOwner: accept residual bounded uncertainty, confirm no known exposure among remaining 18, and withhold both flags. This is preparation only, not assignment or confirmatory approval.')
  if input('Type '+APPROVE+' or ENTER to stop: ').strip()!=APPROVE:raise RuntimeError('STOP_OWNER_NOT_APPROVED')
  p=root/'PREP_ROSTER.json'
  if p.exists():need(load(p)==plan,'PREP_ROSTER_DRIFT')
  else:put(p,plan)
  r['prep_roster_sha256']=sha(p);decision=dict(owner_attestation=APPROVE,prep_roster_sha256=sha(p),private_evidence_sha256=E,limits=v28['limits'],gap_count=v28['gap_count'],qualification='PENDING',confirmatory=False)
  dp=root/'OWNER_PREP_DECISION.json'
  if dp.exists():need(load(dp)==decision,'OWNER_DECISION_DRIFT')
  else:put(dp,decision)
  r['decision_sha256']=sha(dp);r['status']='OWNER_PREP_DECISION_RECORDED'
  print('\nPublic dataset download and exact Git commit fetch only; may use substantial disk. No model API or evaluator image pull.')
  if input('Type '+DOWNLOAD+' or ENTER to stop: ').strip()!=DOWNLOAD: return finish(x,root,run,r,start)
  script=pins_on_disk(wp,v17);r['free_disk_before_bytes']=shutil.disk_usage(root).free;need(r['free_disk_before_bytes']>=10*1024**3,'LOW_FREE_DISK')
  # Reuse only verified public inputs; incomplete prior acquisition is not overwritten.
  publicseal=root/'PUBLIC_SEAL.json'
  if publicseal.exists():
   s=load(publicseal);need(s['roster_sha256']==sha(p),'PUBLIC_SEAL_ROSTER');public=root/'public'/checked_run(s)
  else:
   public=root/'public'/run;acquire(root,p,'public29.py',public);verify_public(public,plan['tasks']);put(publicseal,{'roster_sha256':sha(p),'run':run})
  verify_public(public,plan['tasks']);r['public_issues_verified']=18
  for t in plan['tasks']:
   i=t['instance_id'];d=root/'parents'/i;d.mkdir(parents=True,exist_ok=True);row={'instance_id':i,'status':'STOP_REVIEW'};r['tasks'].append(row);print('PREPARE='+i,flush=True)
   try:
    row['parent']=prepare_parent(wp,d,t['base_commit']);seal=d/'BM25_SEAL.json'
    if seal.exists():
     ss=load(seal);out=d/'bm25'/checked_run(ss);need(ss['issue_sha256']==t['issue_sha256'] and ss['script_sha256']==sha(script) and ss['scope_sha256']==sha(out/'scope.txt') and ss['ranking_sha256']==sha(out/'ranking.json'),'BM25_DRIFT');s=b.scope(out/'scope.txt');need(len(s)==len(set(s))==5 and all(x.endswith('.py') and not x.startswith('/') and '..' not in x.split('/') and '\\' not in x and b.git(d/'repo','cat-file','-e','HEAD:'+x,check=False).returncode==0 for x in s),'BM25_COUNT_OR_PATH')
    else:
     out=d/'bm25'/run;out.mkdir(parents=True);s=b.bm25(script,d/'repo',public/i/'request.txt',out);put(seal,{'run':run,'issue_sha256':t['issue_sha256'],'script_sha256':sha(script),'scope_sha256':sha(out/'scope.txt'),'ranking_sha256':sha(out/'ranking.json')})
    row.update(status='PARENT_AND_BM25_READY',scope_sha256=sha(out/'scope.txt'),scope_count=len(s),bm25_location=str(out))
   except Exception as exc:row['stop']=str(exc) if str(exc).startswith('STOP_') else type(exc).__name__
  # Evaluator files are separate; never mount them into a selector or generator.
  es=root/'EVALUATOR_SEAL.json';privbase=wp/'T11_DJANGO_V29_EVALUATOR_PRIVATE'
  if es.exists():
   s=load(es);need(s['roster_sha256']==sha(p),'EVAL_SEAL_ROSTER');priv=privbase/checked_run(s);need(sha(priv/'EVAL_MANIFEST.json')==s['manifest_sha256'],'EVAL_MANIFEST_DRIFT')
  else:
   priv=privbase/run;acquire(root,p,'eval_prepare.py',priv);validate_evals(priv,plan['tasks']);put(es,{'roster_sha256':sha(p),'run':run,'manifest_sha256':sha(priv/'EVAL_MANIFEST.json')})
  r['evaluators']=validate_evals(priv,plan['tasks']);r['evaluator_private_location']=str(priv);r['evaluator_manifest_sha256']=sha(priv/'EVAL_MANIFEST.json');r['qualified_tasks']=0;r['status']='FRESH_INPUTS_PREPARED_QUALIFICATION_REQUIRED' if all(t['status']=='PARENT_AND_BM25_READY' for t in r['tasks']) else 'PARTIAL_INPUT_PREP_REVIEW_REQUIRED'
 except Exception as exc:r['stop']=str(exc) if str(exc).startswith('STOP_') else type(exc).__name__
 return finish(x,root,run,r,start)

def finish(x,root,run,r,start):
 r['wall_seconds']=time.perf_counter()-start;report=root/('REPORT_'+run+'.json');put(report,r);dest=x.download/(NAME+'_SAFE_RESULT_'+run+'.zip');
 with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:z.write(report,'REPORT.json')
 print(json.dumps(r,indent=2));print('SAFE_RESULT='+str(dest)+' SHA256='+sha(dest));return 0 if r['status'] in ('OWNER_PREP_DECISION_RECORDED','FRESH_INPUTS_PREPARED_QUALIFICATION_REQUIRED') and 'stop' not in r else 29
if __name__=='__main__':sys.exit(main())
