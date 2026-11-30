"""Seal matched repair requests; qualify controls. No LLM or embedding API transport."""
import argparse,hashlib,json,os,pathlib,re,subprocess,time,uuid,zipfile,shutil
from contract import convert,encode,MODEL,PROVIDER
P=pathlib.Path; H=P(__file__).resolve().parent; NAME='T11_DJANGO_REPAIR_PREFLIGHT_V22_20261126'
LANE='sha256:d992cc33ef83cacbc16291c1179a30f78520e437fceea3ae45e393d0d7068d33'
PINS={'V17_SAFE.zip':'26b344f7418ca39f4cb85a17d228d31f354e927c4221a6fdf7e205c03ab38d4b','V20_SAFE.zip':'19cd99d49979ce2c18ed5a55c25626f31782fd0dcce64eb5e619c345219c5980','V21_SAFE.zip':'5d42d2336dbcf17f15bc6ae14a656f97a7e33eb1560765e4b05e77cfccf4854e','ROSTER.json':'bc00280528b2e54a6e2276058ac83ca32c689ae4d88858cb2eabdb0a5f231a7c','generate.py':'573cedc079b43471a4a317f9063abf419ef2ce07b511fd9f083f89c9eca62f30','provider.json':'2509f332cfde23a96cc6945af719ead4062d2e248b8c46d25309f02c74115236'}
D=['docker','--context','desktop-linux']; TEST=re.compile(r'(^|/)(tests?|testing)/|(^|/)test_[^/]*\.py$|_tests?\.py$|(^|/)conftest\.py$')
def need(ok,tag):
 if not ok:raise RuntimeError('STOP_'+tag)
def sha(b):return hashlib.sha256(b).hexdigest()
def hf(p):return sha(p.read_bytes())
def pin(p,h):need(p.is_file() and hf(p)==h,'PIN_'+p.name)
def read(p):return json.loads(p.read_bytes())
def put(p,x):
 with p.open('xb') as f:f.write(encode(x));f.flush();os.fsync(f.fileno())
def env():
 e={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ('API_KEY','TOKEN','SECRET','PASSWORD','GIT_CONFIG','GIT_ALTERNATE','GIT_OBJECT','GIT_INDEX','GIT_DIR','GIT_WORK_TREE'))};e.update(GIT_TERMINAL_PROMPT='0',GIT_NO_REPLACE_OBJECTS='1',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull);return e
def cmd(args,timeout=300,check=True):
 q=subprocess.run(list(map(str,args)),capture_output=True,env=env(),timeout=timeout)
 if check:need(q.returncode==0,'COMMAND_EXIT_'+str(q.returncode))
 return q
def git(repo,*args):return cmd(['git','-c','safe.directory=*','-c','core.autocrlf=false','-C',repo,*args]).stdout
def mount(p,t,ro=True):return ['--mount',f'type=bind,source={p.resolve()},target={t}'+(',readonly' if ro else '')]
def docker():return D+['run','--rm','--pull','never','--network','none','--memory','8g','--cpus','4','--pids-limit','2048','--cap-drop','ALL','--security-opt','no-new-privileges','-e','OPENROUTER_API_KEY=']
def reportzip(n):
 with zipfile.ZipFile(H/n) as z:need(z.testzip() is None,'ZIP_CRC');return json.loads(z.read('REPORT.json'))
def pathsafe(p):return isinstance(p,str) and bool(re.fullmatch(r'[A-Za-z0-9_.+/@-]+',p)) and not p.startswith('/') and all(x not in ('','.','..') for x in p.split('/'))
def scope(s):
 need(s and len(s)==len(set(s)) and all(pathsafe(x) for x in s),'INVALID_SCOPE');return s
def scopefile(p,s):p.write_bytes(('\n'.join(scope(s))+'\n').encode())
def metrics(selected,gold):
 s,g=set(selected),set(gold);tp=len(s&g);return {'tp':tp,'fp':len(s-g),'fn':len(g-s),'selected':len(s),'gold':len(g),'precision':tp/len(s) if s else None,'recall':tp/len(g) if g else None,'full_coverage':bool(g) and g<=s}
def gold_paths(raw):
 # Exact old lane rule, but refuse unsupported/ambiguous headers rather than silently dropping them.
 lines=[x for x in raw.decode('utf8').splitlines() if x.startswith('diff --git ')]
 paths=[]
 for line in lines:
  m=re.fullmatch(r'diff --git a/(\S+) b/(\S+)',line);need(m is not None and m[1]==m[2] and pathsafe(m[1]),'GOLD_HEADER_UNSUPPORTED');paths.append(m[1])
 need(bool(paths),'EMPTY_GOLD_PATCH');return sorted({x for x in paths if not TEST.search(x)})
def qualified(g):
 p,r=g['PARENT'],g['REFERENCE'];return p['f2p_total']>0 and p['f2p_pass']==0 and p['p2p_pass']==p['p2p_total'] and not p['resolved'] and r['resolved'] and r['f2p_pass']==r['f2p_total']==p['f2p_total'] and r['p2p_pass']==r['p2p_total']==p['p2p_total']
def card(repo,s,uni):
 out=[]
 for x in scope(s):
  b=git(repo,'show','HEAD:'+x);h=sha(b)
  if uni is not None:need(x in uni and uni[x]['sha256']==h and int(uni[x]['bytes'])==len(b),'SOURCE_BLOB_DRIFT')
  out.append({'path':x,'bytes':len(b),'sha256':h})
 return out
def dry(repo,issue,s,out,i,parent):
 out.mkdir(parents=True);p=out/'scope.txt';scopefile(p,s);q=out/'QWEN';q.mkdir()
 a=docker()+mount(H/'generate.py','/h/generate.py')+mount(H/'provider.json','/h/provider.json')+mount(repo,'/repo')+mount(issue,'/input/request.txt')+mount(p,'/input/scope.txt')+mount(q,'/output',False)+[LANE,'python','/h/generate.py','--repo','/repo','--request','/input/request.txt','--scope','/input/scope.txt','--out','/output','--model','qwen/qwen3-coder','--max-output-tokens','16384','--max-prompt-chars','800000','--instance-id',i,'--extra-body-json','/h/provider.json','--dry-run']
 z=cmd(a,check=False);(out/'dry_stdout.log').write_bytes(z.stdout);(out/'dry_stderr.log').write_bytes(z.stderr);need(z.returncode==0,'DRY_EXIT_'+str(z.returncode));at=read(q/'attempt.json');req=read(q/'request.json');need(at['status']=='DRY_RUN_NO_CALL' and at['posts']==0 and at['parent_sha']==parent and at['scope']==s and not at['context'] and not at['worktree_dirty_ignored'] and at['request_sha256']==hf(q/'request.json'),'DRY_CONTRACT');cl=convert(req);c=out/'CLAUDE';c.mkdir();put(c/'request.json',cl);need(cl['messages']==req['messages'],'PROMPT_DRIFT');return {'scope_sha256':hf(p),'QWEN':hf(q/'request.json'),'CLAUDE':hf(c/'request.json'),'prompt_chars':at['prompt_chars'],'prompt_utf8_bytes':sum(len(m['content'].encode()) for m in req['messages']),'scope_count':len(s)}
def image(tag,logs):
 need(re.fullmatch(r'swebench/sweb\.eval\.x86_64\.django_1776_django-\d+:latest',tag) is not None,'IMAGE_NAME')
 q=cmd(D+['image','inspect',tag],check=False);pulled=False
 if q.returncode!=0:
  need(shutil.disk_usage(logs).free>=10*1024**3,'LOW_HOST_DISK');q=cmd(D+['pull','--platform','linux/amd64',tag],timeout=3600,check=False);(logs/'pull.log').write_bytes(q.stdout+q.stderr);need(q.returncode==0,'IMAGE_PULL');pulled=True;q=cmd(D+['image','inspect',tag])
 im=json.loads(q.stdout)[0];need(im['Os']=='linux' and im['Architecture']=='amd64' and re.fullmatch(r'sha256:[0-9a-f]{64}',im['Id']) and any(x.startswith(tag.split(':')[0]+'@sha256:') for x in im.get('RepoDigests',[])),'IMAGE_IDENTITY');return {'tag':tag,'id':im['Id'],'digests':im['RepoDigests'],'pulled':pulled}
def controls(repo,ev,meta,parent,tree,out):
 out.mkdir(parents=True);im=image(meta['image'],out);put(out/'IMAGE.json',im);empty=out/'empty.diff';empty.write_bytes(b'');timings={}
 for mode,patch in [('PARENT',empty),('REFERENCE',ev/'gold.diff')]:
  print('CONTROL='+ev.name+' '+mode,flush=True);st=time.monotonic();args=docker()+mount(H/'evaluate.sh','/h/evaluate.sh')+mount(repo,'/parent')+mount(ev/'eval.sh','/eval/eval.sh')+mount(patch,'/tmp/patch.diff')+[im['id'],'bash','/h/evaluate.sh',parent,tree];q=cmd(args,timeout=1920,check=False);f=out/(mode+'.log');f.write_bytes(q.stdout+b'\n'+q.stderr);timings[mode]={'exit':q.returncode,'wall_seconds':time.monotonic()-st,'log_sha256':hf(f)}
  put(out/(mode+'_TIMING.json'),timings[mode]);need(q.returncode==0,'CONTROL_EXIT_'+mode)
 q=cmd(docker()+mount(H/'grade22.py','/h/grade22.py')+mount(ev/'row.json','/eval/row.json')+mount(out,'/logs')+[LANE,'python','/h/grade22.py'],timeout=180,check=False);(out/'grade.log').write_bytes(q.stdout+q.stderr);need(q.returncode==0,'GRADE_EXIT');g=json.loads(q.stdout.decode().splitlines()[-1]);return {'image':im,'grades':g,'timings':timings,'qualified':qualified(g)}
def safe_stop(e):return str(e) if str(e).startswith('STOP_') else type(e).__name__
def run(wp,download):
 need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT_OFFLINE');start=time.monotonic();rid=uuid.uuid4().hex[:12];out=wp/'audit_results'/NAME/rid;out.mkdir(parents=True);priv=wp/'T11_DJANGO_V22_EVALUATOR_PRIVATE'/rid;oracle=wp/'T11_DJANGO_V22_ORACLE_ONLY'/rid
 r={'status':'STOP_REVIEW','admission':'DEVELOPMENT_ONLY','confirmatory':False,'new_model_posts':0,'new_embedding_posts':0,'repair_e2e':'NOT_RUN','assigned_tasks':10,'planned_repair_requests':60,'known_prior_selection_cost_usd':'0.08246767','billing_complete':False,'local_artifacts':str(out),'evaluator_private_location':str(priv),'oracle_only_location':str(oracle),'tasks':[]}
 try:
  for n,h in PINS.items():pin(H/n,h)
  v17,v20,v21=(reportzip(n) for n in ('V17_SAFE.zip','V20_SAFE.zip','V21_SAFE.zip'));roster=read(H/'ROSTER.json')['tasks'];ids=[t['instance_id'] for t in roster];need(len(ids)==len(set(ids))==10 and v21['status']=='SIP_RMCSS_COMPLETE_DEVELOPMENT_ONLY' and v21['scored_tasks']==10 and v21['ledger_sha256']=='4f783581e0edc5f348e4b1c1f1944ab9c361eea317c9c8b44aa7ec2f591bb602' and v21['gold_read'] is False,'V21_STATUS');need([x['instance_id'] for x in v21['selections']]==ids,'ROSTER_SELECTION_ORDER');need(v20['offline_seal_sha256']==v21['v20_seal_sha256'],'V20_LINK')
  src=wp/'audit_results'/'T11_DJANGO_BATCH_PREP_V17_20261126'/'parents';v20root=wp/'audit_results'/'T11_DJANGO_OFFLINE_SIGNALS_V20_20261126'/'0700e788660a';v21root=wp/'audit_results'/'T11_DJANGO_SIP_RMCSS_V21_20261126'/'708a2ba967a6';issuebase=wp/'audit_results'/'T11_DJANGO_REPLICATION_V16_1_20261126'/'e547ed3a78f2'/'inputs';pin(v20root/'OFFLINE_SEAL.json',v20['offline_seal_sha256']);need(json.loads(cmd(D+['image','inspect',LANE]).stdout)[0]['Id']==LANE,'LANE_IMAGE')
  a17={x['instance_id']:x for x in v17['tasks']};a20={x['instance_id']:x for x in v20['tasks']};a21={x['instance_id']:x for x in v21['selections']};transport={x['instance_id']:x for x in v21['tasks']};state={}
  # All non-oracle inputs sealed BEFORE opening evaluator files.
  for t in roster:
   i=t['instance_id'];rec={'instance_id':i,'parent':t['base_commit'],'status':'NONORACLE_PENDING'};r['tasks'].append(rec);print('SEAL_NONORACLE='+i,flush=True)
   try:
    repo=src/i/'repo';parent=t['base_commit'];tree=a17[i]['parent']['verified']['tree'];need(git(repo,'rev-parse','HEAD').decode().strip()==parent and git(repo,'rev-parse','HEAD^{tree}').decode().strip()==tree and not git(repo,'status','--porcelain').strip() and not git(repo,'remote').strip() and git(repo,'rev-parse','--is-shallow-repository').strip()==b'false','PARENT_DRIFT');need(not (repo/'.git'/'objects'/'info'/'alternates').exists(),'PARENT_ALTERNATES');issue=issuebase/i/'request.txt';pin(issue,t['issue_sha256']);p=src/i/'bm25'/'b2e7be9b85d7'/'scope.txt';pin(p,a17[i]['bm25_scope_sha256']);bm=scope([x.strip() for x in p.read_text(encoding='utf-8-sig').splitlines() if x.strip() and not x.startswith('#')]);need(len(bm)==5,'BM25_K')
    s=a21[i];pin(v21root/i/'RMCSS_SELECTION.json',s['selection_sha256']);obj=read(v21root/i/'RMCSS_SELECTION.json');need(obj['selected_files']==s['selected_files'] and obj['parent']==parent and obj['threshold']==0.2 and obj['gold_read'] is False and obj['classifier_sha256']==v21['frozen_classifier_sha256'],'SELECTION_DRIFT');pin(v21root/i/'RAW_RESPONSE.bin',transport[i]['response_sha256']);pin(v21root/i/'HTTP_STATUS.json',transport[i]['http_receipt_sha256']);pin(v21root/i/'ATTEMPT_STARTED.json',transport[i]['attempt_sha256']);rm=scope(s['selected_files']);un=v20root/i/'CANDIDATE_UNIVERSE.json';pin(un,a20[i]['files_sha256']['CANDIDATE_UNIVERSE.json']);uni={x['path']:x for x in read(un)};need(len(uni)==a20[i]['files'],'UNIVERSE_COUNT');cards={k:card(repo,l,uni) for k,l in [('BM25',bm),('RMCSS',rm)]};need(sum(x['bytes'] for x in cards['RMCSS'])==s['selected_bytes'],'SELECTED_BYTES_DRIFT');d=out/i;d.mkdir();put(d/'SCOPE_CARDS.json',cards);rec['scope_cards_sha256']=hf(d/'SCOPE_CARDS.json');rec['scope_bytes']={k:sum(x['bytes'] for x in a) for k,a in cards.items()};rec['requests']={};
    for arm,l in [('BM25',bm),('RMCSS',rm)]:rec['requests'][arm]=dry(repo,issue,l,d/arm,i,parent)
    rec['status']='NONORACLE_SEALED';state[i]=(repo,parent,tree,issue,bm,rm,uni,rec)
   except Exception as e:rec.update(status='NONORACLE_BLOCKED',stop=safe_stop(e))
  r['nonoracle_requests_sealed']=sum(len(x.get('requests',{}))*2 for x in r['tasks']);put(out/'NONORACLE_SEAL.json',{'roster':ids,'tasks':r['tasks'],'v21_ledger_sha256':v21['ledger_sha256']});r['nonoracle_seal_sha256']=hf(out/'NONORACLE_SEAL.json');need(len(state)==10 and r['nonoracle_requests_sealed']==40,'NONORACLE_INCOMPLETE_NO_GOLD_READ')
  # Private evaluator and oracle custody separate from non-oracle requests.
  evroot=wp/'T11_DJANGO_V17_EVALUATOR_PRIVATE'/'b2e7be9b85d7';pin(evroot/'EVAL_MANIFEST.json',v17['evaluator_manifest_sha256']);meta={x['instance_id']:x for x in read(evroot/'EVAL_MANIFEST.json')};need(set(meta)==set(ids),'EVAL_ROSTER');priv.mkdir(parents=True);oracle.mkdir(parents=True);r['gold_evaluation_started']=True
  for i in ids:
   repo,parent,tree,issue,bm,rm,uni,rec=state[i];ev=evroot/i;m=meta[i];print('QUALIFY='+i,flush=True)
   try:
    need(set(m['hashes'])=={'row.json','eval.sh','gold.diff'},'EVAL_FILES');need(m['image']==f'swebench/sweb.eval.x86_64.django_1776_django-{i.split("-")[-1]}:latest','IMAGE_TASK');
    for n,h in m['hashes'].items():pin(ev/n,h)
    row=read(ev/'row.json');need(row['instance_id']==i and row['base_commit']==parent and sha(row['problem_statement'].encode())==next(t['issue_sha256'] for t in roster if t['instance_id']==i) and row['patch'].encode()==(ev/'gold.diff').read_bytes(),'EVALUATOR_ROW');g=gold_paths((ev/'gold.diff').read_bytes());eligible=sorted(set(g)&set(uni));rec['fidelity_full_non_test']={k:metrics(s,g) for k,s in [('BM25',bm),('RMCSS',rm)]};rec['fidelity_eligible_universe']={k:metrics(s,eligible) for k,s in [('BM25',bm),('RMCSS',rm)]};rec['gold_outside_universe_count']=len(set(g)-set(uni));
    try:
     # Original lane oracle: non-test developer paths, parent-existing only; never silently filter missing paths.
     gc=card(repo,g,None);gd=oracle/i;gd.mkdir();put(gd/'SCOPE_CARD.json',gc);rec['oracle_request']=dry(repo,issue,g,gd/'GOLD',i,parent);rec['oracle_status']='SEALED'
    except Exception as e:rec.update(oracle_status='BLOCKED',oracle_stop=safe_stop(e))
    rec['controls']=controls(repo,ev,m,parent,tree,priv/i);rec['status']='QUALIFIED' if rec['controls']['qualified'] else 'CONTROL_MISMATCH'
   except Exception as e:rec.update(status='EVALUATOR_BLOCKED',stop=safe_stop(e))
  r['scope_summary']={k:{'files':sum(x['requests'][k]['scope_count'] for x in r['tasks']),'source_bytes':sum(x['scope_bytes'][k] for x in r['tasks']),'prompt_utf8_bytes':sum(x['requests'][k]['prompt_utf8_bytes'] for x in r['tasks'])} for k in ('BM25','RMCSS')}
  if all('fidelity_full_non_test' in x for x in r['tasks']):
   r['fidelity_summary']={kind:{k:{'tp':sum(x[kind][k]['tp'] for x in r['tasks']),'fp':sum(x[kind][k]['fp'] for x in r['tasks']),'fn':sum(x[kind][k]['fn'] for x in r['tasks']),'full_coverage_tasks':sum(x[kind][k]['full_coverage'] for x in r['tasks']),'denominator':10} for k in ('BM25','RMCSS')} for kind in ('fidelity_full_non_test','fidelity_eligible_universe')}
  r['oracle_requests_sealed']=sum(2 for x in r['tasks'] if x.get('oracle_status')=='SEALED');r['qualified_tasks']=sum(x['status']=='QUALIFIED' for x in r['tasks']);r['status']='REPAIR_REQUESTS_SEALED_CONTROLS_QUALIFIED_DEVELOPMENT_ONLY' if r['qualified_tasks']==10 and r['oracle_requests_sealed']==20 else 'PARTIAL_PREFLIGHT_REVIEW_REQUIRED';put(out/'FINAL_SEAL.json',r);r['final_seal_sha256']=hf(out/'FINAL_SEAL.json')
 except Exception as e:r['stop']=safe_stop(e)
 r['wall_seconds']=time.monotonic()-start;download.mkdir(parents=True,exist_ok=True);p=download/f'{NAME}_SAFE_RESULT_{rid}.zip';b=encode(r)
 with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',b)
 print(json.dumps(r,indent=2));print(f'SAFE_RESULT={p} SHA256={hf(p)}');return 0 if r['status']=='REPAIR_REQUESTS_SEALED_CONTROLS_QUALIFIED_DEVELOPMENT_ONLY' else 23
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--wp2',type=P,required=True);a.add_argument('--download',type=P,required=True);x=a.parse_args();raise SystemExit(run(x.wp2,x.download))
