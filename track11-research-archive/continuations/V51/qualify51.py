"""V51: evaluator-only behavioral qualification; no model calls or admission."""
import argparse, collections, contextlib, hashlib, json, os, re, shutil, subprocess, time, uuid, zipfile
from pathlib import Path as P
import telemetry36 as tm
H=P(__file__).resolve().parent
NAME='T11_V51_RQ3_BEHAVIORAL_QUALIFICATION'; RID='261646dad851'
PIN='9c08c04b3c426a4eb7c7b03aa00aebd91693b365feb3aea9c2dfb2399174f8c8'
AUTH='AUTHORIZE_V51_UP_TO_20_PUBLIC_IMAGES_40_OFFLINE_CONTROLS_NO_PAID_CALLS'
D=['docker','--context','desktop-linux']; LANE='sha256:d992cc33ef83cacbc16291c1179a30f78520e437fceea3ae45e393d0d7068d33'; GIB=1024**3

def need(x,m):
 if not x: raise RuntimeError('STOP_'+m)
def sha(b):return hashlib.sha256(b).hexdigest()
def hf(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def pin(p,h):need(p.is_file() and not p.is_symlink() and hf(p)==h,'PIN_'+p.name)
def read(p):return json.loads(p.read_bytes())
def put(p,x):
 with p.open('x',encoding='utf8',newline='\n') as f:json.dump(x,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
def env():
 e={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ('API_KEY','TOKEN','SECRET','PASSWORD','GIT_','PYTHONOPTIMIZE'))};e.update(GIT_TERMINAL_PROMPT='0',GIT_NO_REPLACE_OBJECTS='1',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='');return e
def cmd(args,timeout=300,check=True):
 r=subprocess.run(list(map(str,args)),capture_output=True,env=env(),timeout=timeout)
 if check:need(r.returncode==0,'COMMAND_EXIT_'+str(r.returncode))
 return r
def git(repo,*args):return cmd(['git','--no-optional-locks','-c','safe.directory=*','-c','core.autocrlf=false','-C',repo,*args]).stdout.decode('utf8').strip()
def docker():return D+['run','--rm','--pull','never','--network','none','--memory','8g','--cpus','4','--pids-limit','2048','--cap-drop','ALL','--security-opt','no-new-privileges','-e','OPENROUTER_API_KEY=','-e','PYTHONOPTIMIZE=']
def mount(p,t):return ['--mount',f'type=bind,source={p.resolve()},target={t},readonly']
def tag(i):return f'swebench/sweb.eval.x86_64.django_1776_django-{i.split("-")[-1]}:latest'
def source(p):
 pin(p,PIN)
 with zipfile.ZipFile(p) as z:
  need(z.namelist()==['REPORT.json'] and z.testzip() is None,'SOURCE_ZIP');r=json.loads(z.read('REPORT.json'))
 need(r['status']=='V50_2_INPUTS_PREPARED_NOT_QUALIFIED' and r['admission']=='NOT_ADMITTED' and not r['confirmatory'] and not r['dispatch_authorized'],'SOURCE_STATUS')
 need(r['parents_ready']==r['evaluator_inputs_verified']==r['public_issues_verified']==r['preservation_applicable_count']==20 and all(r[k]==0 for k in ('replacements','new_model_posts','new_control_runs','new_image_pulls','assigned_new_tasks')),'SOURCE_COUNTS')
 need(len(r['tasks'])==len({x['instance_id'] for x in r['tasks']})==20 and all(x['status']=='PARENT_READY' for x in r['tasks']),'SOURCE_TASKS');return r

def verify_parent(repo,parent,tree,count):
 need(git(repo,'rev-parse','HEAD')==parent and git(repo,'rev-parse','HEAD^{tree}')==tree,'PARENT_IDENTITY');need(git(repo,'rev-parse','--is-shallow-repository')=='false','PARENT_SHALLOW');need(not git(repo,'status','--porcelain','--untracked-files=all') and not git(repo,'remote') and not git(repo,'for-each-ref','--format=%(refname)'),'PARENT_DIRTY_OR_REFS');need(not (repo/'.git'/'objects'/'info'/'alternates').exists() and not list((repo/'.git'/'objects'/'pack').glob('*.promisor')),'PARENT_EXTERNAL_OBJECTS');need(int(git(repo,'rev-list','--count','HEAD'))==count,'ANCESTRY_DRIFT')

def inputs(wp,r):
 src=wp/'audit_results'/'T11_V50_2_PARENT_RECOVERY'/RID; ev=wp/'T11_V50_2_EVALUATOR_PRIVATE'/RID
 pin(src/'PREP_ROSTER.json',r['prep_roster_sha256']);pin(src/'OWNER_DECISION.json',r['decision_sha256']);pin(ev/'EVAL_MANIFEST.json',r['evaluator_manifest_sha256'])
 roster=read(src/'PREP_ROSTER.json');dec=read(src/'OWNER_DECISION.json');meta=read(ev/'EVAL_MANIFEST.json');queue=roster['tasks'];ids=[t['instance_id'] for t in queue]
 need(roster['status']=='PREPARATION_ONLY_NOT_ASSIGNED' and roster['revision']=='c104f840cc67f8b6eec6f759ebc8b2693d585d4a' and roster['source_queue_sha256']=='1938e36a5eb54574006b02c4aca7e55a7c11c4e5a7ef939ec8a75a218c3b2e2a','ROSTER')
 need(dec['authorization']=='ACCEPT_BOUNDED_EXPOSURE_UNCERTAINTY_PREPARE_20_NO_REPLACEMENTS' and dec['prep_roster_sha256']==r['prep_roster_sha256'] and dec['gap_count']==3301 and not dec['confirmatory'],'DECISION')
 need(ids==[x['instance_id'] for x in r['tasks']]==[x['instance_id'] for x in meta] and len(ids)==20 and all(len({t[k] for t in queue})==20 for k in ('instance_id','issue_sha256','base_commit')),'QUEUE_ORDER')
 result=[]
 for t,prev,m in zip(queue,r['tasks'],meta):
  i=t['instance_id'];base=t['base_commit'];need(re.fullmatch(r'django__django-[0-9]+',i) and re.fullmatch('[a-f0-9]{40}',base),'TASK_FORMAT');repo=src/'parents'/i/'repo';e=ev/i
  pin(repo.parent/'PARENT.json',prev['parent_receipt_sha256']);p=read(repo.parent/'PARENT.json');need(p==prev['parent'] and p['parent']==base,'PARENT_RECEIPT');tree=p['verified']['tree'];count=p['verified']['ancestor_count'];verify_parent(repo,base,tree,count)
  pin(src/'public'/i/'request.txt',t['issue_sha256']);need(m['image']==tag(i) and set(m['hashes'])=={'eval.sh','row.json','gold.diff'},'EVAL_META')
  for n,h in m['hashes'].items():pin(e/n,h)
  row=read(e/'row.json');need(row['instance_id']==i and row['base_commit']==base and sha(row['problem_statement'].encode())==t['issue_sha256'] and row['patch'].encode()==(e/'gold.diff').read_bytes(),'EVAL_ROW')
  f,p=(json.loads(row[k]) for k in ('FAIL_TO_PASS','PASS_TO_PASS'));need(isinstance(f,list) and isinstance(p,list) and len(f)==len(set(f))==m['f2p_total']>0 and len(p)==len(set(p))==m['p2p_total']>0 and not set(f)&set(p) and all(isinstance(n,str) and n for n in f+p),'TEST_PARTITIONS')
  ident={'instance_id':i,'parent':base,'tree':tree,'ancestor_count':count,'issue_sha256':t['issue_sha256'],'eval_hashes':m['hashes'],'image_tag':m['image'],'f2p_total':len(f),'p2p_total':len(p),'source_sha256':PIN,'implementation_sha256':hf(H/'qualify51.py'),'evaluator_sha256':hf(H/'evaluate.sh'),'grader_sha256':hf(H/'grade22.py'),'measurement_sha256':hf(H/'measure41.sh')};result.append((repo,e,ident))
 return result

def valid_grade(g,f,p):
 need(set(g)=={'PARENT','REFERENCE'},'GRADE_MODES')
 for x in g.values():
  for n,k in ((f,'f2p'),(p,'p2p')):need(type(x[k+'_pass']) is int and type(x[k+'_total']) is int and 0<=x[k+'_pass']<=x[k+'_total']==n,'GRADE_COUNTS')
  need(type(x['resolved']) is bool and x['resolved']==(x['f2p_pass']==f and x['p2p_pass']==p),'GRADE_RESOLVED')
def qualified(g,f,p):
 valid_grade(g,f,p);a,b=g['PARENT'],g['REFERENCE'];return f>0 and p>0 and a['f2p_pass']==0 and a['p2p_pass']==p and b['resolved']
def inspect(ref,t):
 q=cmd(D+['image','inspect',ref],check=False)
 if q.returncode!=0:return None
 im=json.loads(q.stdout)[0];dig=im.get('RepoDigests',[]);need(im['Os']=='linux' and im['Architecture']=='amd64' and re.fullmatch(r'sha256:[a-f0-9]{64}',im['Id']) and any(re.fullmatch(re.escape(t.split(':')[0])+r'@sha256:[a-f0-9]{64}',x) for x in dig),'IMAGE_IDENTITY');return {'tag':t,'id':im['Id'],'digests':sorted(dig)}
def space(out):
 host=shutil.disk_usage(out).free;need(host>=15*GIB,'LOW_HOST_DISK');q=cmd(docker()+[LANE,'sh','-c','df -Pk / | tail -n 1'],timeout=120);s=q.stdout.decode().strip().split();need(len(s)>=6 and s[3].isdigit(),'DOCKER_DISK_UNREADABLE');vm=int(s[3])*1024;need(vm>=15*GIB,'LOW_DOCKER_DISK');return {'host_free_bytes':host,'docker_root_available_bytes':vm}
def acquire(t,out):
 im=inspect(t,t);pulled=False
 if im is None:
  put(out/'DISK_BEFORE_PULL.json',space(out));put(out/'PULL_STARTED.json',{'tag':t,'utc':tm.utc()});st=time.perf_counter();q=cmd(D+['pull','--platform','linux/amd64',t],timeout=3600,check=False);(out/'pull.log').write_bytes(q.stdout+b'\n'+q.stderr);put(out/'PULL_TIMING.json',{'exit':q.returncode,'wall_seconds':time.perf_counter()-st,'log_sha256':hf(out/'pull.log')});need(q.returncode==0,'IMAGE_PULL');im=inspect(t,t);need(im is not None,'IMAGE_MISSING_AFTER_PULL');pulled=True
 put(out/'IMAGE.json',im);return im,pulled

def run(out,mode,args,limit):
 name='t11-v51-'+uuid.uuid4().hex;st=time.perf_counter();cpu=time.process_time();put(out/(mode+'_STARTED.json'),{'container':name,'utc':tm.utc()});log=out/(mode+'.log')
 with log.open('xb') as f:
  try:rc=subprocess.run(docker()+['--name',name]+args,stdout=f,stderr=subprocess.STDOUT,env=env(),timeout=limit).returncode
  except subprocess.TimeoutExpired:
   c=cmd(D+['rm','-f',name],timeout=60,check=False);(out/(mode+'_cleanup.log')).write_bytes(c.stdout+c.stderr);rc=124
  f.flush();os.fsync(f.fileno())
 t={'exit':rc,'wall_seconds':time.perf_counter()-st,'host_client_cpu_seconds':time.process_time()-cpu,'log_sha256':hf(log),'docker_peak_ram_bytes':None,'docker_cpu_seconds':None,'client_process_resources':tm.process_resources()}
 lines=[x.split() for x in log.read_text(encoding='utf8',errors='replace').splitlines() if x.startswith('V41_CGROUP ')]
 if len(lines)==1 and len(lines[0])==3:
  _,mem,ct=lines[0];t['docker_peak_ram_bytes']=int(mem) if mem.isdecimal() else None;t['docker_cpu_seconds']=int(ct)/1e6 if ct.isdecimal() else None
 put(out/(mode+'_TIMING.json'),t);return t

def files(out):return {p.name:hf(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!='CHECKPOINT.json'}
def completed(out,ident):
 cp=read(out/'CHECKPOINT.json');need(cp['identity']==ident and cp['files']==files(out),'CHECKPOINT_DRIFT');r=cp['result'];need(r['status'] in ('CONTROL_QUALIFIED','CONTROL_MISMATCH','CONTROL_BLOCKED'),'CHECKPOINT_STATUS')
 if r['status']!='CONTROL_BLOCKED':
  need(read(out/'GRADES.json')==r['grades'] and qualified(r['grades'],ident['f2p_total'],ident['p2p_total'])==(r['status']=='CONTROL_QUALIFIED'),'CHECKPOINT_GRADE');need(all(r['timings'][m]['exit']==0 and r['timings'][m]['log_sha256']==cp['files'][m+'.log'] for m in ('PARENT','REFERENCE','GRADE')),'CHECKPOINT_TIMINGS')
 return r

def case(repo,e,ident,out):
 if out.exists():need((out/'CHECKPOINT.json').is_file(),'PARTIAL_CASE_NO_AUTO_RETRY');return completed(out,ident),True
 out.mkdir();put(out/'IDENTITY.json',ident);r={'instance_id':ident['instance_id'],'status':'CONTROL_BLOCKED','timings':{},'pulled':False}
 try:
  im,pulled=acquire(ident['image_tag'],out);r.update(image=im,pulled=pulled);need(inspect(im['id'],im['tag'])==im,'IMAGE_DRIFT');put(out/'DISK_BEFORE_CONTROLS.json',space(out));empty=out/'empty.diff';empty.write_bytes(b'')
  for mode,patch in [('PARENT',empty),('REFERENCE',e/'gold.diff')]:
   for n,h in ident['eval_hashes'].items():pin(e/n,h)
   print('CONTROL='+str(mode),flush=True);r['timings'][mode]=run(out,mode,mount(H/'measure41.sh','/h/measure41.sh')+mount(H/'evaluate.sh','/h/evaluate.sh')+mount(repo,'/parent')+mount(e/'eval.sh','/eval/eval.sh')+mount(patch,'/tmp/patch.diff')+[im['id'],'bash','/h/measure41.sh','bash','/h/evaluate.sh',ident['parent'],ident['tree']],1920);need(r['timings'][mode]['exit']==0,'CONTROL_EXIT_'+mode)
  r['timings']['GRADE']=run(out,'GRADE',mount(H/'measure41.sh','/h/measure41.sh')+mount(H/'grade22.py','/h/grade22.py')+mount(e/'row.json','/eval/row.json')+mount(out,'/logs')+[LANE,'bash','/h/measure41.sh','python','-B','/h/grade22.py'],180);need(r['timings']['GRADE']['exit']==0,'GRADE_EXIT');lines=[l for l in (out/'GRADE.log').read_text(encoding='utf8',errors='replace').splitlines() if l.startswith('{')];need(len(lines)==1,'GRADE_JSON');g=json.loads(lines[0]);ok=qualified(g,ident['f2p_total'],ident['p2p_total']);put(out/'GRADES.json',g);r.update(grades=g,status='CONTROL_QUALIFIED' if ok else 'CONTROL_MISMATCH')
 except Exception as ex:r['stop']=str(ex) if str(ex).startswith('STOP_') else type(ex).__name__
 put(out/'CHECKPOINT.json',{'identity':ident,'files':files(out),'result':r});return r,False

@contextlib.contextmanager
def lock(root):
 f=(root/'PROCESS.guard').open('a+b');locked=False
 try:
  if f.seek(0,2)==0:f.write(b'0');f.flush();os.fsync(f.fileno())
  f.seek(0)
  if os.name=='nt':
   import msvcrt;msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
  else:
   import fcntl;fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  locked=True;yield
 finally:
  if locked:
   f.seek(0)
   if os.name=='nt':msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
   else:fcntl.flock(f,fcntl.LOCK_UN)
  f.close()

def main(a):
 st=time.perf_counter();cpu=time.process_time();root=a.wp2/'audit_results'/NAME/RID;priv=a.wp2/'T11_V51_EVALUATOR_PRIVATE'/RID
 r={'status':'STOP_REVIEW','source_sha256':PIN,'admission':'NOT_ADMITTED','confirmatory':False,'human_semantic_review':'NOT_PERFORMED','assigned_new_tasks':0,'dispatch_authorized':False,'new_model_posts':0,'new_embedding_posts':0,'new_sip_posts':0,'replacements':0,'tasks':[],'new_control_attempts_started':0,'new_behavioral_test_runs':0,'new_image_pull_attempts':0,'checkpoint_reused':0,'local_artifacts':str(root),'evaluator_private_location':str(priv)}
 try:
  need(not os.environ.get('OPENROUTER_API_KEY'),'API_KEY_PRESENT');s=source(a.source);cs=inputs(a.wp2,s);r['preflight_verified']=20;r['prep_roster_sha256']=s['prep_roster_sha256'];r['evaluator_manifest_sha256']=s['evaluator_manifest_sha256'];need(json.loads(cmd(D+['image','inspect',LANE]).stdout)[0]['Id']==LANE,'LANE_IMAGE');root.mkdir(parents=True,exist_ok=True);priv.mkdir(parents=True,exist_ok=True)
  with lock(root):
   r['initial_disk']=space(root);need(input('Type '+AUTH+' or ENTER to stop: ').strip()==AUTH,'OWNER_NOT_APPROVED');r['authorization']=AUTH
   for pos,(repo,e,ident) in enumerate(cs,1):
    print('QUALIFY='+str(pos)+'/20',flush=True);dest=priv/ident['instance_id'];x,reused=case(repo,e,ident,dest);r['tasks'].append(dict(x,checkpoint_sha256=hf(dest/'CHECKPOINT.json')));r['checkpoint_reused']+=int(reused)
    if not reused:
     r['new_control_attempts_started']+=sum((dest/(m+'_STARTED.json')).is_file() for m in ('PARENT','REFERENCE'));r['new_behavioral_test_runs']+=sum((dest/(m+'.log')).is_file() and b'V13_EVAL_SCRIPT_STARTED' in (dest/(m+'.log')).read_bytes() for m in ('PARENT','REFERENCE'));r['new_image_pull_attempts']+=int((dest/'PULL_STARTED.json').is_file())
    print('CASE_STATUS='+x['status'],flush=True)
    if x['status']=='CONTROL_BLOCKED':raise RuntimeError('STOP_BLOCKED_CASE_REVIEW_NO_AUTOMATIC_RERUN')
   r['status']='V51_CONTROLS_COMPLETE_NOT_ADMITTED'
 except Exception as ex:r['stop']=str(ex) if str(ex).startswith('STOP_') else type(ex).__name__
 r['counts']=dict(collections.Counter(x['status'] for x in r['tasks']));r['control_qualified_tasks']=r['counts'].get('CONTROL_QUALIFIED',0);r['terminal_count']=len(r['tasks']);r['stage_wall_seconds']=time.perf_counter()-st;r['stage_client_cpu_seconds']=time.process_time()-cpu;r['client_process_resources']=tm.process_resources();r['resource_summary']={m:{k:tm.describe([x['timings'][m][k] for x in r['tasks'] if x.get('timings',{}).get(m,{}).get(k) is not None],20) for k in ('wall_seconds','docker_peak_ram_bytes','docker_cpu_seconds','host_client_cpu_seconds')} for m in ('PARENT','REFERENCE','GRADE')}
 a.download.mkdir(parents=True,exist_ok=True);z=a.download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
 with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',json.dumps(r,sort_keys=True,indent=2,allow_nan=False))
 for k in ('status','stop','terminal_count','control_qualified_tasks','new_control_attempts_started','new_behavioral_test_runs','new_image_pull_attempts','new_model_posts'):print(k.upper()+'='+str(r.get(k,'NONE')))
 print('SAFE_RESULT='+str(z)+' SHA256='+hf(z));return 0 if r['status']=='V51_CONTROLS_COMPLETE_NOT_ADMITTED' else 51
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);p.add_argument('--source',type=P,required=True);raise SystemExit(main(p.parse_args()))
