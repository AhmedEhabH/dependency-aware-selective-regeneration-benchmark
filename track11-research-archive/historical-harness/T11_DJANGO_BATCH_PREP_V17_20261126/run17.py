"""Batch staging; no model/embedding POST code, no image pulls, no repair."""
import argparse,os,sys,subprocess,pathlib,hashlib,json,uuid,zipfile,re,time,shutil
from frozen_math import load_model
P=pathlib.Path; HERE=P(__file__).resolve().parent; NAME='T11_DJANGO_BATCH_PREP_V17_20261126'; ROSTER='bc00280528b2e54a6e2276058ac83ca32c689ae4d88858cb2eabdb0a5f231a7c'; LANE='sha256:d992cc33ef83cacbc16291c1179a30f78520e437fceea3ae45e393d0d7068d33'
IDS=re.compile(r'(?<![\w-])django__django-\d+(?!\d)'); PUBLIC='https://github.com/django/django.git'
def need(x,msg):
 if not x: raise RuntimeError('STOP_'+msg)
def sha(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
def load(p):return json.loads(P(p).read_bytes())
def put(p,x):
 with P(p).open('x',encoding='utf8') as f:json.dump(x,f,indent=2,sort_keys=True)
def env():
 e={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ('API_KEY','TOKEN','SECRET','PASSWORD','GIT_CONFIG','GIT_ALTERNATE','GIT_OBJECT','GIT_INDEX','GIT_DIR','GIT_WORK_TREE'))};e.update(GIT_TERMINAL_PROMPT='0',GIT_NO_REPLACE_OBJECTS='1',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull);return e
def cmd(args,timeout=3600,check=True):
 p=subprocess.run(list(map(str,args)),env=env(),capture_output=True,timeout=timeout)
 if check:need(p.returncode==0,'COMMAND_'+str(args[0])+'_EXIT_'+str(p.returncode))
 return p
def git(repo,*args,check=True):return cmd(['git','-c','safe.directory=*','-c','core.autocrlf=false','-C',repo,*args],check=check)
def gout(repo,*args):return git(repo,*args).stdout.decode('utf8','strict').strip()
def mount(p,t,ro=True):return ['--mount',f'type=bind,source={P(p).resolve()},target={t}'+(',readonly' if ro else '')]
def docker(net):return ['docker','--context','desktop-linux','run','--rm','--pull','never','--network',net,'--memory','6g','--cpus','4','--pids-limit','1024','--cap-drop','ALL','--security-opt','no-new-privileges']
def verify(wp):
 old=wp/'audit_results'/'T11_DJANGO_REPLICATION_V16_1_20261126';s=load(old/'ROSTER_SEAL.json');need(s['roster_sha256']==ROSTER and s['run_id']=='e547ed3a78f2','V16_SEAL');d=old/s['run_id'];need(sha(d/'ROSTER.json')==sha(HERE/'ROSTER.json')==ROSTER,'ROSTER_DRIFT');r=load(HERE/'ROSTER.json');need(len(r['tasks'])==10 and len({x['instance_id'] for x in r['tasks']})==10,'TASK_COUNT');need(r['tasks']==[dict(position=i+1,**x) for i,x in enumerate(r['eligible'][:10])],'ROSTER_ORDER');
 for x in r['tasks']:need(sha(d/'inputs'/x['instance_id']/'request.txt')==x['issue_sha256'],'ISSUE_DRIFT')
 return r,d
def exposure(wp,ids):
 # Bounded local evidence review. Ignore V16+ artefacts (roster mentions are not exposure).
 roots=['swe_lane_work','swe_lane_work_private','track11_swe_lane','audit_results','runs','active','handoffs'];hits=[];count=0;scanned=0;skipped_large=0;errors=0;clipped=False;missing=[]
 for n in roots:
  root=wp/n
  if not root.is_dir():missing.append(n);continue
  for d,dirs,files in os.walk(root,followlinks=False):
   dirs[:]=sorted(q for q in dirs if q.lower() not in {'.git','.venv','venv','node_modules','__pycache__','site-packages'} and not q.startswith(('T11_DJANGO_REPLICATION_V16','T11_DJANGO_BATCH_PREP_V17')) and not P(d,q).is_symlink() and not getattr(P(d,q),'is_junction',lambda:False)())
   for f in files:
    count+=1
    if count>200000:clipped=True;break
    p=P(d,f);rel=p.relative_to(wp).as_posix();found=set(IDS.findall(rel))&ids
    if found:hits.append({'path':rel,'ids':sorted(found),'kind':'PATH_MATCH'})
    # Only small, named experiment receipts/manifests, not source, raw prompts, dataset rows, or archives.
    if p.suffix.lower() not in ('.json','.jsonl','.csv','.md') or not any(x in f.lower() for x in ('manifest','receipt','attempt','summary','report','result','ledger','roster')) or p.is_symlink():continue
    try:
     if p.stat().st_size>8*1024*1024:skipped_large+=1;continue
     b=p.read_bytes();scanned+=1;found=set(IDS.findall(b.decode('utf8','replace')))&ids
     if found:hits.append({'path':rel,'ids':sorted(found),'kind':'RECORD_MENTION','sha256':hashlib.sha256(b).hexdigest()})
    except OSError:errors+=1
   if clipped:break
  if clipped:break
 return {'roots':roots,'missing_roots':missing,'files_seen':count,'records_scanned':scanned,'large_records_skipped':skipped_large,'read_errors':errors,'clipped':clipped,'hits':hits,'status':'REVIEW_REQUIRED' if hits or clipped or errors or skipped_large or missing else 'NO_MATCH_IN_SCANNED_RECORDS','limitations':'No full archive, raw prompt, or model-training contamination audit; mentions alone are not proof of exposure.'}
def scope(p):return [x.strip() for x in P(p).read_text(encoding='utf-8-sig').splitlines() if x.strip() and not x.startswith('#')]
def verify_parent(repo,base):
 need(gout(repo,'rev-parse','HEAD')==base,'PARENT_HEAD');need(gout(repo,'rev-parse','--is-shallow-repository')=='false','SHALLOW');need(not gout(repo,'status','--porcelain'),'DIRTY_PARENT');need(not (repo/'.git'/'objects'/'info'/'alternates').exists(),'ALTERNATES');need(not gout(repo,'remote'),'REMOTE_PRESENT');return {'tree':gout(repo,'rev-parse','HEAD^{tree}'),'ancestor_count':int(gout(repo,'rev-list','--count','HEAD'))}
def parent(wp,d,base):
 repo=d/'repo';receipt=d/'PARENT.json'
 if receipt.exists():
  r=load(receipt);need(r['parent']==base and verify_parent(repo,base)==r['verified'],'PARENT_RECEIPT_DRIFT');return r
 if not repo.exists():repo.mkdir();git(repo,'init','-q')
 need((repo/'.git').is_dir(),'INCOMPLETE_GIT_INIT');git(repo,'config','core.autocrlf','false');git(repo,'config','core.longpaths','true')
 historical=wp/'audit_results'/'T11_DJ13658_PARENT_HISTORY_V2_20261124'/'parent_history.git'
 # Prefer existing full ancestry. No new ref in the old repo.
 local=historical.is_dir() and git(historical,'cat-file','-e',base+'^{commit}',check=False).returncode==0 and gout(historical,'rev-parse','--is-shallow-repository')=='false'
 origin=str(historical) if local else PUBLIC
 need(shutil.disk_usage(d).free>=2*1024**3,'LOW_FREE_DISK')
 git(repo,'fetch','--no-tags','--no-recurse-submodules',origin,base);git(repo,'checkout','--detach','-q',base)
 v=verify_parent(repo,base);r={'parent':base,'verified':v,'source':'LOCAL_PARENT_ANCESTRY' if local else 'PUBLIC_EXACT_COMMIT_FETCH','history_rule':'HEAD ancestry only; no remote configured'};put(receipt,r);return r
def bm25(script,repo,req,out):
 p=cmd(docker('none')+mount(script,'/h/select_bm25.py')+mount(repo,'/repo')+mount(req,'/request.txt')+mount(out,'/out',False)+[LANE,'python','/h/select_bm25.py','--repo','/repo','--request','/request.txt','--k','5','--out','/out/scope.txt','--ranking-out','/out/ranking.json'],timeout=300)
 s=scope(out/'scope.txt');need(len(s)==len(set(s))==5 and all(x.endswith('.py') and not x.startswith('/') and '..' not in x.split('/') and '\\' not in x for x in s),'BM25_SCOPE');
 for x in s:need(git(repo,'cat-file','-e','HEAD:'+x,check=False).returncode==0,'BM25_PARENT_PATH')
 return s

def main():
 a=argparse.ArgumentParser();a.add_argument('--wp2',type=P,required=True);a.add_argument('--download',type=P,required=True);a=a.parse_args();wp=a.wp2;root=wp/'audit_results'/NAME;root.mkdir(parents=True,exist_ok=True);runid=uuid.uuid4().hex[:12];report={'status':'STOP_REVIEW','new_model_posts':0,'new_embedding_posts':0,'repair_e2e':'NOT_RUN','confirmatory':False,'tasks':[]}
 try:
  r,inputs=verify(wp);report['roster_sha256']=ROSTER;report['free_disk_before_bytes']=shutil.disk_usage(root).free;ids={x['instance_id'] for x in r['tasks']};report['exposure']=exposure(wp,ids);load_model(HERE/'deployment_artifact.json')
  src=wp/'active'/'d7-r4-integration'/'src';pins=load(HERE/'SOURCE_PINS.json');report['selector_source_drift']=[n for n,h in pins.items() if not (src/n).is_file() or sha(src/n)!=h];need(not report['selector_source_drift'],'SELECTOR_SOURCE_DRIFT')
  need(cmd(['docker','--context','desktop-linux','image','inspect',LANE]).returncode==0,'LANE_IMAGE');script=wp/'track11_swe_lane'/'swe_lane'/'select_bm25.py';need(script.is_file(),'BM25_SOURCE_MISSING');report['bm25_source_sha256']=sha(script)
  anchor=root/'anchor'/runid;anchor.mkdir(parents=True);oldrepo=wp/'runs'/'T11_DJ13658_SOURCE_PARENT_V1_20261123';need(gout(oldrepo,'rev-parse','HEAD')=='0773837e15bb632afffb6848a58c59a791008fa1','ANCHOR_HEAD');oldreq=wp/'swe_lane_work'/'tasks'/'django__django-13658'/'request.txt';need(sha(oldreq)=='764f9340434a4ec85588c26979702eceac011b8e753ca0165b78bbdefae98bb5','ANCHOR_ISSUE');need(bm25(script,oldrepo,oldreq,anchor)==scope(HERE/'ANCHOR_BM25.txt'),'BM25_ANCHOR_SCOPE');report['bm25_anchor_reproduced']=True
  for t in r['tasks']:
   i=t['instance_id'];d=root/'parents'/i;d.mkdir(parents=True,exist_ok=True);x={'instance_id':i,'status':'STOP_REVIEW'};report['tasks'].append(x);print('PREPARE='+i,flush=True)
   try:
    x['parent']=parent(wp,d,t['base_commit']);out=d/'bm25'/runid;out.mkdir(parents=True);s=bm25(script,d/'repo',inputs/'inputs'/i/'request.txt',out);x.update(status='PARENT_AND_BM25_READY',bm25_scope_count=len(s),bm25_scope_sha256=sha(out/'scope.txt'),bm25_scope_location=str(out/'scope.txt'))
   except Exception as e:x['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
  priv=wp/'T11_DJANGO_V17_EVALUATOR_PRIVATE'/runid;priv.mkdir(parents=True);q=cmd(docker('bridge')+['-e','HF_HUB_DISABLE_IMPLICIT_TOKEN=1','-e','HF_HUB_DISABLE_TELEMETRY=1']+mount(HERE/'eval_prepare.py','/h/eval_prepare.py')+mount(HERE/'ROSTER.json','/roster.json')+mount(priv,'/output',False)+[LANE,'python','/h/eval_prepare.py'],timeout=1800,check=False);report['evaluator_prepare_exit']=q.returncode
  if q.returncode==0:
   meta=load(priv/'EVAL_MANIFEST.json');need({x['instance_id'] for x in meta}==ids and len(meta)==10,'EVAL_ROSTER');report['evaluator_private_location']=str(priv);report['evaluator_manifest_sha256']=sha(priv/'EVAL_MANIFEST.json');report['evaluators']=[]
   for x in meta:
    i=x['instance_id'];need(all(sha(priv/i/n)==h for n,h in x['hashes'].items()),'EVAL_HASH');p=cmd(['docker','--context','desktop-linux','image','inspect',x['image']],check=False);im=json.loads(p.stdout)[0] if p.returncode==0 else None;report['evaluators'].append({'instance_id':i,'image':x['image'],'image_present':im is not None,'image_id':im['Id'] if im else None,'repo_digests':im.get('RepoDigests',[]) if im else [],'evaluator_files_sealed':True})
  report['status']='BATCH_INPUTS_PREPARED_REVIEW_REQUIRED' if q.returncode==0 and all(x['status']=='PARENT_AND_BM25_READY' for x in report['tasks']) else 'PARTIAL_PREP_REVIEW_REQUIRED'
 except Exception as e:report['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
 dest=a.download/f'{NAME}_SAFE_RESULT_{runid}.zip';b=json.dumps(report,indent=2,sort_keys=True).encode();(root/f'REPORT_{runid}.json').write_bytes(b)
 with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',b)
 print(b.decode());print('SAFE_RESULT='+str(dest)+' SHA256='+sha(dest));return 0 if report['status']=='BATCH_INPUTS_PREPARED_REVIEW_REQUIRED' else 23
if __name__=='__main__':sys.exit(main())
