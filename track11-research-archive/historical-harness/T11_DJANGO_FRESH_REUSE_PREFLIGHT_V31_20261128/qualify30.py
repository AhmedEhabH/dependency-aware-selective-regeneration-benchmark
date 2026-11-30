"""Evaluator-only controls. No model transport, no selection, no assignment."""
import argparse,hashlib,json,os,pathlib,re,shutil,subprocess,time,uuid,zipfile
P=pathlib.Path; H=P(__file__).resolve().parent
NAME='T11_DJANGO_FRESH_CONTROLS_V30_20261128'; RUN29='e93c8c1d0dc6'; ROOT29='d9bd81a88ea5'
D=['docker','--context','desktop-linux']; LANE='sha256:d992cc33ef83cacbc16291c1179a30f78520e437fceea3ae45e393d0d7068d33'
PIN29='df53ae419356da79d57cadd180b545ac57eeae5bc8fee6eea666832549a934eb'
APPROVE='AUTHORIZE_18_PUBLIC_EVAL_IMAGES_AND_36_LOCAL_CONTROLS_ONLY'
IDS=['django__django-'+x for x in '16082 11815 13807 12419 12308 11400 10973 15103 16595 14725 11138 14787 13933 14376 14771 14631 14311 14608'.split()]
GIB=1024**3

def need(ok,tag):
 if not ok:raise RuntimeError('STOP_'+tag)
def sha(b):return hashlib.sha256(b).hexdigest()
def hf(p):return sha(p.read_bytes())
def pin(p,h):need(p.is_file() and hf(p)==h,'PIN_'+p.name)
def read(p):return json.loads(p.read_bytes())
def encode(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,indent=2).encode('utf8')
def put(p,x):
 with p.open('xb') as f:f.write(encode(x));f.flush();os.fsync(f.fileno())
def env():
 e={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ('API_KEY','TOKEN','SECRET','PASSWORD','GIT_CONFIG','GIT_ALTERNATE','GIT_OBJECT','GIT_INDEX','GIT_DIR','GIT_WORK_TREE','PYTHONOPTIMIZE'))};e.update(GIT_TERMINAL_PROMPT='0',GIT_NO_REPLACE_OBJECTS='1',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_OPTIONAL_LOCKS='0');return e
def cmd(args,timeout=300,check=True):
 q=subprocess.run(list(map(str,args)),capture_output=True,env=env(),timeout=timeout)
 if check:need(q.returncode==0,'COMMAND_EXIT_'+str(q.returncode))
 return q
def git(repo,*a):return cmd(['git','-c','safe.directory=*','-c','core.autocrlf=false','-C',repo,*a]).stdout.decode('utf8','strict').strip()
def docker():return D+['run','--rm','--pull','never','--network','none','--memory','8g','--cpus','4','--pids-limit','2048','--cap-drop','ALL','--security-opt','no-new-privileges','-e','OPENROUTER_API_KEY=','-e','PYTHONOPTIMIZE=']
def mount(p,t):return ['--mount',f'type=bind,source={p.resolve()},target={t},readonly']
def error(e):return str(e) if str(e).startswith('STOP_') else type(e).__name__
def expected_image(i):return f'swebench/sweb.eval.x86_64.django_1776_django-{i.split("-")[-1]}:latest'

def receipt():
 pin(H/'V29_SAFE.zip',PIN29)
 with zipfile.ZipFile(H/'V29_SAFE.zip') as z:
  need(z.testzip() is None and z.namelist()==['REPORT.json'],'V29_ARCHIVE');raw=z.read('REPORT.json')
 r=json.loads(raw);need(r['status']=='FRESH_INPUTS_PREPARED_QUALIFICATION_REQUIRED' and r['admission']=='NOT_ADMITTED' and not r['confirmatory'] and not r['dispatch_authorized'],'V29_STATUS')
 need(r['original_queue_count']==20 and r['preparation_candidates']==r['public_issues_verified']==18 and r['replacements']==0 and set(r['withheld_ids'])=={'django__django-11490','django__django-16263'},'V29_COUNTS')
 need(all(r[k]==0 for k in ('assigned_new_tasks','new_model_posts','new_sip_posts','new_embedding_posts','new_behavioral_test_runs','qualified_tasks')),'V29_NO_RUNS')
 need([t['instance_id'] for t in r['tasks']]==IDS and [t['instance_id'] for t in r['evaluators']]==IDS and all(t['status']=='PARENT_AND_BM25_READY' and t['scope_count']==5 for t in r['tasks']),'V29_ROSTER')
 return r,raw

def sealed_inputs(wp,r,raw):
 src=wp/'audit_results'/'T11_DJANGO_FRESH_INPUT_PREP_V29_20261127'/ROOT29; ev=wp/'T11_DJANGO_V29_EVALUATOR_PRIVATE'/RUN29
 need((src/('REPORT_'+RUN29+'.json')).read_bytes()==raw,'V29_LOCAL_REPORT')
 pin(src/'PREP_ROSTER.json',r['prep_roster_sha256']);pin(src/'OWNER_PREP_DECISION.json',r['decision_sha256']);pin(ev/'EVAL_MANIFEST.json',r['evaluator_manifest_sha256'])
 roster=read(src/'PREP_ROSTER.json');need([t['instance_id'] for t in roster['tasks']]==IDS and roster['revision']=='c104f840cc67f8b6eec6f759ebc8b2693d585d4a','PREP_ROSTER')
 decision=read(src/'OWNER_PREP_DECISION.json');need(decision['owner_attestation']=='ACCEPT_BOUNDED_UNCERTAINTY_PREPARE_18_NO_REPLACEMENT' and decision['prep_roster_sha256']==r['prep_roster_sha256'] and decision['gap_count']==2393 and not decision['confirmatory'],'OWNER_DECISION')
 pub=read(src/'PUBLIC_SEAL.json');es=read(src/'EVALUATOR_SEAL.json');need(pub['roster_sha256']==es['roster_sha256']==r['prep_roster_sha256'] and es['run']==RUN29 and es['manifest_sha256']==r['evaluator_manifest_sha256'] and re.fullmatch('[a-f0-9]{12}',pub['run']),'INPUT_SEALS')
 meta=read(ev/'EVAL_MANIFEST.json');need([x['instance_id'] for x in meta]==IDS,'EVAL_ORDER')
 return src,ev,src/'public'/pub['run'],roster['tasks'],meta

def verify_parent(repo,parent,tree,count):
 need(git(repo,'rev-parse','HEAD')==parent,'PARENT_HEAD');need(git(repo,'rev-parse','HEAD^{tree}')==tree,'PARENT_TREE');need(git(repo,'rev-parse','--is-shallow-repository')=='false','PARENT_SHALLOW');need(not git(repo,'status','--porcelain'),'PARENT_DIRTY');need(not git(repo,'remote'),'PARENT_REMOTE');need(not (repo/'.git'/'objects'/'info'/'alternates').exists(),'PARENT_ALTERNATES');need(int(git(repo,'rev-list','--count','HEAD'))==count,'ANCESTRY_DRIFT')

def check_case(src,ev,pub,t,prev,m):
 i=t['instance_id'];d=src/'parents'/i;repo=d/'repo';e=ev/i;parent=t['base_commit'];tree=prev['parent']['verified']['tree'];count=prev['parent']['verified']['ancestor_count']
 need(prev['instance_id']==m['instance_id']==i and prev['parent']['parent']==parent and read(d/'PARENT.json')==prev['parent'],'PARENT_RECEIPT');verify_parent(repo,parent,tree,count)
 pin(pub/i/'request.txt',t['issue_sha256']);s=read(d/'BM25_SEAL.json');need(s['run']==RUN29 and s['issue_sha256']==t['issue_sha256'] and s['scope_sha256']==prev['scope_sha256'] and s['script_sha256']=='575ca7fa7d0550bfc5a93ea6f59fad5f2082c94a6b46f7e7f6dd0f9c7624b656','BM25_SEAL')
 pin(d/'bm25'/RUN29/'scope.txt',prev['scope_sha256']);pin(d/'bm25'/RUN29/'ranking.json',s['ranking_sha256'])
 need(m['image']==expected_image(i) and set(m['hashes'])=={'row.json','eval.sh','gold.diff'},'EVAL_META')
 for n,h in m['hashes'].items():pin(e/n,h)
 # Evaluator-only. Never export issue, test names, reference patch or test patch.
 row=read(e/'row.json');need(row['instance_id']==i and row['base_commit']==parent and sha(row['problem_statement'].encode())==t['issue_sha256'] and row['patch'].encode()==(e/'gold.diff').read_bytes(),'EVAL_ROW')
 f,p=(json.loads(row[n]) for n in ('FAIL_TO_PASS','PASS_TO_PASS'))
 need(isinstance(f,list) and isinstance(p,list) and len(f)>0 and len(f)==len(set(f))==m['f2p_total'] and len(p)==len(set(p))==m['p2p_total'] and not set(f)&set(p) and all(isinstance(x,str) and x for x in f+p),'TEST_PARTITION')
 return repo,e,parent,tree,{'instance_id':i,'parent':parent,'tree':tree,'ancestor_count':count,'issue_sha256':t['issue_sha256'],'bm25_scope_sha256':prev['scope_sha256'],'eval_hashes':m['hashes'],'image_tag':m['image'],'f2p_total':len(f),'p2p_total':len(p)}

def qualified(g,f,p):
 a,b=g['PARENT'],g['REFERENCE'];return f>0 and a['f2p_total']==b['f2p_total']==f and a['p2p_total']==b['p2p_total']==p and a['f2p_pass']==0 and a['p2p_pass']==p and not a['resolved'] and b['f2p_pass']==f and b['p2p_pass']==p and b['resolved']
def inspect_image(ref,tag):
 q=cmd(D+['image','inspect',ref],check=False)
 if q.returncode!=0:return None
 im=json.loads(q.stdout)[0];dig=im.get('RepoDigests',[]);need(im['Os']=='linux' and im['Architecture']=='amd64' and re.fullmatch(r'sha256:[a-f0-9]{64}',im['Id']) and any(re.fullmatch(re.escape(tag.split(':')[0])+r'@sha256:[a-f0-9]{64}',x) for x in dig),'IMAGE_IDENTITY');return {'tag':tag,'id':im['Id'],'digests':sorted(dig)}
def space(out):
 host=shutil.disk_usage(out).free;need(host>=15*GIB,'LOW_HOST_DISK_15GIB')
 q=cmd(docker()+[LANE,'sh','-c','df -Pk / | tail -n 1'],timeout=120);s=q.stdout.decode().strip().split();need(len(s)>=6 and s[3].isdigit(),'DOCKER_DISK_UNREADABLE');vm=int(s[3])*1024;need(vm>=15*GIB,'LOW_DOCKER_DISK_15GIB');return {'host_free_bytes':host,'docker_root_available_bytes':vm}
def acquire(tag,out):
 # No tag re-pull if the image already exists. First acquisition, not a prior published digest pin.
 im=inspect_image(tag,tag);pulled=False
 if im is None:
  put(out/'DISK_BEFORE_PULL.json',space(out));q=cmd(D+['pull','--platform','linux/amd64',tag],timeout=3600,check=False);(out/'pull.log').write_bytes(q.stdout+b'\n'+q.stderr);need(q.returncode==0,'IMAGE_PULL');im=inspect_image(tag,tag);need(im is not None,'IMAGE_MISSING_AFTER_PULL');pulled=True
 put(out/'IMAGE.json',im);return im,pulled

def run_control(repo,ev,parent,tree,im,mode,patch,out):
 name='t11-v30-'+uuid.uuid4().hex;st=time.monotonic();args=docker()+['--name',name]+mount(H/'evaluate.sh','/h/evaluate.sh')+mount(repo,'/parent')+mount(ev/'eval.sh','/eval/eval.sh')+mount(patch,'/tmp/patch.diff')+[im['id'],'bash','/h/evaluate.sh',parent,tree]
 print('CONTROL='+ev.name+' '+mode,flush=True);put(out/(mode+'_STARTED.json'),{'container':name,'image_id':im['id'],'patch_sha256':hf(patch)})
 try:q=cmd(args,timeout=1920,check=False);stdout=q.stdout;stderr=q.stderr;rc=q.returncode
 except subprocess.TimeoutExpired as ex:
  # Only remove this exact container created by this run; no other container/image cleanup.
  stdout=ex.stdout or b'';stderr=ex.stderr or b'';rc=124
  cleanup=cmd(D+['rm','-f',name],timeout=60,check=False);(out/(mode+'_cleanup.log')).write_bytes(cleanup.stdout+b'\n'+cleanup.stderr)
 log=out/(mode+'.log');log.write_bytes(stdout+b'\n'+stderr);result={'exit':rc,'wall_seconds':time.monotonic()-st,'log_sha256':hf(log)};put(out/(mode+'_TIMING.json'),result);return result

def grade(ev,out):
 q=cmd(docker()+mount(H/'grade22.py','/h/grade22.py')+mount(ev/'row.json','/eval/row.json')+mount(out,'/logs')+[LANE,'python','-B','/h/grade22.py'],timeout=180,check=False);(out/'grade.log').write_bytes(q.stdout+b'\n'+q.stderr);need(q.returncode==0,'GRADE_EXIT');return json.loads(q.stdout.decode().splitlines()[-1])
def control_pair(repo,ev,parent,tree,identity,out):
 im,pulled=acquire(identity['image_tag'],out);need(inspect_image(im['id'],im['tag'])==im,'IMAGE_DRIFT');put(out/'DISK_BEFORE_CONTROLS.json',space(out));empty=out/'empty.diff';empty.write_bytes(b'');tim={}
 for mode,patch in [('PARENT',empty),('REFERENCE',ev/'gold.diff')]:
  tim[mode]=run_control(repo,ev,parent,tree,im,mode,patch,out);need(tim[mode]['exit']==0,'CONTROL_EXIT_'+mode)
 g=grade(ev,out);put(out/'GRADES.json',g);ok=qualified(g,identity['f2p_total'],identity['p2p_total']);return {'image':im,'pulled':pulled,'grades':g,'timings':tim,'control_qualified':ok}

def files_hash(out):return {p.name:hf(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!='CHECKPOINT.json'}
def validate_checkpoint(out,identity):
 cp=read(out/'CHECKPOINT.json');need(cp['identity']==identity and cp['files']==files_hash(out),'CHECKPOINT_DRIFT');res=cp['result'];need(res['status'] in ('CONTROL_QUALIFIED','CONTROL_MISMATCH','CONTROL_BLOCKED'),'CHECKPOINT_STATUS')
 if res['status']=='CONTROL_QUALIFIED':
  need(read(out/'GRADES.json')==res['controls']['grades'],'CHECKPOINT_GRADE_LOG')
  need(qualified(res['controls']['grades'],identity['f2p_total'],identity['p2p_total']) and all(res['controls']['timings'][m]['exit']==0 and res['controls']['timings'][m]['log_sha256']==cp['files'][m+'.log'] for m in ('PARENT','REFERENCE')),'CHECKPOINT_GRADES')
 return res

def review_template(identity,result,ev,out):
 return {'instance_id':identity['instance_id'],'review_status':'PENDING_INDEPENDENT_REVIEW','evaluator_only_path':str(ev),'controls_path':str(out),'evaluator_hashes':identity['eval_hashes'],'control_status':result['status'],'reviewer_requirements':['Reviewer must be independent of selector/generator development.','Check issue-to-test relevance, actual failing behavior at parent, preservation tests, reference correction and absence of trivial or unrelated test changes.','Record reviewer identity, date, exact hashes, PASS/FAIL/BLOCKED and rationale in evaluator-only custody.','Do not send test names, patches or reviewer feedback to selector or model.'],'reviewer':None,'decision':None,'rationale':None}

def main():
 a=argparse.ArgumentParser();a.add_argument('--wp2',type=P,required=True);a.add_argument('--download',type=P,required=True);x=a.parse_args();wp=x.wp2;st=time.monotonic();rid=uuid.uuid4().hex[:12];out=wp/'audit_results'/NAME/RUN29;out.mkdir(parents=True,exist_ok=True);priv=wp/'T11_DJANGO_V30_EVALUATOR_PRIVATE'/RUN29;priv.mkdir(parents=True,exist_ok=True);r={'status':'STOP_REVIEW','admission':'NOT_ADMITTED','confirmatory':False,'dispatch_authorized':False,'assigned_new_tasks':0,'new_model_posts':0,'new_embedding_posts':0,'new_sip_posts':0,'new_behavioral_test_runs':0,'new_control_attempts_started':0,'source_v29_sha256':PIN29,'preparation_candidates':18,'withheld_ids':['django__django-11490','django__django-16263'],'replacements':0,'local_artifacts':str(out),'evaluator_private_location':str(priv),'independent_test_review':'PENDING','tasks':[]}
 try:
  need(not os.environ.get('OPENROUTER_API_KEY'),'EXISTING_API_KEY');v29,raw=receipt();src,ev,pub,ts,ms=sealed_inputs(wp,v29,raw);r['prep_roster_sha256']=v29['prep_roster_sha256'];r['decision_sha256']=v29['decision_sha256'];r['evaluator_manifest_sha256']=v29['evaluator_manifest_sha256'];need(json.loads(cmd(D+['image','inspect',LANE]).stdout)[0]['Id']==LANE,'LANE_IMAGE');r['initial_disk']=space(out)
  print('Public evaluator images (up to 18) and fresh network-none PARENT/REFERENCE controls (up to 36). No keys, no model calls, no source changes. Existing checkpoints will not rerun. Independent review still required.')
  need(input('Type '+APPROVE+' or ENTER to stop: ').strip()==APPROVE,'OWNER_NOT_APPROVED');r['authorization']=APPROVE
  reviews=[]
  for t,prev,m in zip(ts,v29['tasks'],ms):
   i=t['instance_id'];case=priv/i;rec={'instance_id':i,'status':'CONTROL_BLOCKED'};r['tasks'].append(rec);print('QUALIFY='+i,flush=True);identity=None
   try:
    repo,e,parent,tree,identity=check_case(src,ev,pub,t,prev,m)
    if case.exists():
     need((case/'CHECKPOINT.json').is_file(),'INCOMPLETE_PRIOR_CASE_NO_AUTO_RETRY');rec.update(validate_checkpoint(case,identity));rec['checkpoint_reused']=True
    else:
     case.mkdir();put(case/'IDENTITY.json',identity)
     try:
      c=control_pair(repo,e,parent,tree,identity,case);rec.update(status='CONTROL_QUALIFIED' if c['control_qualified'] else 'CONTROL_MISMATCH',controls=c)
     except Exception as ex:rec['stop']=error(ex)
     finally:
      r['new_control_attempts_started']+=sum((case/(mode+'_STARTED.json')).exists() for mode in ('PARENT','REFERENCE'))
      r['new_behavioral_test_runs']+=sum((case/(mode+'.log')).is_file() and b'V13_EVAL_SCRIPT_STARTED' in (case/(mode+'.log')).read_bytes() for mode in ('PARENT','REFERENCE'))
      put(case/'CHECKPOINT.json',{'identity':identity,'files':files_hash(case),'result':dict(rec)})
     rec['checkpoint_reused']=False
    rec['checkpoint_sha256']=hf(case/'CHECKPOINT.json');reviews.append(review_template(identity,rec,e,case))
   except Exception as ex:rec.update(status='CONTROL_BLOCKED',stop=error(ex))
  r['control_qualified_tasks']=sum(t['status']=='CONTROL_QUALIFIED' for t in r['tasks']);r['control_mismatch_tasks']=sum(t['status']=='CONTROL_MISMATCH' for t in r['tasks']);r['control_blocked_tasks']=sum(t['status']=='CONTROL_BLOCKED' for t in r['tasks']);r['qualified_tasks']=0 # until independent review, not just automated controls
  reviewpath=priv/('REVIEW_REQUEST_'+rid+'.json');put(reviewpath,{'status':'REVIEW_PENDING','roster_sha256':r['prep_roster_sha256'],'tasks':reviews});r['review_request_sha256']=hf(reviewpath);r['status']='FRESH_CONTROLS_QUALIFIED_INDEPENDENT_REVIEW_REQUIRED' if r['control_qualified_tasks']==18 else 'PARTIAL_CONTROL_QUALIFICATION_REVIEW_REQUIRED'
 except Exception as ex:r['stop']=error(ex)
 r['wall_seconds']=time.monotonic()-st;report=out/('REPORT_'+rid+'.json');put(report,r);x.download.mkdir(parents=True,exist_ok=True);dest=x.download/(NAME+'_SAFE_RESULT_'+rid+'.zip')
 with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:z.write(report,'REPORT.json')
 print(json.dumps(r,indent=2));print('SAFE_RESULT='+str(dest)+' SHA256='+hf(dest));return 0 if r['status']=='FRESH_CONTROLS_QUALIFIED_INDEPENDENT_REVIEW_REQUIRED' else 30
if __name__=='__main__':raise SystemExit(main())
