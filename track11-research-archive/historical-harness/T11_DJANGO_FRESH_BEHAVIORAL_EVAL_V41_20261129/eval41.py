"""V41 evaluator only. No network or paid calls. Fixed 144 accepted receipts, immutable results."""
import argparse,collections,json,os,pathlib,socket,subprocess,time,uuid,zipfile
from unittest.mock import patch
import dispatch40 as d
import recover402 as r
import preflight38 as b
import extend39 as e39
import qualify30 as q
import run22 as v
import telemetry36 as tm
P=pathlib.Path; H=P(__file__).resolve().parent
NAME='T11_DJANGO_FRESH_BEHAVIORAL_EVAL_V41_20261129'; RID=d.RID
PIN='14ef8da1dae3e7b8c2d686ee8900a7fe2486844e8cc9e70aa41b7c650dbc1d9b'; LEDGER='06a465bc7209e826b245bd2e126b083b0141e395218d7c8f96e1c6b9c758d177'
need=d.need; pin=d.pin; read=d.read; put=d.put; hf=d.hf
TERMINAL={'NO_VALID_COMPLETION','NO_EDITS','INVALID_FORMAT','EDIT_APPLY_FAILED','EMPTY_PATCH','SCOPE_DENIAL','RESOLVED','UNRESOLVED'}
MODEL_FAILURE={'NO_EDITS','INVALID_FORMAT','EDIT_APPLY_FAILED','EMPTY_PATCH','BAD_PATH'}

def source():
 pin(H/'V402_SAFE.zip',PIN)
 with zipfile.ZipFile(H/'V402_SAFE.zip') as z:
  need(z.testzip() is None and z.namelist()==['REPORT.json'],'ZIP402');s=json.loads(z.read('REPORT.json'))
 rows=s['tasks'];need(s['status']=='V40_2_144_REPAIR_RESPONSES_COMPLETE_EXPLORATORY_ONLY' and s['accepted_count']==s['http_200_count']==144 and s['unsent_count']==0 and s['all_attempts_cumulative']==145 and s['new_attempt_locks_cumulative']==19 and s['evaluation']=='NOT_RUN' and s['confirmatory'] is False and s['ledger_sha256']==LEDGER==d.sha(d.enc(rows)),'FINAL402')
 need(len(rows)==144 and [(x['instance_id'],x['model'],x['arm']) for x in rows]==d.expected_order(q.IDS) and all(d.accepted(x) and x['transport']['http']==200 for x in rows),'ROW402')
 need(len({x['normalized_telemetry']['response_id'] for x in rows})==144 and d.totals(rows)[0]==d.D(s['known_cost_usd'])==d.D('4.8370357'),'COST402');return s

def coverage_class(s):return e39.coverage_class(s)
def full_reference(s,g):return b.fidelity(s,g)
def snapshot(out):return {p.relative_to(out).as_posix():hf(p) for p in sorted(out.rglob('*')) if p.is_file() and p.name!='CHECKPOINT.json'}
def completed(out,identity):
 cp=read(out/'CHECKPOINT.json');need(cp['identity']==identity and cp['files']==snapshot(out) and cp['result']['repair_status'] in TERMINAL,'CHECKPOINT_DRIFT');return cp['result']
def seal(out,identity,result):
 need(result['repair_status'] in TERMINAL,'NONTERMINAL');put(out/'CHECKPOINT.json',{'identity':identity,'files':snapshot(out),'result':result});return result

def verified_inputs(wp):
 s=source();old=r.source();prior,plan,tok=d.inputs(wp);orig=r.original(wp,plan,old);rawroot=wp/'audit_results'/r.NAME/RID
 need(not (rawroot/'SESSION.lock').exists() and not (orig/'SESSION.lock').exists(),'DISPATCH_ACTIVE');pin(rawroot/'PLAN.json',s['plan_sha256']);need(read(rawroot/'PLAN.json')==plan and r.current(rawroot,plan,old)==s['tasks'],'FINAL_LOCAL_LEDGER');r.gate(s['tasks'])
 chain=b.chain();v39=d.source();old38=e39.source();cv=prior/'EVALUATION_ONLY_COVERAGE.json';pin(cv,v39['coverage_sha256']);need(read(cv)==e39.coverage(old38),'COVERAGE_DRIFT');cvrows={(x['instance_id'],x['arm']):x for x in read(cv)['rows']}
 v.pin(H/'generate.py',v.PINS['generate.py']);v.pin(H/'provider.json',v.PINS['provider.json']);need(json.loads(v.cmd(v.D+['image','inspect',v.LANE]).stdout)[0]['Id']==v.LANE,'LANE_IMAGE')
 src,ev,pub,ts,ms=q.sealed_inputs(wp,chain[29],b.zipreport(29)[1]);ctl=wp/'T11_DJANGO_V30_EVALUATOR_PRIVATE'/q.RUN29;a30=b.index(chain[30]['tasks']);a35=b.index(chain[35]['tasks']);a39=b.index(v39['tasks']);_,v35,_=b.paths(wp);contexts={}
 for t,p,m in zip(ts,chain[29]['tasks'],ms):
  i=t['instance_id'];repo,evcase,parent,tree,identity=q.check_case(src,ev,pub,t,p,m);pin(ctl/i/'CHECKPOINT.json',a30[i]['checkpoint_sha256']);cp=q.validate_checkpoint(ctl/i,identity);need(cp['status']=='CONTROL_QUALIFIED' and cp['controls']==a30[i]['controls'],'CONTROL_DRIFT');im=cp['controls']['image'];need(q.inspect_image(im['id'],im['tag'])==im,'EVAL_IMAGE_DRIFT')
  rec=a39[i];need(rec['parent']==parent and rec['tree']==tree and rec['issue_sha256']==t['issue_sha256'],'PARENT_LINK');pin(prior/i/'SCOPE_CARDS.json',rec['scope_cards_sha256']);cards=read(prior/i/'SCOPE_CARDS.json');u=v35/i/'CANDIDATE_UNIVERSE.json';pin(u,a35[i]['files_sha256'][u.name]);uni={x['path']:x for x in read(u)};gold=v.gold_paths((evcase/'gold.diff').read_bytes());eligible=sorted(set(gold)&set(uni))
  for arm in d.ARMS:
   sf=prior/i/arm/'scope.txt';scope=v.scope(sf.read_text(encoding='utf8').splitlines());need(v.card(repo,scope,uni)==cards[arm],'SCOPE_CARD_DRIFT');c=cvrows[i,arm];need(full_reference(scope,gold)==c['full_reference'] and full_reference(scope,eligible)==c['eligible_reference'],'COVERAGE_RECOMPUTE')
  contexts[i]={'repo':repo,'ev':evcase,'issue':pub/i/'request.txt','parent':parent,'tree':tree,'image':im,'identity':identity,'gold':gold,'eligible':eligible,'coverage':{arm:cvrows[i,arm] for arm in d.ARMS}}
 return s,prior,plan,rawroot,contexts

def run_container(args,out,stage,limit):
 # stdout/stderr merged in arrival order; same isolated images and evaluator semantics.
 name='t11-v41-'+uuid.uuid4().hex;st=time.perf_counter();cpu=time.process_time();put(out/(stage+'_STARTED.json'),{'container':name,'utc':tm.utc()});log=out/(stage+'.log')
 with log.open('xb') as f:
  try:
   p=subprocess.run(v.docker()+['--name',name]+args,stdout=f,stderr=subprocess.STDOUT,env=v.env(),timeout=limit);rc=p.returncode
  except subprocess.TimeoutExpired:
   cleanup=v.cmd(v.D+['rm','-f',name],timeout=60,check=False);d.write(out/(stage+'_cleanup.log'),cleanup.stdout+cleanup.stderr);rc=124
  f.flush();os.fsync(f.fileno())
 t={'exit':rc,'wall_seconds':time.perf_counter()-st,'host_client_cpu_seconds':time.process_time()-cpu,'log_sha256':hf(log),'docker_peak_ram_bytes':None,'docker_cpu_seconds':None,'client_process_resources':tm.process_resources()}
 # Optional cgroup data collected inside container, not provider memory.
 lines=[x.split() for x in log.read_text(encoding='utf8',errors='replace').splitlines() if x.startswith('V41_CGROUP ')]
 if len(lines)==1 and len(lines[0])==3:
  _,mem,ct=lines[0];t['docker_peak_ram_bytes']=int(mem) if mem.isdecimal() else None;t['docker_cpu_seconds']=int(ct)/1e6 if ct.isdecimal() else None
 put(out/(stage+'_TIMING.json'),t);return t

def wrapper():return v.mount(H/'measure41.sh','/h/measure41.sh')
def grade_check(g,c):
 for k in ('f2p','p2p'):
  need(type(g[k+'_pass']) is int and type(g[k+'_total']) is int and 0<=g[k+'_pass']<=g[k+'_total']==c['identity'][k+'_total'],'GRADE_DENOMINATOR')
 need(type(g['resolved']) is bool and g['resolved']==(g['f2p_pass']==g['f2p_total'] and g['p2p_pass']==g['p2p_total']),'GRADE_RESOLVED');return g

def evaluate_one(out,prior,rawroot,entry,row,c):
 i,m,a=entry['instance_id'],entry['model'],entry['arm'];dest=out/'attempts'/i/m/a;src=prior/i/a;raw=d.loc(rawroot,entry)/'RAW_RESPONSE.bin';pin(raw,row['transport']['response_sha256']);pin(src/m/'request.json',entry['request_sha256']);pin(src/'scope.txt',entry['scope_sha256']);scope=v.scope((src/'scope.txt').read_text(encoding='utf8').splitlines())
 identity={'ledger_sha256':LEDGER,'instance_id':i,'model':m,'arm':a,'request_sha256':entry['request_sha256'],'response_sha256':row['transport']['response_sha256'],'scope_sha256':entry['scope_sha256'],'parent':c['parent'],'tree':c['tree'],'image_id':c['image']['id'],'eval_hashes':c['identity']['eval_hashes'],'generator_sha256':hf(H/'generate.py'),'grader_sha256':hf(H/'grade23.py'),'evaluator_sha256':hf(H/'evaluate.sh'),'measurement_sha256':hf(H/'measure41.sh')}
 if dest.exists():
  need((dest/'CHECKPOINT.json').is_file(),'PARTIAL_ATTEMPT_NO_AUTOMATIC_RERUN');return completed(dest,identity),True
 dest.mkdir(parents=True);put(dest/'IDENTITY.json',identity);result={'instance_id':i,'model':m,'arm':a,'request_sha256':entry['request_sha256'],'response_sha256':identity['response_sha256'],'scope_count':len(scope),'coverage':c['coverage'][a],'repair_telemetry':row['normalized_telemetry'],'repair_status':None,'resolved':False,'grade':None,'edit_coverage':None,'need_file_count':None,'need_file_outside_scope_count':None,'need_file_reference_hit_count':None,'need_file_unique_count':None,'denied_count':None,'edited_files_count':None,'patch_sha256':None,'patch_bytes':None,'parse_timing':None,'evaluation_timing':None,'grading_timing':None}
 x=read(raw);need(len(x['choices'])==1,'CHOICE_COUNT');ch=x['choices'][0];reply=ch['message'].get('content')
 if ch.get('finish_reason')!='stop' or not isinstance(reply,str) or not reply.strip():
  result['repair_status']='NO_VALID_COMPLETION';return seal(dest,identity,result),False
 print('PARSE='+i+' '+m+' '+a,flush=True);stub=dest/'reply.txt';d.write(stub,reply.encode());cfg=dest/'provider.json';req=read(src/m/'request.json');put(cfg,{'provider':req['provider'],'usage':req['usage']});parsed=dest/'parsed';parsed.mkdir()
 args=wrapper()+v.mount(H/'generate.py','/h/generate.py')+v.mount(cfg,'/h/provider.json')+v.mount(c['repo'],'/repo')+v.mount(c['issue'],'/input/request.txt')+v.mount(src/'scope.txt','/input/scope.txt')+v.mount(stub,'/stub/reply.txt')+v.mount(parsed,'/output',False)+[v.LANE,'bash','/h/measure41.sh','python','/h/generate.py','--repo','/repo','--request','/input/request.txt','--scope','/input/scope.txt','--out','/output','--model',req['model'],'--max-output-tokens','16384','--max-prompt-chars','800000','--instance-id',i,'--extra-body-json','/h/provider.json','--expect-request-sha256',entry['request_sha256'],'--stub-response','/stub/reply.txt']
 t=run_container(args,dest,'PARSE',300);result['parse_timing']=t;need(t['exit'] in (0,1) and (parsed/'attempt.json').is_file(),'PARSER_INFRA');att=read(parsed/'attempt.json');manifest=read(parsed/'manifest.sha256.json');need(set(manifest)<= {'request.json','raw_text.txt','patch.diff','predictions.jsonl','attempt.json'} and {'request.json','raw_text.txt','attempt.json'}<=set(manifest),'PARSE_MANIFEST')
 for n,h in manifest.items():pin(parsed/n,h)
 pin(parsed/'request.json',entry['request_sha256']);pin(parsed/'raw_text.txt',d.sha(reply.encode()));need(att['request_sha256']==entry['request_sha256'] and att['parent_sha']==c['parent'] and att['posts']==0 and not att['worktree_dirty_ignored'] and att['source']=='STUB_NOT_A_MODEL_RESULT' and att['scope']==scope and not att['context'],'PARSE_CONTRACT')
 status=att['status'];needs=att['need_file_requests'];# path extraction handles the frozen parser's string or mapping representation; no raw paths exported
 paths=[n.get('path') if isinstance(n,dict) else n.split('|',1)[0].strip() if isinstance(n,str) else None for n in needs];paths=[p for p in paths if isinstance(p,str) and v.pathsafe(p)]
 result.update(need_file_count=len(needs),need_file_unique_count=len(set(paths)),need_file_outside_scope_count=sum(p not in scope for p in set(paths)),need_file_reference_hit_count=len(set(paths)&(set(c['gold'])-set(scope))),denied_count=len(att['denied_out_of_scope_edits']),edited_files_count=len(att['files_changed']),patch_sha256=att['patch_sha256'],patch_status=status)
 if status!='PATCH_READY':
  need(status in MODEL_FAILURE and t['exit']==1,'PARSER_REVIEW_'+status);result['repair_status']='INVALID_FORMAT' if status=='BAD_PATH' else status;return seal(dest,identity,result),False
 need(t['exit']==0 and set(att['files_changed'])<=set(scope),'PATCH_CONTRACT');patchfile=parsed/'patch.diff';pin(patchfile,att['patch_sha256']);result['patch_bytes']=patchfile.stat().st_size;result['edit_coverage']={'full_reference':full_reference(att['files_changed'],c['gold']),'eligible_reference':full_reference(att['files_changed'],c['eligible'])}
 if att['denied_out_of_scope_edits']:
  result['repair_status']='SCOPE_DENIAL';return seal(dest,identity,result),False
 # Reuse qualified parent and image; test data only mounted at evaluation.
 for n,h in c['identity']['eval_hashes'].items():pin(c['ev']/n,h)
 print('EVALUATE='+i+' '+m+' '+a,flush=True);logs=dest/'logs';logs.mkdir();args=wrapper()+v.mount(H/'evaluate.sh','/h/evaluate.sh')+v.mount(c['repo'],'/parent')+v.mount(c['ev']/'eval.sh','/eval/eval.sh')+v.mount(patchfile,'/tmp/patch.diff')+[c['image']['id'],'bash','/h/measure41.sh','bash','/h/evaluate.sh',c['parent'],c['tree']];t=run_container(args,logs,'REPAIR',1920);result['evaluation_timing']=t;need(t['exit']==0,'EVAL_INFRA_REVIEW')
 args=wrapper()+v.mount(H/'grade23.py','/h/grade23.py')+v.mount(c['ev']/'row.json','/eval/row.json')+v.mount(logs,'/logs')+[v.LANE,'bash','/h/measure41.sh','python','-B','/h/grade23.py'];t=run_container(args,dest,'GRADE',180);result['grading_timing']=t;need(t['exit']==0,'GRADE_INFRA');lines=[l for l in (dest/'GRADE.log').read_text(encoding='utf8').splitlines() if l.startswith('{')];need(len(lines)==1,'GRADE_JSON');g=grade_check(json.loads(lines[0]),c);result.update(grade=g,resolved=g['resolved'],repair_status='RESOLVED' if g['resolved'] else 'UNRESOLVED');return seal(dest,identity,result),False

def summarize(rows):
 out={}
 for m in d.MODELS:
  out[m]={}
  for a in d.ARMS:
   rr=[x for x in rows if x['model']==m and x['arm']==a];g=[x['grade'] for x in rr if x['grade'] is not None];n=sum(x['resolved'] for x in rr);c={}
   for cls in ('ZERO','PARTIAL','FULL','UNDEFINED'):
    sub=[x for x in rr if x['coverage']['coverage_class']==cls];resolved=sum(x['resolved'] for x in sub);c[cls]={'evaluated_slots':len(sub),'resolved':resolved,'success_rate':resolved/len(sub) if sub else None,'graded':sum(x['grade'] is not None for x in sub),'repair_tokens':sum(x['repair_telemetry']['total_tokens'] for x in sub),'repair_cost_usd':str(sum((d.D(str(x['repair_telemetry']['cost_usd'])) for x in sub),d.D(0)))}
   out[m][a]={'assigned':18,'terminal':len(rr),'graded':len(g),'resolved':n,'assigned_success_rate':n/18 if len(rr)==18 else None,'statuses':dict(collections.Counter(x['repair_status'] for x in rr)),'coverage_association':c,'preservation_assigned':16,'preservation_graded':sum(x['p2p_total']>0 for x in g),'preservation_all_pass':sum(x['p2p_total']>0 and x['p2p_pass']==x['p2p_total'] for x in g),'f2p_pass':sum(x['f2p_pass'] for x in g),'f2p_total_graded':sum(x['f2p_total'] for x in g),'p2p_pass':sum(x['p2p_pass'] for x in g),'p2p_total_graded':sum(x['p2p_total'] for x in g)}
 return out

def main(a):
 start=time.perf_counter();cpu=time.process_time();out=a.wp2/'audit_results'/NAME/RID;out.mkdir(parents=True,exist_ok=True);report={'status':'STOP_REVIEW','admission':'EXPLORATORY_ONLY','confirmatory':False,'human_review':'NOT_PERFORMED','policy':'HARD_SCOPED_CONTEXT_AND_WRITE','source_v402_sha256':PIN,'source_ledger_sha256':LEDGER,'local_artifacts':str(out),'new_model_posts':0,'new_sip_posts':0,'new_embedding_posts':0,'new_repair_posts':0,'new_behavioral_evaluation_attempts_started':None,'checkpoint_reused':0,'assigned':144,'tasks':[]};session=out/'SESSION.lock';held=False;before={stage:len(list(out.glob('attempts/*/*/*/'+('logs/' if stage=='REPAIR' else '')+stage+'_STARTED.json'))) for stage in ('PARSE','REPAIR','GRADE')}
 try:
  need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT_OFFLINE');need(not session.exists(),'SESSION_ACTIVE');d.write(session,b'ACTIVE');held=True
  with patch.object(socket.socket,'connect',b.no_net),patch.object(socket.socket,'connect_ex',b.no_net),patch.object(socket,'create_connection',b.no_net):
   s,prior,plan,rawroot,ctx=verified_inputs(a.wp2);report['preflight_verified']=True;report['disk_before']=q.space(out);report['source_cost_usd']=s['known_cost_usd'];report['original_429_reserve_usd']=s['unknown_cost_reserve_estimate_usd'];report['source_plan_sha256']=s['plan_sha256'];print('PREFLIGHT_VERIFIED_144=YES',flush=True)
   for e,row in zip(plan,s['tasks']):
    report['current_slot']={k:e[k] for k in ('instance_id','model','arm')};z,reuse=evaluate_one(out,prior,rawroot,e,row,ctx[e['instance_id']]);report['tasks'].append(dict(z,checkpoint_sha256=hf(out/'attempts'/e['instance_id']/e['model']/e['arm']/'CHECKPOINT.json')));report['checkpoint_reused']+=int(reuse)
   r.original(a.wp2,plan,r.source());need(len(report['tasks'])==144 and r.current(rawroot,plan,r.source())==s['tasks'],'FINAL_SOURCE_DRIFT');report['status']='V41_144_REPAIR_OUTCOMES_EVALUATED_EXPLORATORY_ONLY';report['current_slot']=None
 except BaseException as exc:report['stop']=str(exc) if str(exc).startswith('STOP_') else type(exc).__name__
 finally:
  if held:session.unlink()
  report['terminal_count']=len(report['tasks']);report['graded_count']=sum(x['grade'] is not None for x in report['tasks']);report['new_terminal_count']=report['terminal_count']-report['checkpoint_reused'];after={stage:len(list(out.glob('attempts/*/*/*/'+('logs/' if stage=='REPAIR' else '')+stage+'_STARTED.json'))) for stage in ('PARSE','REPAIR','GRADE')};report['container_start_receipts_cumulative']=after;report['container_start_receipts_new']={k:after[k]-before[k] for k in after};report['new_behavioral_evaluation_attempts_started_upper_bound']=after['REPAIR']-before['REPAIR'];report['new_behavioral_test_runs']=None # STARTED is written before container launch; do not claim a test started merely from a lock.
  report['summary']=summarize(report['tasks']);report['stage_wall_seconds']=time.perf_counter()-start;report['stage_client_cpu_seconds']=time.process_time()-cpu;report['client_process_resources']=tm.process_resources();report['billing_complete']=False
  a.download.mkdir(parents=True,exist_ok=True);p=a.download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
  with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',d.enc(report))
  print('STATUS='+report['status']);print('TERMINAL_COUNT='+str(report['terminal_count']));print('GRADED_COUNT='+str(report['graded_count']));print('SAFE_RESULT='+str(p)+' SHA256='+hf(p),flush=True)
 return 0 if report['status'].startswith('V41_144_') else 41
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);raise SystemExit(main(p.parse_args()))
