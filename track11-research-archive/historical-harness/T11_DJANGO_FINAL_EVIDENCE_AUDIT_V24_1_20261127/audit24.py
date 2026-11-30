"""V24 is offline-only; no new calls or evaluator test runs. Originals are read-only evidence."""
import argparse, json, os, re, sys, time, uuid, zipfile, collections
from pathlib import Path as P
from decimal import Decimal as D
import run23 as old
import final429 as emb
from metrics24 import compare
from contract import encode
H=P(__file__).resolve().parent;v=old.v;need=v.need;pin=v.pin;read=v.read;hf=v.hf
NAME='T11_DJANGO_FINAL_EVIDENCE_AUDIT_V24_1_20261127'
PREVIOUS='T11_DJANGO_FINAL_EVIDENCE_AUDIT_V24_20261126'
PREVIOUS_RID='4ee5b4225bce'
STOP_SHA='ab8c7316243ef172f9cbb9d0bcd19ed9a97a0150de10d3ed212d121e2809ad9d'
PINS={'V23_SAFE.zip':'5405838e287a52c294a514cd30472d9fd886bfdc73719f316a6ce12140039ebb','V22_SAFE.zip':old.V22,'V21_SAFE.zip':'5d42d2336dbcf17f15bc6ae14a656f97a7e33eb1560765e4b05e77cfccf4854e','V20_SAFE.zip':'19cd99d49979ce2c18ed5a55c25626f31782fd0dcce64eb5e619c345219c5980','V19_6_FINAL.zip':'480e2da47afcf7b381241d2d947b998b85c3b24df240355e0b19abc865cb4a95','V15_SAFE.zip':'51b8d41b9ef487d859978c9cf8d9c4b254c750277d055401fcb11f35fd76837a'}
def pinned(n):
 pin(H/n,PINS[n]);return v.reportzip(n)
def block_net(event,args):
 if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.gethostbyname','socket.gethostbyaddr','socket.sendto','socket.getnameinfo'):raise RuntimeError('STOP_NETWORK_DISABLED')
def strict_cmd(args,timeout=300,check=True):
 a=list(map(str,args));need(a[0]=='git' or a[:4]==['docker','--context','desktop-linux','image'] and a[4]=='inspect' or a[:4]==['docker','--context','desktop-linux','run'] and '--network' in a and a[a.index('--network')+1]=='none' and '--pull' in a and a[a.index('--pull')+1]=='never','COMMAND_NOT_OFFLINE');return ORIGINAL_CMD(a,timeout,check)
ORIGINAL_CMD=v.cmd

def stable_parser(a):return {k:x for k,x in a.items() if k!='utc'}
def validate_manifest(p):
 a=read(p/'attempt.json');m=read(p/'manifest.sha256.json');expected={'attempt.json','request.json','raw_text.txt'}|({'patch.diff','predictions.jsonl'} if a['status']=='PATCH_READY' else set());need(set(m)==expected,'PARSE_FILES');need({x.name for x in p.iterdir()}==expected|{'manifest.sha256.json'},'PARSE_DIRECTORY');
 for n,h in m.items():pin(p/n,h)
 return a,m

def match_row(row,t):
 need(all(t.get(k)==x for k,x in row.items()),'V23_ROW_DRIFT');need(row['transport']['http']==200 and row['route_verified'] and row['price_guard_pass'],'REPAIR_CONTRACT')

def audit_selection(wp,entries,prior,oracle,report):
 s=pinned('V21_SAFE.zip');o=pinned('V20_SAFE.zip');f=pinned('V19_6_FINAL.zip');h=pinned('V15_SAFE.zip');need(s['scored_tasks']==10 and f['remaining_groups']==0,'SELECTION_COMPLETION');root=wp/'audit_results'/'T11_DJANGO_SIP_RMCSS_V21_20261126'/'708a2ba967a6';v20=wp/'audit_results'/'T11_DJANGO_OFFLINE_SIGNALS_V20_20261126'/'0700e788660a';pin(v20/'OFFLINE_SEAL.json',o['offline_seal_sha256']);
 for t in o['tasks']:
  for n,sha in t['files_sha256'].items():pin(v20/t['instance_id']/n,sha)
 sts={x['instance_id']:x for x in s['selections']};cost=D(0);tokens=0
 for t in s['tasks']:
  i=t['instance_id'];d=root/i;pin(v20/i/'SIP_REQUEST.json',t['request_sha256']);pin(d/'ATTEMPT_STARTED.json',t['attempt_sha256']);pin(d/'HTTP_STATUS.json',t['http_receipt_sha256']);pin(d/'RAW_RESPONSE.bin',t['response_sha256']);pin(d/'RMCSS_SELECTION.json',sts[i]['selection_sha256']);raw=read(d/'RAW_RESPONSE.bin');need(raw['usage']==t['usage'] and raw['model']=='qwen/qwen3-coder' and raw['provider']=='DeepInfra' and read(d/'HTTP_STATUS.json')['status']==200,'SIP_RECEIPT');sel=read(d/'RMCSS_SELECTION.json');need(sel['selected_files']==sts[i]['selected_files'] and set(sel['selected_files'])==set((prior/i/'RMCSS'/'scope.txt').read_text(encoding='utf8').splitlines()),'SCOPE_SELECTION_DRIFT');cost+=D(str(raw['usage']['cost']));tokens+=raw['usage']['total_tokens']
 need(cost==D(s['known_sip_cost_usd']),'SIP_COST_DRIFT');report['sip_receipts_verified']=10
 # Reuse original complete V19.6 ledger checker, not its dispatch or finalize entry points.
 for n,sha in emb.PINS.items():pin(H/n,sha)
 base=wp/emb.prior.old.BASE;specs=emb.prior.old.verify_seal(base);state,spec,entry,diag=emb.baseline(base,specs);snap={};need(emb.snapshot(base,state,spec,entry,snap)=='ACCEPTED','FINAL_EMBEDDING_STATUS');need(snap['ledger_sha256']==f['ledger_sha256'] and snap['known_total_embedding_cost_usd']==f['known_total_embedding_cost_usd'] and snap['known_accepted_prompt_tokens']==f['known_accepted_prompt_tokens'],'EMBEDDING_LEDGER');p=base/'RECOVERY_ACCEPTED_MAPPING.json';pin(p,f['accepted_mapping_sha256']);mapping=read(p)['accepted_group_paths'];need(mapping=={**state[4],spec['id']:emb.REL},'EMBEDDING_MAPPING');query=[read(base/mapping[x['id']]/'ACCEPTED.json')['usage'] for x in specs if x['kind']=='QUERY'];need(len(query)==10,'QUERY_COUNT');report['embedding_receipts_verified']=266
 return {'cost':str(cost),'tokens':tokens},{'cost':f['known_total_embedding_cost_usd'],'tokens':f['known_accepted_prompt_tokens']},{'cost':str(sum(D(x['cost_usd']) for x in query)),'tokens':sum(x['prompt_tokens'] for x in query)},{'cost':h['known_embedding_cost_usd'],'tokens':h['known_embedding_tokens']}

def audit_task(i,entries,rows,expected,ctx,root,prior,oracle,out,v22,report,reuse=None):
 repo,issue,ev,parent,tree,im,ref=ctx;out.mkdir();parse_plan=[];grade_expected={};records=[];mounts=[];gmounts=[]
 for e,row,t in zip(entries,rows,expected):
  match_row(row,t);slot=e['arm']+'_'+e['model'];d=old.location(root,e);src=old.source(prior,oracle,e);raw=read(d/'RAW_RESPONSE.bin');reply=raw['choices'][0]['message']['content'];need(len(raw['choices'])==1 and raw['choices'][0]['finish_reason']=='stop' and isinstance(reply,str) and bool(reply.strip()),'REPLY_CONTRACT');pin(d/'reply.txt',v.sha(reply.encode()));q=read(src/e['model']/'request.json');need(read(d/'provider.json')=={'provider':q['provider'],'usage':q['usage']},'PROVIDER_CONFIG');a,m=validate_manifest(d/'parsed');need(a['request_sha256']==e['request_sha256'] and a['parent_sha']==parent and a['posts']==0 and a['source']=='STUB_NOT_A_MODEL_RESULT' and a['scope']==(src/'scope.txt').read_text(encoding='utf8').splitlines() and not a['context'] and not a['worktree_dirty_ignored'],'PARSE_CONTRACT');need(m['request.json']==e['request_sha256'] and m['raw_text.txt']==v.sha(reply.encode()),'PARSE_INPUT_DRIFT');need(t['patch_status']==a['status'] and t['patch_sha256']==a['patch_sha256'] and t['need_file_count']==len(a['need_file_requests']) and t['denied_count']==len(a['denied_out_of_scope_edits']) and read(d/'PARSE_TIMING.json')==t['parse_timing'],'PARSE_REPORT_DRIFT')
  parse_plan.append(dict(slot=slot,instance_id=i,wire_model=q['model'],request_sha256=e['request_sha256']));mounts+=v.mount(src/'scope.txt',f'/scopes/{slot}.txt')+v.mount(d/'reply.txt',f'/replies/{slot}.txt')+v.mount(d/'provider.json',f'/configs/{slot}.json');records.append((slot,d,a,m,t))
  if a['status']=='PATCH_READY':
   need(not a['denied_out_of_scope_edits'] and set(a['files_changed'])<=set(a['scope']) and bool(a['files_changed']),'PATCH_SCOPE');pin(d/'parsed'/'patch.diff',t['patch_sha256']);need(read(d/'EVAL_TIMING.json')==t['evaluation'] and t['evaluation']['exit']==0,'EVAL_TIMING_DRIFT');pin(d/'logs'/'REPAIR.log',t['evaluation']['log_sha256']);gmounts+=v.mount(d/'logs'/'REPAIR.log',f'/logs/{slot}.log');grade_expected[slot]=t['grade'];need(t['resolved']==t['grade']['resolved'] and t['repair_status']==('RESOLVED' if t['resolved'] else 'UNRESOLVED'),'STATUS_GRADE_DRIFT')
  else:need(t['repair_status']==a['status'] and t['resolved'] is False and 'grade' not in t,'FAILED_STATUS_DRIFT')
 v.put(out/'PARSE_PLAN.json',parse_plan)
 report['stage']='PARSER_REPLAY';report['active_task']=i
 if reuse is not None:
  need(read(reuse/'PARSE_PLAN.json')==parse_plan,'PREVIOUS_PARSE_PLAN_DRIFT');replay_root=reuse
 else:
  replay_root=out;cmd=v.docker()+v.mount(H/'replay_batch.py','/h/replay_batch.py')+v.mount(H/'generate.py','/h/generate.py')+v.mount(repo,'/repo')+v.mount(issue,'/input/request.txt')+v.mount(out,'/audit',False)+mounts+[v.LANE,'python','-B','/h/replay_batch.py'];q=v.cmd(cmd,timeout=2000,check=False);save_process(out,'PARSER_BATCH',q,report);need(q.returncode==0,'PARSER_BATCH_EXIT')
 for slot,d,a,m,t in records:
  ar,mr=validate_manifest(replay_root/slot/'replay');need(stable_parser(ar)==stable_parser(a) and {k:x for k,x in mr.items() if k!='attempt.json'}=={k:x for k,x in m.items() if k!='attempt.json'} and read(replay_root/slot/'exit.json')['exit']==t['parse_timing']['exit'],'REPLAY_MISMATCH_'+slot);report['parser_replays_verified']+=1
  if reuse is not None:report['previous_parser_replays_revalidated']+=1
 # Evaluator-only material is mounted only for log regrading, after all parser replays for this task.
 evpriv=v22['private']/i;qual=v22['task']['controls']
 for mode in ('PARENT','REFERENCE'):
  p=evpriv/(mode+'.log');pin(p,qual['timings'][mode]['log_sha256']);gmounts+=v.mount(p,f'/logs/{mode}.log');grade_expected[mode]=qual['grades'][mode]
 report['stage']='LOG_REGRADING';v.put(out/'GRADE_PLAN.json',list(grade_expected));p=v.cmd(v.docker()+v.mount(H/'regrade_batch.py','/h/regrade_batch.py')+v.mount(ev/'row.json','/eval/row.json')+v.mount(out/'GRADE_PLAN.json','/audit/GRADE_PLAN.json')+gmounts+[v.LANE,'python','-B','/h/regrade_batch.py'],timeout=300,check=False);save_process(out,'REGRADE_BATCH',p,report)
 try:payload=json.loads(p.stdout.decode().splitlines()[-1])
 except (ValueError,IndexError,UnicodeError):raise RuntimeError('STOP_REGRADE_NO_STRUCTURED_RESULT')
 need(isinstance(payload,dict) and set(payload)=={'grades','marker_checks','errors'},'REGRADE_RESULT_FORMAT');v.put(out/'REGRADE_DIAGNOSTICS.json',payload)
 report['marker_checks'][i]=payload['marker_checks'];report['regrade_errors'][i]=payload['errors'];need(p.returncode==0 and not payload['errors'],'REGRADE_WORKER_FAILED');g=payload['grades'];need(g==grade_expected,'REGRADE_MISMATCH');v.put(out/'REGRADED.json',g);report['control_logs_regraded']+=2;report['repair_logs_regraded']+=len(g)-2
 report['stage']='FAILURE_ANALYSIS'
 # Diagnostic only, never new selection or generation; gold paths not exported.
 gold=set(v.gold_paths((ev/'gold.diff').read_bytes()));f=[]
 uni={x['path'] for x in read(v22['universe'])};eligible=gold&uni
 for arm in ('BM25','RMCSS'):
  a=next(a for _,_,a,_,t in records if t['arm']==arm);need(v.metrics(a['scope'],gold)==v22['task']['fidelity_full_non_test'][arm] and v.metrics(a['scope'],eligible)==v22['task']['fidelity_eligible_universe'][arm],'FIDELITY_RECOMPUTE')
 need(len(gold-uni)==v22['task']['gold_outside_universe_count'],'UNIVERSE_COVERAGE')
 for slot,d,a,m,t in records:
  requested={x['path'] for x in a['need_file_requests']};scope=set(a['scope']);f.append({'instance_id':i,'arm':t['arm'],'model':t['model'],'status':t['repair_status'],'resolved':t['resolved'],'gold_coverage':gold<=scope,'need_file_count':len(requested),'need_file_outside_scope_count':len(requested-scope),'need_file_reference_path_hits':len(requested&gold),'changed_reference_path_hits':len(set(a['files_changed'])&gold),'f2p_pass':t.get('grade',{}).get('f2p_pass'),'f2p_total':t.get('grade',{}).get('f2p_total'),'p2p_pass':t.get('grade',{}).get('p2p_pass'),'p2p_total':t.get('grade',{}).get('p2p_total')})
 return f

def save_process(out,label,q,report):
 # Keep private subprocess output local; safe report only contains exit and hashes.
 for suffix,data in [('stdout',q.stdout),('stderr',q.stderr)]:
  with (out/(label+'.'+suffix)).open('xb') as f:f.write(data)
 report['last_command']={'stage':label,'exit':q.returncode,'stdout_sha256':v.sha(q.stdout),'stderr_sha256':v.sha(q.stderr),'stderr_bytes':len(q.stderr)}

def previous_checkpoint(wp):
 pin(H/'V24_STOP.zip',STOP_SHA);r=v.reportzip('V24_STOP.zip');need(r['status']=='STOP_REVIEW' and r['stop']=='STOP_COMMAND_EXIT_1' and r['parser_replays_verified']==6 and r['repair_logs_regraded']==0 and r['control_logs_regraded']==0 and not r['verified_tasks'] and r['repair_receipts_verified']==60 and r['sip_receipts_verified']==10 and r['embedding_receipts_verified']==266,'PREVIOUS_STOP_CONTRACT')
 return wp/'audit_results'/PREVIOUS/PREVIOUS_RID/'django__django-11740'

def main():
 a=argparse.ArgumentParser();a.add_argument('--wp2',type=P,required=True);a.add_argument('--download',type=P,required=True);args=a.parse_args();st=time.monotonic();rid=uuid.uuid4().hex[:12];report=dict(status='STOP_REVIEW',admission='DEVELOPMENT_ONLY',confirmatory=False,new_model_posts=0,new_sip_posts=0,new_embedding_posts=0,new_behavioral_test_runs=0,billing_complete=False,parser_replays_verified=0,repair_logs_regraded=0,control_logs_regraded=0,assigned_tasks=10,assigned_attempts=60,verified_tasks=[],failure_diagnostics=[],previous_parser_replays_revalidated=0,marker_checks={},regrade_errors={},stage="PREFLIGHT")
 try:
  need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT');sys.addaudithook(block_net);v.cmd=strict_cmd
  reuse=previous_checkpoint(args.wp2);r=pinned('V23_SAFE.zip');need(r['status']=='REPAIR_BATCH_EVALUATED_DEVELOPMENT_ONLY' and len(r['tasks'])==60 and r['unsent_count']==0,'V23_COMPLETE');root,entries,contexts,prior,oracle=old.inputs(args.wp2);pin(root/'PLAN.json',r['plan_sha256']);need(read(root/'PLAN.json')==entries,'PLAN_DRIFT');rows=old.scan(root,entries);need(v.sha(encode(rows))==r['ledger_sha256'],'V23_LEDGER_DRIFT');need(all(x['state']=='ATTEMPTED_NO_REPLAY' for x in rows),'UNSENT_OR_LOCKED');need(old.summary(r['tasks'])==r['summary'],'SUMMARY_DRIFT');need(len({(x['instance_id'],x['arm'],x['model']) for x in rows})==60,'DUPLICATE_ATTEMPT');report['repair_receipts_verified']=60;report['repair_ledger_sha256']=r['ledger_sha256'];report['repair_cost_usd']=str(old.totals(rows)[0]);need(report['repair_cost_usd']==r['known_cost_usd'],'REPAIR_COST_DRIFT')
  sip,ei,query,hist=audit_selection(args.wp2,entries,prior,oracle,report);report['selection_accounting']={'sip':sip,'new_embeddings_including_queries':ei,'query_subset':query,'historical_anchor_acquisition_including_old_query_and_probes':hist,'failed_attempt_reserve_estimate_usd':'0.00103757','notes':'Known costs only; historical acquisition is not a measured fresh cold build. Warm assumes all code index exists. Do not sum per-model counterfactual selection charges as actual cohort spending.'}
  out=args.wp2/'audit_results'/NAME/rid;out.mkdir(parents=True,exist_ok=False);report['local_artifacts']=str(out);v22=pinned('V22_SAFE.zip');t22={t['instance_id']:t for t in v22['tasks']};priv=args.wp2/'T11_DJANGO_V22_EVALUATOR_PRIVATE'/old.RID
  for i,ctx in contexts.items():
   idx=[j for j,e in enumerate(entries) if e['instance_id']==i];print('AUDIT_TASK='+i,flush=True);f=audit_task(i,[entries[j] for j in idx],[rows[j] for j in idx],[r['tasks'][j] for j in idx],ctx,root,prior,oracle,out/i,{'private':priv,'task':t22[i],'universe':args.wp2/'audit_results'/'T11_DJANGO_OFFLINE_SIGNALS_V20_20261126'/'0700e788660a'/i/'CANDIDATE_UNIVERSE.json'},report,reuse=reuse if i=='django__django-11740' else None);report['failure_diagnostics']+=f;report['verified_tasks'].append(i);print('VERIFIED='+i,flush=True)
  need(report['previous_parser_replays_revalidated']==6,'PREVIOUS_REPLAY_COUNT');need(report['parser_replays_verified']==60 and report['repair_logs_regraded']==44 and report['control_logs_regraded']==20 and len(report['verified_tasks'])==10,'AUDIT_DENOMINATOR');report['comparison']=compare(r['tasks'],sip,ei,query,hist);report['known_actual_cohort_cost_usd']=str(D(report['repair_cost_usd'])+D(sip['cost'])+D(ei['cost']));report['failure_summary_by_arm_model']={m:{a:{'need_file_attempts':sum(x['need_file_count']>0 for x in report['failure_diagnostics'] if x['model']==m and x['arm']==a),'need_file_reference_hit_attempts':sum(x['need_file_reference_path_hits']>0 for x in report['failure_diagnostics'] if x['model']==m and x['arm']==a),'regression_attempts':sum(x['p2p_total'] is not None and x['p2p_pass']<x['p2p_total'] for x in report['failure_diagnostics'] if x['model']==m and x['arm']==a),'resolved_with_incomplete_gold_coverage':sum(x['resolved'] and not x['gold_coverage'] for x in report['failure_diagnostics'] if x['model']==m and x['arm']==a)} for a in ('BM25','RMCSS','GOLD')} for m in ('QWEN','CLAUDE')};report['selection_fidelity']=v22['fidelity_summary'];report['scope_summary']=v22['scope_summary'];report['stage']='COMPLETE';report['status']='EVIDENCE_REPLAY_AND_REGRADE_COMPLETE_DEVELOPMENT_ONLY';report['limits']=['Archived tests regraded, not re-executed. Same pinned parser and original V22/V23 grading gates, not a separate independent test suite. V24 additional marker order is diagnostic only because archived stdout and stderr were concatenated, not a chronological interleaved stream. Extra marker absence/order anomalies are reported explicitly.','No full account invoice, peak memory, TTFT/prefill or decode throughput.','Graph off; ten exposed development cases; no non-inferiority or unrestricted-control claim.','No new selection changes, scope repairs or model calls.']
 except Exception as exc:report['stop']=v.safe_stop(exc)
 report['wall_seconds']=time.monotonic()-st;args.download.mkdir(parents=True,exist_ok=True);p=args.download/f'{NAME}_SAFE_RESULT_{rid}.zip'
 with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',encode(report))
 print(json.dumps(report,indent=2));print('SAFE_RESULT='+str(p)+' SHA256='+hf(p));return 0 if report['status'].startswith('EVIDENCE_REPLAY_AND_REGRADE_COMPLETE') else 24
if __name__=='__main__':sys.exit(main())
