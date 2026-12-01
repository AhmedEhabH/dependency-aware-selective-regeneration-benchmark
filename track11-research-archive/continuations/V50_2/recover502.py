"""V50.2 acquisition transport amendment. No inference, no behavioral tests."""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time, uuid, zipfile
from pathlib import Path as P
H=P(__file__).resolve().parent
NAME='T11_V50_2_PARENT_RECOVERY'; RID='261646dad851'
V50='T11_V50_RQ3_INPUT_PREPARATION'; V50M='87ac1ca4b95cb31ab49183ea387e8d2c933439e7ce9b988ec8739d9e806821b0'
STOP='f02130a6abeb53032d0c89b1093c7646da08952920533bbe6d4f37f12fef29df'
AUTH='AUTHORIZE_V50_2_EXACT_PARENT_FETCH_AND_PRIVATE_EVALUATOR_PREP_NO_PAID_CALLS'
PUBLIC='https://github.com/django/django.git'; GIB=1024**3

def need(x,m):
 if not x: raise RuntimeError('STOP_'+m)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def pin(p,h):need(sha(p)==h,'PIN_'+p.name)
def write(p,x):
 with p.open('x',encoding='utf8',newline='\n') as f:json.dump(x,f,indent=2,sort_keys=True);f.write('\n')
def report(p):
 pin(p,STOP)
 with zipfile.ZipFile(p) as z:
  need(z.namelist()==['REPORT.json'] and z.testzip() is None,'STOP_ZIP');r=json.loads(z.read('REPORT.json'))
 need(r['status']=='STOP_REVIEW' and r['stop']=='STOP_COMMAND_git_EXIT_128' and r['parents_ready']==0 and r['public_issues_verified']==20 and r['new_model_posts']==r['new_control_runs']==r['new_image_pulls']==0,'SOURCE_STATE');return r

def manifest(k,pin_hash):
 f=k/'SHA256SUMS.txt';pin(f,pin_hash);seen=set()
 for line in f.read_text(encoding='utf8').splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_./-]+)',line);need(m is not None,'MANIFEST_FORMAT');p=m[2];need(p not in seen and not p.startswith('/') and all(x not in ('','.','..') for x in p.split('/')),'MANIFEST_PATH');seen.add(p);pin(k/p,m[1])

def git_env(network=False):
 e={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('API_KEY','TOKEN','SECRET','PASSWORD','GIT_'))};e.update(GIT_TERMINAL_PROMPT='0',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_NO_REPLACE_OBJECTS='1',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file:https' if network else 'file',GIT_OPTIONAL_LOCKS='0');return e

class Transport:
 def __init__(self,logs,hooks):self.logs=logs;self.hooks=hooks;self.count=0;self.public_fetches=0;self.local_fetches=0
 def git(self,repo,label,*args,network=False,check=True,timeout=1800):
  self.count+=1;f=self.logs/f'{self.count:04d}_{label}';start=time.perf_counter();cmd=['git','--no-optional-locks','-c','safe.directory=*','-c','core.autocrlf=false','-c','core.longpaths=true','-c',f'core.hooksPath={self.hooks}','-c','credential.helper=','-c','http.lowSpeedLimit=1024','-c','http.lowSpeedTime=90','-C',str(repo),*map(str,args)]
  try:
   with f.with_suffix('.stdout').open('xb') as o,f.with_suffix('.stderr').open('xb') as e:p=subprocess.run(cmd,env=git_env(network),stdout=o,stderr=e,timeout=timeout)
   code=p.returncode
  except subprocess.TimeoutExpired:code=-1
  write(f.with_suffix('.json'),{'command':cmd,'exit':code,'wall_seconds':time.perf_counter()-start,'stdout_sha256':sha(f.with_suffix('.stdout')),'stderr_sha256':sha(f.with_suffix('.stderr')),'public_network_allowed':network})
  if check and code!=0:raise RuntimeError('STOP_GIT_'+label+'_EXIT_'+str(code)+'_LOG_'+f.name)
  return code,f.with_suffix('.stdout')
 def out(self,repo,label,*args):return self.git(repo,label,*args)[1].read_text(encoding='utf8').strip()
 def has(self,repo,base):return self.git(repo,'HAS_COMMIT','cat-file','-e',base+'^{commit}',check=False,timeout=30)[0]==0
 def init(self,repo,bare=False):
  repo.mkdir(parents=True,exist_ok=False);self.git(repo,'INIT','init','--quiet','--template='+str(self.hooks),*(['--bare'] if bare else []))
  if not bare:
   self.git(repo,'CONFIG','config','core.longpaths','true');self.git(repo,'CONFIG','config','core.autocrlf','false')
 def fetch(self,repo,source,base,network=False,cache=False):
  need(re.fullmatch('[0-9a-f]{40}',base) is not None,'BASE_FORMAT');need(not network or source==PUBLIC,'PUBLIC_ORIGIN')
  if network:self.public_fetches+=1
  else:self.local_fetches+=1
  spec=base+':refs/parents/'+base if cache else base
  self.git(repo,'PUBLIC_FETCH' if network else 'LOCAL_FETCH','fetch','--no-tags','--no-recurse-submodules','--no-auto-gc','--',source,spec,network=network,timeout=1800)
  need(self.has(repo,base),'FETCH_MISSING_COMMIT')
 def verify(self,repo,base):
  need(self.out(repo,'HEAD','rev-parse','--verify','HEAD')==base,'HEAD');need(self.out(repo,'SHALLOW','rev-parse','--is-shallow-repository')=='false','SHALLOW');need(self.out(repo,'STATUS','status','--porcelain','--untracked-files=all')=='','DIRTY');need(self.out(repo,'REMOTES','remote')=='','REMOTE');need(not (repo/'.git'/'objects'/'info'/'alternates').exists(),'ALTERNATES');need(not list((repo/'.git'/'objects'/'pack').glob('*.promisor')),'PROMISOR');need(self.out(repo,'REFS','for-each-ref','--format=%(refname)')=='','UNEXPECTED_REFS')
  self.git(repo,'CONNECTIVITY','rev-list','--objects','--missing=error','HEAD');return {'tree':self.out(repo,'TREE','rev-parse','HEAD^{tree}'),'ancestor_count':int(self.out(repo,'ANCESTRY','rev-list','--count','HEAD'))}
 def parent(self,d,base,source,kind):
  d.mkdir(parents=True,exist_ok=False);repo=d/'repo';self.init(repo);self.fetch(repo,str(source),base);self.git(repo,'CHECKOUT','checkout','--detach','-q',base);v=self.verify(repo,base);r={'parent':base,'verified':v,'source':kind,'history_rule':'HEAD ancestry only; no remote configured'};write(d/'PARENT.json',r);return r

def main(a):
 start=time.perf_counter();cpu=time.process_time();wp=a.wp2;old=wp/'audit_results'/V50/RID;root=wp/'audit_results'/NAME/RID;priv=wp/'T11_V50_2_EVALUATOR_PRIVATE'/RID
 r={'status':'STOP_REVIEW','source_stop_sha256':STOP,'admission':'NOT_ADMITTED','confirmatory':False,'dispatch_authorized':False,'assigned_new_tasks':0,'replacements':0,'new_model_posts':0,'new_control_runs':0,'new_image_pulls':0,'new_public_issue_downloads':0,'tasks':[],'local_artifacts':str(root)};tr=None
 try:
  need(not os.environ.get('OPENROUTER_API_KEY'),'API_KEY_PRESENT');need(not root.exists() and not priv.exists(),'EXISTING_RECOVERY_REVIEW');s=report(a.stop_zip);k50=wp/'kits'/V50;manifest(k50,V50M);sys.path.insert(0,str(k50/'public'));import prep50 as p
  need(P(p.__file__).resolve()==(k50/'public'/'prep50.py').resolve(),'IMPORT_PREP50');k49=wp/'kits'/p.V49;k29=wp/'kits'/p.V29
  for k in (k49,k29):p.verify_manifest(k,p.DEPS[k.name]);sys.path.insert(0,str(k))
  import audit49 as v49,run17 as b
  need(P(v49.__file__).resolve()==(k49/'audit49.py').resolve() and P(b.__file__).resolve()==(k29/'run17.py').resolve(),'IMPORT_DEPENDENCY')
  vs,raw=p.source(k50/'V49_SAFE.zip');q=p.validate_queue(vs,v49.pool(),v49.queue);r['identity_review']=p.validate_local(wp,vs,raw,q)
  catalog=v49.load('V16','ROSTER.json');need(sha(wp/'audit_results'/'T11_DJANGO_REPLICATION_V16_1_20261126'/'e547ed3a78f2'/'ROSTER.json')==b.ROSTER,'LOCAL_CATALOG');rp=old/'PREP_ROSTER.json';decision=old/'OWNER_DECISION.json';pin(rp,s['prep_roster_sha256']);pin(decision,s['decision_sha256']);ro=read(rp);de=read(decision);need(ro['tasks']==q and ro['dataset']==catalog['dataset'] and ro['revision']==catalog['revision'] and ro['status']=='PREPARATION_ONLY_NOT_ASSIGNED' and ro['source_queue_sha256']==p.Q and de['authorization']==p.AUTH and de['public_acquisition']==p.NET and de['prep_roster_sha256']==sha(rp),'ROSTER_DECISION');need(re.fullmatch('[0-9a-f]{40}',q[0]['base_commit']) is not None and q[0]['instance_id']==s['tasks'][0]['instance_id'],'FIRST_TASK')
  for t in q:need(re.fullmatch('django__django-[0-9]+',t['instance_id']) is not None and re.fullmatch('[0-9a-f]{40}',t['base_commit']) is not None,'TASK_FORMAT');pin(old/'public'/t['instance_id']/'request.txt',t['issue_sha256'])
  need(shutil.disk_usage(wp).free>=15*GIB,'LOW_FREE_DISK');need(json.loads(b.cmd(['docker','--context','desktop-linux','image','inspect',b.LANE]).stdout)[0]['Id']==b.LANE,'LANE_IMAGE')
  print('PUBLIC_ISSUES_REVERIFIED=20/20; OLD_RUN_PRESERVED=YES',flush=True);need(input('Type '+AUTH+' or ENTER to stop: ').strip()==AUTH,'OWNER_NOT_APPROVED')
  root.mkdir(parents=True,exist_ok=False);logs=root/'transport_logs';logs.mkdir();hooks=root/'empty_hooks';hooks.mkdir();tr=Transport(logs,hooks);r['authorization']=AUTH;write(root/'RECOVERY_AUTHORIZATION.json',{'authorization':AUTH,'source_stop_sha256':STOP,'roster_sha256':sha(rp),'source_decision_sha256':sha(decision)})
  for f in (rp,decision):shutil.copyfile(f,root/f.name);pin(root/f.name,sha(f))
  r['prep_roster_sha256']=sha(root/rp.name);r['decision_sha256']=sha(root/decision.name)
  for t in q:
   dest=root/'public'/t['instance_id'];dest.mkdir(parents=True);shutil.copyfile(old/'public'/t['instance_id']/'request.txt',dest/'request.txt');pin(dest/'request.txt',t['issue_sha256'])
  r['public_issues_verified']=20;history=wp/'audit_results'/'T11_DJ13658_PARENT_HISTORY_V2_20261124'/'parent_history.git';need(history.is_dir(),'HISTORICAL_REPO_MISSING');need(tr.out(history,'HISTORY_SHALLOW','rev-parse','--is-shallow-repository')=='false','HISTORICAL_SHALLOW')
  local={t['base_commit'] for t in q if tr.has(history,t['base_commit'])};r['local_history_available']=len(local);print('LOCAL_HISTORY_AVAILABLE='+str(len(local))+'/20',flush=True)
  cache=root/'public_parent_cache.git';tr.init(cache,bare=True)
  # Seed only exact frozen parent histories; no broad branch fetch or model exposure.
  for t in q:
   base=t['base_commit']
   if base in local:
    print('CACHE_SEED_LOCAL',flush=True);tr.fetch(cache,str(history),base,cache=True)
  for pos,t in enumerate(q,1):
   need(shutil.disk_usage(root).free>=15*GIB,'LOW_FREE_DISK');base=t['base_commit'];x={'instance_id':t['instance_id'],'status':'STOP_REVIEW'};r['tasks'].append(x);print('PREPARE_PARENT='+str(pos)+'/20',flush=True)
   if base in local:src=history;kind='LOCAL_PARENT_ANCESTRY'
   else:
    src=cache;kind='PUBLIC_EXACT_COMMIT_VIA_LOCAL_CACHE'
    if not tr.has(cache,base):print('PUBLIC_EXACT_FETCH='+str(pos),flush=True);tr.fetch(cache,PUBLIC,base,network=True,cache=True)
    need(tr.out(cache,'CACHE_SHALLOW','rev-parse','--is-shallow-repository')=='false','CACHE_SHALLOW')
   x['parent']=tr.parent(root/'parents'/t['instance_id'],base,src,kind);x['parent_receipt_sha256']=sha(root/'parents'/t['instance_id']/'PARENT.json');x['status']='PARENT_READY';print('PARENT_READY='+str(pos)+'/20',flush=True)
  need(shutil.disk_usage(root).free>=15*GIB,'LOW_FREE_DISK');priv.mkdir(parents=True,exist_ok=False);cmd=b.docker('bridge')+['-e','HF_HUB_DISABLE_IMPLICIT_TOKEN=1','-e','HF_HUB_DISABLE_TELEMETRY=1']+b.mount(k29/'eval_prepare.py','/h/eval_prepare.py')+b.mount(root/'PREP_ROSTER.json','/roster.json')+b.mount(priv,'/output',False)+[b.LANE,'python','-B','-E','/h/eval_prepare.py'];es=time.perf_counter()
  with (logs/'EVAL_PREP.stdout').open('xb') as so,(logs/'EVAL_PREP.stderr').open('xb') as se:
   try:ec=subprocess.run(cmd,env=b.env(),stdout=so,stderr=se,timeout=1800).returncode
   except subprocess.TimeoutExpired:ec=-1
  write(logs/'EVAL_PREP.json',{'exit':ec,'wall_seconds':time.perf_counter()-es,'stdout_sha256':sha(logs/'EVAL_PREP.stdout'),'stderr_sha256':sha(logs/'EVAL_PREP.stderr')});need(ec==0,'EVAL_PREP_EXIT_'+str(ec));m=p.validate_eval(priv,q);r['evaluator_private_location']=str(priv);r['evaluator_manifest_sha256']=sha(priv/'EVAL_MANIFEST.json');r['evaluator_inputs_verified']=len(m);r['preservation_applicable_count']=sum(x['p2p_total']>0 for x in m);r['status']='V50_2_INPUTS_PREPARED_NOT_QUALIFIED'
 except Exception as e:r['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
 r.update(wall_seconds=time.perf_counter()-start,client_cpu_seconds=time.process_time()-cpu,parents_ready=sum(x['status']=='PARENT_READY' for x in r['tasks']),public_git_fetch_attempts=tr.public_fetches if tr else 0,local_git_fetch_attempts=tr.local_fetches if tr else 0,git_commands=tr.count if tr else 0)
 a.download.mkdir(parents=True,exist_ok=True);z=a.download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
 with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',json.dumps(r,sort_keys=True,indent=2))
 for k in ('status','stop','parents_ready','evaluator_inputs_verified','public_git_fetch_attempts','local_git_fetch_attempts'):print(k.upper()+'='+str(r.get(k,'NONE')))
 print('SAFE_RESULT='+str(z)+' SHA256='+sha(z));print('NEW_MODEL_POSTS=0');return 0 if r['status']=='V50_2_INPUTS_PREPARED_NOT_QUALIFIED' else 52
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);p.add_argument('--stop-zip',type=P,required=True);raise SystemExit(main(p.parse_args()))
