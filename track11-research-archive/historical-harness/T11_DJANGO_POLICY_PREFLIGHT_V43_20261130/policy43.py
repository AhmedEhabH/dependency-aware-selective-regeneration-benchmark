"""Offline controlled read/write policy preflight; no model dispatch."""
import argparse, collections, os, pathlib, socket, time, uuid, zipfile, json
from unittest.mock import patch
import dispatch40 as d
import qualify30 as q
import run22 as v
import generate as g
import telemetry36 as tm
P=pathlib.Path; H=P(__file__).resolve().parent
NAME='T11_DJANGO_POLICY_PREFLIGHT_V43_20261130'; POL=('NATIVE_LIKE','SOFT','HARD')
PIN35='91247f995977f9c698a5509092deea13c1a8dc086a3ea7040c3a5b288b39ebe9'
LIMIT={'QWEN':262144,'CLAUDE':1000000}; need=d.need
BASE_ENV=q.env
def env():
 e=BASE_ENV();e.update(GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='',GIT_OPTIONAL_LOCKS='0');return e
q.env=env;v.env=env
# Same frozen edit syntax, deliberately change read/write policy instructions only.
SYSTEM=g.SYSTEM_PROMPT.replace('You are shown a change request and the full current text of the ONLY files you may edit.','You are shown a change request and a common pool of current file contents. Follow the write policy below.').replace('5. You may edit only the files listed as editable. Read-only context files,\n   if any, must not be edited.','5. Follow the write policy in the user message. Only listed existing files may be edited.').replace('6. To create a new file, use its path with an empty SEARCH section.','6. Do not create files.').replace('8. Do not add or change tests unless a test file is listed as editable.','8. Do not add or change tests.')

def no_net(*a,**k):raise RuntimeError('STOP_NETWORK_FORBIDDEN')
def pool(scopes):
 need(set(scopes)==set(d.ARMS),'ARMS');s=v.scope(scopes['RMCSS']);c=sorted(set().union(*[set(v.scope(a)) for a in scopes.values()]));need(set(s)<=set(c) and not any(v.TEST.search(p) for p in c),'POOL');return c,s

def permitted(policy,c,s):
 need(policy in POL and set(s)<=set(c),'POLICY');return list(s if policy=='HARD' else c)

def body(issue,files):
 return '## Change request\n'+issue.strip()+'\n\n## Common read pool (%d)\n'%len(files)+''.join('@@@ BEGIN FILE: %s\n%s\n@@@ END FILE: %s\n\n'%(p,t,p) for p,t in files)

def messages(policy,common,s):
 need(policy in POL,'POLICY')
 if policy=='NATIVE_LIKE': instruction='Write policy: You may edit any listed existing file. Choose files yourself; no preferred subset is supplied.'
 else:
  instruction='Preferred files (in selector order):\n'+'\n'.join(s)+'\n'
  instruction+=('Write policy: Prefer these files when appropriate. You may edit any listed existing file.' if policy=='SOFT' else 'Write policy: You may edit only these preferred files. All other listed files are read-only.')
 return [{'role':'system','content':SYSTEM},{'role':'user','content':common+'## Policy\n'+instruction+'\n\nReply now with edit blocks only.'}]

def payload(m,msg):
 p={'model':d.ROUTES[m][0],'provider':{'order':['deepinfra/turbo'],'allow_fallbacks':False} if m=='QWEN' else d.ct.PROVIDER,'temperature':0,'max_tokens':d.MAXOUT,'usage':{'include':True},'messages':msg};d.validate(d.enc(p),m);return p

def order(ids):
 return [(i,m,p) for j,i in enumerate(ids) for m in (d.MODELS if j%2==0 else d.MODELS[::-1]) for p in ((POL[j%3:]+POL[:j%3]) if j%2==0 else (POL[j%3:]+POL[:j%3])[::-1])]

def authorize_blocks(text,policy,c,s):
 # Used for later evaluator implementation. Frozen parser, strict path allowlist, whole-response denial.
 blocks,needs,stray=g.parse_response(text);allowed=set(permitted(policy,c,s));denied=[b['path'] for b in blocks if b['path'] not in allowed];return {'status':'SCOPE_DENIAL' if denied else ('NO_EDITS' if not blocks else 'AUTHORIZED_BLOCKS_ONLY'),'blocks':[] if denied else blocks,'denied':denied,'need_files':needs,'stray':stray}

def read35():
 d.pin(H/'V35_SAFE.zip',PIN35)
 with zipfile.ZipFile(H/'V35_SAFE.zip') as z:
  need(z.testzip() is None,'V35_CRC');r=json.loads(z.read('REPORT.json'))
 need(r['gold_read'] is False and [x['instance_id'] for x in r['tasks']]==q.IDS,'V35_ORDER');return {x['instance_id']:x for x in r['tasks']}

def tokenizer(wp):
 from tokenizers import Tokenizer
 b=wp/'audit_results'/'T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124';p=b/'TOKENIZER_RECEIPT.json';d.pin(p,'52b030067c9021021cbcdf8d548a44829afc5431db49697f578e07a76478301a');h=d.read(p)['sha256'];d.pin(b/'tokenizer.json',h);t=Tokenizer.from_file(str(b/'tokenizer.json'));t.no_padding();t.no_truncation();return t,h

def prepare(wp,out,report):
 r29,raw=q.receipt();r39=d.source();r35=read35();prior=wp/'audit_results'/'T11_DJANGO_BASELINE_EXTENSION_V39_20261128'/d.RID
 for f,h in [('NONORACLE_SEAL.json',d.NON),('FINAL_SEAL.json',d.FINAL),('PROTOCOL_AMENDMENT.json',d.AMEND)]:d.pin(prior/f,h)
 seal=d.read(prior/'NONORACLE_SEAL.json');need(seal['tasks']==r39['tasks'] and seal['cohort']==q.IDS,'V39_SEAL');need([x['instance_id'] for x in r39['tasks']]==q.IDS,'COHORT');need(d.read(prior/'FINAL_SEAL.json')=={k:x for k,x in r39.items() if k not in ('final_seal_sha256','wall_seconds','host_client_cpu_seconds','client_process_resources')},'V39_FINAL')
 src=wp/'audit_results'/'T11_DJANGO_FRESH_INPUT_PREP_V29_20261127'/q.ROOT29;need((src/('REPORT_'+q.RUN29+'.json')).read_bytes()==raw,'V29_REPORT');d.pin(src/'PREP_ROSTER.json',r29['prep_roster_sha256']);roster=d.read(src/'PREP_ROSTER.json');need([x['instance_id'] for x in roster['tasks']]==q.IDS,'ROSTER');pub=d.read(src/'PUBLIC_SEAL.json');need(pub['run']==q.RUN29 and pub['roster_sha256']==r29['prep_roster_sha256'],'PUBLIC_SEAL');t,tokhash=tokenizer(wp);report['tokenizer_sha256']=tokhash
 records={};entries={};all_ok=True
 for old,p,rr in zip(r39['tasks'],r29['tasks'],roster['tasks']):
  st=time.perf_counter();i=old['instance_id'];print('POLICY_PREFLIGHT='+i,flush=True);repo=src/'parents'/i/'repo';parent=rr['base_commit'];tree=p['parent']['verified']['tree'];need(parent==old['parent']==p['parent']['parent'] and tree==old['tree'],'PARENT_LINK');q.verify_parent(repo,parent,tree,p['parent']['verified']['ancestor_count']);issue=src/'public'/q.RUN29/i/'request.txt';d.pin(issue,old['issue_sha256']);need(old['issue_sha256']==rr['issue_sha256'],'ISSUE_LINK')
  scopes={}
  for a in d.ARMS:
   f=prior/i/a/'scope.txt';d.pin(f,old['requests'][a]['scope_sha256']);scopes[a]=v.scope(f.read_text(encoding='utf8').splitlines());need(len(scopes[a])==old['requests'][a]['scope_count'],'SCOPE_COUNT')
  c,s=pool(scopes);u=wp/'audit_results'/'T11_DJANGO_FRESH_OFFLINE_SIGNALS_V35_20261128'/'c20af8b521ed'/i/'CANDIDATE_UNIVERSE.json';d.pin(u,r35[i]['files_sha256'][u.name]);uni={x['path']:x for x in d.read(u)};need(len(uni)==r35[i]['files'] and set(c)<=set(uni),'UNIVERSE');cards=v.card(repo,c,uni)
  # Git mode validation and raw immutable parent blobs, never working tree contents.
  files=[]
  for x in cards:
   path=x['path'];meta=v.git(repo,'ls-tree','HEAD','--',path).decode('utf8').strip();need(meta.split(' ',1)[0] in ('100644','100755'),'REGULAR_FILE');rawblob=v.git(repo,'show','HEAD:'+path);need(d.sha(rawblob)==x['sha256'],'BLOB_DRIFT');files.append((path,rawblob.decode('utf8')))
  common=body(issue.read_text(encoding='utf8'),files);target=out/i;target.mkdir();d.put(target/'READ_SCOPE.json',cards);d.put(target/'GUIDANCE.json',s);rec={'instance_id':i,'parent':parent,'tree':tree,'issue_sha256':old['issue_sha256'],'common_read_sha256':d.sha(common.encode()),'read_scope_sha256':d.hf(target/'READ_SCOPE.json'),'guidance_sha256':d.hf(target/'GUIDANCE.json'),'read_files':len(c),'guidance_files':len(s),'read_source_bytes':sum(x['bytes'] for x in cards),'candidate_universe_files':len(uni),'candidate_universe_source_bytes':sum(int(x['bytes']) for x in uni.values()),'requests':[]};report['tasks'].append(rec)
  for pol in POL:
   msg=messages(pol,common,s);n=sum(len(x['content'].encode()) for x in msg);chars=sum(len(x['content']) for x in msg);proxy=sum(len(t.encode(x['content'],add_special_tokens=False).ids) for x in msg);screen=min(n+1024,2*proxy+2048);dest=target/pol;dest.mkdir();d.put(dest/'WRITE_SCOPE.json',permitted(pol,c,s))
   for m in d.MODELS:
    ok=chars<=800000 and screen+d.MAXOUT<=LIMIT[m];all_ok=all_ok and ok;md=dest/m;md.mkdir();f=md/'request.json';d.put(f,payload(m,msg));e={'instance_id':i,'policy':pol,'model':m,'request_sha256':d.hf(f),'request_bytes':f.stat().st_size,'read_scope_sha256':rec['read_scope_sha256'],'write_scope_sha256':d.hf(dest/'WRITE_SCOPE.json'),'write_files':len(permitted(pol,c,s)),'guidance_sha256':rec['guidance_sha256'] if pol!='NATIVE_LIKE' else None,'prompt_chars':chars,'prompt_bytes':n,'proxy_input_tokens':proxy,'context_screen_tokens':screen,'historical_context_limit':LIMIT[m],'context_screen_pass':ok,'guard_usd':str(d.guard(n,m))};entries[i,m,pol]=e;rec['requests'].append(e)
  rec['wall_seconds']=time.perf_counter()-st
 plan=[entries[k] for k in order(q.IDS)];need(len(plan)==108,'PLAN_COUNT');d.put(out/'PLAN.json',plan);report.update(planned_requests=108,context_screen_pass_count=sum(x['context_screen_pass'] for x in plan),historical_full_guard_usd=str(sum(d.D(x['guard_usd']) for x in plan)),plan_sha256=d.hf(out/'PLAN.json'));d.put(out/'NONORACLE_SEAL.json',{'protocol_sha256':report['protocol_sha256'],'plan_sha256':report['plan_sha256'],'source_v39_sha256':d.PIN,'tasks':report['tasks'],'dispatch_authorized':False,'context_screen_all_pass':all_ok});report['seal_sha256']=d.hf(out/'NONORACLE_SEAL.json');return all_ok

def main(a):
 st=time.perf_counter();cpu=time.process_time();rid=uuid.uuid4().hex[:12];out=a.wp2/'audit_results'/NAME/rid;out.mkdir(parents=True);r={'status':'STOP_REVIEW','admission':'EXPLORATORY_ONLY','confirmatory':False,'human_review':'NOT_PERFORMED','dispatch_authorized':False,'source_v39_sha256':d.PIN,'source_v42_zip_sha256':'ef095ad0511134f347ce12297024332ad48d69899305b541b5081671f3cec437','protocol_sha256':d.hf(H/'PROTOCOL.md'),'local_artifacts':str(out),'new_model_posts':0,'new_behavioral_test_runs':0,'new_docker_runs':0,'gold_read':False,'raw_gold_patch_read':False,'prior_aggregate_metrics_present_in_source_reports':True,'prior_outcomes_used_as_prompt_or_policy_input':False,'native_unrestricted_implemented':False,'tasks':[]}
 try:
  need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT');d.pin(H/'generate.py',v.PINS['generate.py']);d.write(out/'PROTOCOL.md',(H/'PROTOCOL.md').read_bytes());
  with patch.object(socket.socket,'connect',no_net),patch.object(socket.socket,'connect_ex',no_net),patch.object(socket,'create_connection',no_net):ok=prepare(a.wp2,out,r)
  r['status']='V43_108_CONTROLLED_POLICY_REQUESTS_SEALED_NOT_AUTHORIZED' if ok else 'V43_CONTEXT_SCREEN_BLOCKED_NO_DISPATCH'
 except Exception as ex:r['stop']=str(ex) if str(ex).startswith('STOP_') else type(ex).__name__
 r.update(wall_seconds=time.perf_counter()-st,client_cpu_seconds=time.process_time()-cpu,client_process_resources=tm.process_resources());a.download.mkdir(parents=True,exist_ok=True);zpath=a.download/(NAME+'_SAFE_RESULT_'+rid+'.zip')
 with zipfile.ZipFile(zpath,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',d.enc(r))
 print('STATUS='+r['status']);print('SEALED_REQUESTS='+str(r.get('planned_requests',0)));print('CONTEXT_SCREEN_PASS='+str(r.get('context_screen_pass_count',0)));print('SAFE_RESULT='+str(zpath)+' SHA256='+d.hf(zpath));return 0 if r['status'].startswith('V43_108_') else 43
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);raise SystemExit(main(p.parse_args()))
