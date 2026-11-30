"""Fixed 60-request development cohort. Dispatch only sealed bytes; offline parse/evaluate. No retries."""
import argparse,json,os,time,uuid,zipfile,urllib.request,urllib.error,decimal,hashlib,sys
from pathlib import Path as P
import run22 as v
from contract import MODEL,PROVIDER,encode,convert
H=P(__file__).resolve().parent;NAME='T11_DJANGO_REPAIR_EXECUTION_V23_20261126';RID='036c0b455326'
V22='cb253837d11467ffed4716f5c90322d921089c6607f0c53f5dbc4788e54720d8';FINAL='f8f3de4bc903971e7ce9806e994088a28fcd6668df89e1ef8a537803b382b663';NON='086a8d2325d81303062cb13b4dc132da7b918d1a4032b6d20cc977b9cffa5cc5'
D=decimal.Decimal; RATES={'QWEN':(D('.3'),D('1')),'CLAUDE':(D('2'),D('10'))}; MAXOUT=16384
need=v.need;pin=v.pin;read=v.read;hf=v.hf;put=v.put
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**k):return None
def ensure(p,b):
 if not p.exists():
  with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 need(p.read_bytes()==b,'ARTIFACT_DRIFT_'+p.name)
def guard(n,model):
 a,b=RATES[model];return (D(n+1024)*a+D(MAXOUT)*b)/D(1000000)
def validate_request(raw,model):
 q=json.loads(raw);need(set(q)=={'model','provider','temperature','max_tokens','usage','messages'},'BODY_KEYS');need(q['temperature']==0 and q['max_tokens']==MAXOUT and q['usage']=={'include':True},'BODY_OPTIONS');need([m['role'] for m in q['messages']]==['system','user'] and all(set(m)=={'role','content'} and isinstance(m['content'],str) for m in q['messages']),'MESSAGES')
 if model=='QWEN':need(q['model']=='qwen/qwen3-coder' and q['provider']=={'order':['deepinfra/turbo'],'allow_fallbacks':False},'QWEN_ROUTE')
 else:need(q['model']==MODEL and q['provider']==PROVIDER,'CLAUDE_ROUTE')
 return q
def common(wp):
 for n in ('V17_SAFE.zip','ROSTER.json','generate.py','provider.json','V21_SAFE.zip'):pin(H/n,v.PINS[n])
 pin(H/'V22_SAFE.zip',V22);r=v.reportzip('V22_SAFE.zip');need(r['status']=='REPAIR_REQUESTS_SEALED_CONTROLS_QUALIFIED_DEVELOPMENT_ONLY' and r['qualified_tasks']==10 and r['nonoracle_requests_sealed']==40 and r['oracle_requests_sealed']==20 and r['final_seal_sha256']==FINAL and r['nonoracle_seal_sha256']==NON,'V22_ADMISSION')
 prior=wp/'audit_results'/'T11_DJANGO_REPAIR_PREFLIGHT_V22_20261126'/RID;pin(prior/'FINAL_SEAL.json',FINAL);pin(prior/'NONORACLE_SEAL.json',NON)
 # Compare entire sealed object, not just a status flag.
 need(read(prior/'FINAL_SEAL.json')=={k:x for k,x in r.items() if k not in ('final_seal_sha256','wall_seconds')},'FINAL_REPORT_DRIFT')
 v17=v.reportzip('V17_SAFE.zip'); roster=read(H/'ROSTER.json')['tasks'];ids=[x['instance_id'] for x in roster];need(len(ids)==len(set(ids))==10 and ids==[x['instance_id'] for x in r['tasks']],'ROSTER')
 a17={t['instance_id']:t for t in v17['tasks']};rr={t['instance_id']:t for t in r['tasks']};ro={t['instance_id']:t for t in roster};evroot=wp/'T11_DJANGO_V17_EVALUATOR_PRIVATE'/'b2e7be9b85d7';pin(evroot/'EVAL_MANIFEST.json',v17['evaluator_manifest_sha256']);meta={x['instance_id']:x for x in read(evroot/'EVAL_MANIFEST.json')};need(set(meta)==set(ids),'EVAL_ROSTER')
 return r,ids,rr,ro,a17,meta,prior,evroot

def inputs(wp,verify_images=True):
 r,ids,rr,ro,a17,meta,prior,evroot=common(wp);oracle=wp/'T11_DJANGO_V22_ORACLE_ONLY'/RID;private=wp/'T11_DJANGO_V22_EVALUATOR_PRIVATE'/RID;root=wp/'audit_results'/NAME/RID
 if verify_images:need(json.loads(v.cmd(v.D+['image','inspect',v.LANE]).stdout)[0]['Id']==v.LANE,'LANE_IMAGE')
 contexts={};entries=[]
 for i in ids:
  t=rr[i];parent=t['parent'];tree=a17[i]['parent']['verified']['tree'];repo=wp/'audit_results'/'T11_DJANGO_BATCH_PREP_V17_20261126'/'parents'/i/'repo';issue=wp/'audit_results'/'T11_DJANGO_REPLICATION_V16_1_20261126'/'e547ed3a78f2'/'inputs'/i/'request.txt';pin(issue,ro[i]['issue_sha256']);need(v.git(repo,'rev-parse','HEAD').decode().strip()==parent and v.git(repo,'rev-parse','HEAD^{tree}').decode().strip()==tree and not v.git(repo,'status','--porcelain').strip() and not v.git(repo,'remote').strip(),'PARENT_DRIFT');need(not (repo/'.git'/'objects'/'info'/'alternates').exists(),'PARENT_ALTERNATES')
  ev=evroot/i
  for n,h in meta[i]['hashes'].items():pin(ev/n,h)
  need(t['status']=='QUALIFIED' and t['oracle_status']=='SEALED' and v.qualified(t['controls']['grades']),'CONTROL_GATE');im=t['controls']['image'];need(im['tag']==meta[i]['image'],'IMAGE_TAG');pin(prior/i/'SCOPE_CARDS.json',t['scope_cards_sha256'])
  for mode in ('PARENT','REFERENCE'):pin(private/i/(mode+'.log'),t['controls']['timings'][mode]['log_sha256'])
  if verify_images:
   a=json.loads(v.cmd(v.D+['image','inspect',im['id']]).stdout)[0];need(a['Id']==im['id'] and a['Os']=='linux' and a['Architecture']=='amd64' and set(im['digests'])<=set(a['RepoDigests']),'IMAGE_DRIFT')
  contexts[i]=(repo,issue,ev,parent,tree,im['id'],t['controls']['grades']['REFERENCE'])
 # All primary requests before diagnostic requests; order fixed, independent of outcomes.
 for arm in ('BM25','RMCSS','GOLD'):
  for i in ids:
   t=rr[i];a=t['oracle_request'] if arm=='GOLD' else t['requests'][arm];base=(oracle if arm=='GOLD' else prior)/i/arm;pin(base/'scope.txt',a['scope_sha256']);scope=v.scope((base/'scope.txt').read_text(encoding='utf8').splitlines());need(len(scope)==a['scope_count'],'SCOPE_COUNT');repo,issue,*_=contexts[i]
   # Reconstruct prompt without using evaluator files; exact source bytes and fixed template.
   import generate as gen
   prompt=gen.build_prompt(issue.read_text(encoding='utf8'),[(p,v.git(repo,'show','HEAD:'+p).decode('utf8')) for p in scope],[])
   qs=[]
   for model in ('QWEN','CLAUDE'):
    p=base/model/'request.json';pin(p,a[model]);q=validate_request(p.read_bytes(),model);need(q['messages']==[{'role':'system','content':gen.SYSTEM_PROMPT},{'role':'user','content':prompt}],'PROMPT_RECONSTRUCTION');n=sum(len(m['content'].encode()) for m in q['messages']);need(n==a['prompt_utf8_bytes'],'PROMPT_BYTES');qs.append(q)
    entries.append({'instance_id':i,'arm':arm,'model':model,'request_sha256':a[model],'scope_sha256':a['scope_sha256'],'scope_count':len(scope),'prompt_bytes':n,'guard_usd':str(guard(n,model))})
   need(convert(qs[0])==qs[1],'MODEL_ONLY_CONVERSION')
 need(len(entries)==60,'REQUEST_COUNT');return root,entries,contexts,prior,oracle

def location(root,e):return root/'attempts'/e['arm']/e['model']/e['instance_id']
def source(prior,oracle,e):return (oracle if e['arm']=='GOLD' else prior)/e['instance_id']/e['arm']
def scan(root,entries):
 rows=[]
 for e in entries:
  d=location(root,e);r=dict(e,state='UNSENT');rows.append(r)
  if not d.exists():continue
  need(d.is_dir() and (d/'LOCK.json').is_file(),'ORPHAN_ATTEMPT');need(read(d/'LOCK.json')==e,'LOCK_DRIFT');r['state']='LOCKED_UNKNOWN_NO_REPLAY'
  tr=d/'TRANSPORT.json';raw=d/'RAW_RESPONSE.bin'
  if not tr.exists():continue
  t=read(tr);need(t['request_sha256']==e['request_sha256'],'TRANSPORT_DRIFT');r['transport']=t;r['state']='ATTEMPTED_NO_REPLAY'
  if t['http'] is None:continue
  pin(raw,t['response_sha256']);
  if t['http']!=200:continue
  try:
   x=json.loads(raw.read_bytes());u=usage(x,e['model']);r.update(usage=u,known_cost_usd=str(u['cost']),served_model=x.get('model'),provider=x.get('provider'),route_verified=route(x,e['model']),price_guard_pass=price_ok(u,e['model']))
  except (ValueError,TypeError,KeyError,RuntimeError,decimal.InvalidOperation):r['usage_invalid']=True
 return rows
def usage(x,model):
 u=x['usage'];need(all(type(u.get(k)) is int and u[k]>=0 for k in ('prompt_tokens','completion_tokens','total_tokens')) and u['total_tokens']==u['prompt_tokens']+u['completion_tokens'],'USAGE');c=D(str(u['cost']));need(c.is_finite() and c>=0,'COST');return {k:u[k] for k in ('prompt_tokens','completion_tokens','total_tokens','cost','prompt_tokens_details','completion_tokens_details','cost_details') if k in u}
def price_ok(u,model):
 a,b=RATES[model];return D(str(u['cost']))<=(D(u['prompt_tokens'])*a+D(u['completion_tokens'])*b)/D(1000000)+D('.000001')
def route(x,model):
 if model=='QWEN':return x.get('model')=='qwen/qwen3-coder' and x.get('provider') in ('DeepInfra','DeepInfra Turbo','deepinfra/turbo')
 return x.get('model') in (MODEL,'anthropic/claude-sonnet-5.5') and x.get('provider') in ('Claude AWS','Claude Platform on AWS','Claude on AWS','claude-on-aws')
def totals(rows):
 known=sum((D(x['known_cost_usd']) for x in rows if 'known_cost_usd' in x),D(0));reserve=sum((D(x['guard_usd']) for x in rows if x['state']!='UNSENT' and 'known_cost_usd' not in x),D(0));remaining=sum((D(x['guard_usd']) for x in rows if x['state']=='UNSENT'),D(0));return known,reserve,remaining

def dispatch_one(d,e,raw,key):
 # Lock is durable before any network access. No redirect, retry or key in argv/logs.
 need(v.sha(raw)==e['request_sha256'],'WIRE_REQUEST_DRIFT');validate_request(raw,e['model']);d.mkdir(parents=True,exist_ok=False);put(d/'LOCK.json',e)
 req=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',data=raw,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST');st=time.monotonic();status=None;body=None;err=None
 try:
  with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=600) as resp:status=resp.status;body=resp.read()
 except urllib.error.HTTPError as exc:status=exc.code;body=exc.read()
 except Exception as exc:err=type(exc).__name__;status=None
 t={'request_sha256':e['request_sha256'],'http':status,'latency_sec':time.monotonic()-st,'error_type':err}
 if body is not None:ensure(d/'RAW_RESPONSE.bin',body);t['response_sha256']=v.sha(body)
 put(d/'TRANSPORT.json',t);return t

def budget_gate(rows,budget):
 need(budget.is_finite() and budget>0 and sum(totals(rows))<=budget,'BUDGET_GUARD');need(not any(x.get('price_guard_pass') is False or x.get('route_verified') is False for x in rows),'PRIOR_PRICE_OR_ROUTE_DRIFT')
def dispatch(root,entries,prior,oracle,budget,expected):
 key=os.environ.pop('OPENROUTER_API_KEY',None);need(bool(key),'KEY_MISSING');rows=scan(root,entries);need(v.sha(encode(rows))==expected,'AUTH_LEDGER_DRIFT');budget_gate(rows,budget);new=0
 for e,row in zip(entries,rows):
  if row['state']!='UNSENT':continue
  budget_gate(rows,budget);p=source(prior,oracle,e)/e['model']/'request.json';pin(p,e['request_sha256']);print('REPAIR_POST='+e['arm']+' '+e['model']+' '+e['instance_id'],flush=True);new+=1;t=dispatch_one(location(root,e),e,p.read_bytes(),key);rows=scan(root,entries);current=next(x for x in rows if all(x[k]==e[k] for k in ('instance_id','arm','model')));print('HTTP='+str(t['http'])+' KNOWN_COST_USD='+str(totals(rows)[0]),flush=True)
  if t['http']!=200 or 'usage' not in current or not current.get('price_guard_pass') or not current.get('route_verified'):return new,'STOP_TRANSPORT_OR_CONTRACT_NO_REPLAY'
  if sum(totals(rows))>budget:return new,'STOP_BUDGET_GUARD_AFTER_RESPONSE'
  time.sleep(2)
 return new,None

def evaluate_one(root,e,row,ctx,prior,oracle):
 d=location(root,e);out=dict(row,repair_status='NOT_DISPATCHED',resolved=False)
 if row['state']=='UNSENT':return out
 if row.get('transport',{}).get('http')!=200:out['repair_status']='OPERATIONAL_FAILURE_NO_REPLAY';return out
 if not row.get('route_verified') or not row.get('price_guard_pass'):out['repair_status']='RESPONSE_CONTRACT_BLOCKED';return out
 try:
  x=read(d/'RAW_RESPONSE.bin');choices=x['choices'];need(len(choices)==1,'CHOICE_COUNT');ch=choices[0];out['finish_reason']=ch.get('finish_reason');reply=ch['message'].get('content')
  if ch.get('finish_reason')!='stop' or not isinstance(reply,str) or not reply.strip():out['repair_status']='NO_VALID_COMPLETION';return out
  repo,issue,ev,parent,tree,im,ref=ctx;src=source(prior,oracle,e);pin(src/'scope.txt',e['scope_sha256']);pin(src/e['model']/'request.json',e['request_sha256']);st=time.monotonic();stub=d/'reply.txt';ensure(stub,reply.encode());cfg=d/'provider.json';q=read(src/e['model']/'request.json');ensure(cfg,encode({'provider':q['provider'],'usage':q['usage']}));parsed=d/'parsed';parsed.mkdir(exist_ok=True)
  if not (parsed/'attempt.json').exists():
   need(not any(parsed.iterdir()),'PARTIAL_PARSE');args=v.docker()+v.mount(H/'generate.py','/h/generate.py')+v.mount(cfg,'/h/provider.json')+v.mount(repo,'/repo')+v.mount(issue,'/input/request.txt')+v.mount(src/'scope.txt','/input/scope.txt')+v.mount(stub,'/stub/reply.txt')+v.mount(parsed,'/output',False)+[v.LANE,'python','/h/generate.py','--repo','/repo','--request','/input/request.txt','--scope','/input/scope.txt','--out','/output','--model',q['model'],'--max-output-tokens','16384','--max-prompt-chars','800000','--instance-id',e['instance_id'],'--extra-body-json','/h/provider.json','--expect-request-sha256',e['request_sha256'],'--stub-response','/stub/reply.txt'];p=v.cmd(args,timeout=300,check=False);ensure(d/'parser.log',p.stdout+b'\n'+p.stderr);put(d/'PARSE_TIMING.json',{'exit':p.returncode,'wall_seconds':time.monotonic()-st})
  a=read(parsed/'attempt.json');m=read(parsed/'manifest.sha256.json');need(set(m)<= {'request.json','raw_text.txt','patch.diff','predictions.jsonl','attempt.json'} and 'attempt.json' in m,'PARSE_MANIFEST');
  for n,h in m.items():pin(parsed/n,h)
  need(a['request_sha256']==e['request_sha256'] and a['parent_sha']==parent and a['posts']==0 and not a['worktree_dirty_ignored'] and a['source']=='STUB_NOT_A_MODEL_RESULT','PARSE_CONTRACT');pin(parsed/'raw_text.txt',v.sha(reply.encode()));out.update(patch_status=a['status'],denied_count=len(a['denied_out_of_scope_edits']),need_file_count=len(a['need_file_requests']),patch_sha256=a['patch_sha256'],parse_timing=read(d/'PARSE_TIMING.json'))
  if a['status']!='PATCH_READY':out['repair_status']=a['status'];return out
  if a['denied_out_of_scope_edits'] or not set(a['files_changed'])<=set(a['scope']):out['repair_status']='SCOPE_DENIAL';return out
  patch=parsed/'patch.diff';pin(patch,a['patch_sha256']);logs=d/'logs';logs.mkdir(exist_ok=True);log=logs/'REPAIR.log';tim=d/'EVAL_TIMING.json'
  if not tim.exists():
   need(not log.exists(),'PARTIAL_EVAL');print('EVALUATE='+e['arm']+' '+e['model']+' '+e['instance_id'],flush=True);st=time.monotonic();args=v.docker()+v.mount(H/'evaluate.sh','/h/evaluate.sh')+v.mount(repo,'/parent')+v.mount(ev/'eval.sh','/eval/eval.sh')+v.mount(patch,'/tmp/patch.diff')+[im,'bash','/h/evaluate.sh',parent,tree];p=v.cmd(args,timeout=1920,check=False);ensure(log,p.stdout+b'\n'+p.stderr);put(tim,{'exit':p.returncode,'wall_seconds':time.monotonic()-st,'log_sha256':hf(log)})
  t=read(tim);pin(log,t['log_sha256']);out['evaluation']=t
  if t['exit']!=0:out['repair_status']='EVAL_INFRA_FAILURE';return out
  p=v.cmd(v.docker()+v.mount(H/'grade23.py','/h/grade23.py')+v.mount(ev/'row.json','/eval/row.json')+v.mount(logs,'/logs')+[v.LANE,'python','/h/grade23.py'],timeout=180,check=False);need(p.returncode==0,'GRADE_EXIT');g=json.loads(p.stdout.decode().splitlines()[-1]);need(g['f2p_total']==ref['f2p_total'] and g['p2p_total']==ref['p2p_total'],'GRADE_DENOMINATOR');out['grade']=g;out['resolved']=g['resolved'];out['repair_status']='RESOLVED' if g['resolved'] else 'UNRESOLVED';return out
 except Exception as exc:out['repair_status']='OFFLINE_REVIEW_REQUIRED';out['stop']=v.safe_stop(exc);return out

def summary(rows):
 out={}
 for model in RATES:
  a={}
  for arm in ('BM25','RMCSS','GOLD'):
   subset=[x for x in rows if x['model']==model and x['arm']==arm];u=[x['usage'] for x in subset if 'usage' in x];a[arm]={'assigned':10,'attempted':sum(x['state']!='UNSENT' for x in subset),'resolved':sum(x.get('resolved',False) for x in subset),'graded':sum('grade' in x for x in subset),'known_cost_usd':str(sum((D(str(x['cost'])) for x in u),D(0))),'usage_receipts':len(u),'input_tokens':sum(x['prompt_tokens'] for x in u),'output_tokens':sum(x['completion_tokens'] for x in u),'total_tokens':sum(x['total_tokens'] for x in u)}
  b,c=a['BM25'],a['RMCSS'];bc,rc=D(b['known_cost_usd']),D(c['known_cost_usd']);sc=D('0.0409252');inc=D('0.08246767')
  paired=[]
  for i in sorted({x['instance_id'] for x in rows}):
   bb=next((x for x in rows if x['instance_id']==i and x['model']==model and x['arm']=='BM25'),None);cc=next((x for x in rows if x['instance_id']==i and x['model']==model and x['arm']=='RMCSS'),None)
   if bb is not None and cc is not None:paired.append({'instance_id':i,'result':'WIN' if cc.get('resolved',False) and not bb.get('resolved',False) else 'LOSS' if bb.get('resolved',False) and not cc.get('resolved',False) else 'TIE','both_behaviorally_graded': 'grade' in bb and 'grade' in cc})
  comp={'paired_assigned_resolution':paired,'wins':sum(x['result']=='WIN' for x in paired),'losses':sum(x['result']=='LOSS' for x in paired),'ties':sum(x['result']=='TIE' for x in paired),'both_graded':sum(x['both_behaviorally_graded'] for x in paired),'cost_comparison_receipts_complete':b['usage_receipts']==c['usage_receipts']==10,'selection_cost_accounting':'Per-model standalone comparison charges shared selection once to each counterfactual; actual cohort pays selection once. SIP-only is a lower bound, new embeddings+SIP excludes old cache acquisition and unresolved charges.'}
  if comp['cost_comparison_receipts_complete']:
   comp.update(repair_cost_saving_pct=float(100*(1-rc/bc)) if bc else None,repair_token_saving_pct=100*(1-c['total_tokens']/b['total_tokens']) if b['total_tokens'] else None,sip_plus_repair_known_usd=str(rc+sc),incremental_selection_plus_repair_known_usd=str(rc+inc),incremental_known_saving_pct=float(100*(1-(rc+inc)/bc)) if bc else None,break_even_selection_cost_usd=str(bc-rc))
  a['comparison']=comp;out[model]=a
 return out

def safe(download,r):
 p=download/f'{NAME}_SAFE_RESULT_{uuid.uuid4().hex[:12]}.zip';download.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',encode(r))
 print(json.dumps(r,indent=2));print('SAFE_RESULT='+str(p)+' SHA256='+hf(p),flush=True)
def main():
 a=argparse.ArgumentParser();a.add_argument('phase',choices=['preflight','dispatch','finish']);a.add_argument('--wp2',type=P,required=True);a.add_argument('--download',type=P,required=True);a.add_argument('--budget');a.add_argument('--expect-ledger');args=a.parse_args();r={'phase':args.phase,'status':'STOP_REVIEW','admission':'DEVELOPMENT_ONLY','confirmatory':False,'assigned_tasks':10,'planned_repair_requests':60,'new_model_posts':0,'new_embedding_posts':0,'new_sip_posts':0,'billing_complete':False,'known_prior_selection_cost_usd':'0.08246767'};st=time.monotonic()
 try:
  if args.phase!='dispatch':need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT_OFFLINE')
  root,entries,contexts,prior,oracle=inputs(args.wp2);root.mkdir(parents=True,exist_ok=True);ensure(root/'PLAN.json',encode(entries));rows=scan(root,entries);r['local_artifacts']=str(root);r['plan_sha256']=hf(root/'PLAN.json');r['ledger_sha256']=v.sha(encode(rows));r['unsent_count']=sum(x['state']=='UNSENT' for x in rows);r['known_cost_usd'],r['unknown_reserve_estimate_usd'],r['unsent_guard_estimate_usd']=map(str,totals(rows));r['guard_total_usd']=str(sum(totals(rows)));r['tasks']=rows
  if args.phase=='preflight':
   r['status']='READY' if r['unsent_count'] else 'NO_UNSENT';print('UNSENT_COUNT='+str(r['unsent_count']));print('LEDGER_SHA256='+r['ledger_sha256']);print('GUARD_TOTAL_USD='+r['guard_total_usd']);ensure(root/('PREFLIGHT_'+r['ledger_sha256']+'.json'),encode({'ledger':r['ledger_sha256'],'unsent_count':r['unsent_count'],'guard_total_usd':r['guard_total_usd']}))
  elif args.phase=='dispatch':
   budget=D(args.budget);r['budget_usd']=str(budget);initial_unsent=r['unsent_count'];n,stop=dispatch(root,entries,prior,oracle,budget,args.expect_ledger);r['new_model_posts']=n;rows=scan(root,entries);r.update(tasks=rows,unsent_count=sum(x['state']=='UNSENT' for x in rows),ledger_sha256=v.sha(encode(rows)),known_cost_usd=str(totals(rows)[0]),status='DISPATCH_COMPLETE' if not stop else 'STOP_REVIEW',stop=stop)
  else:
   results=[evaluate_one(root,e,row,contexts[e['instance_id']],prior,oracle) for e,row in zip(entries,rows)];r['tasks']=results;r['summary']=summary(results);r['status']='REPAIR_BATCH_EVALUATED_DEVELOPMENT_ONLY' if not r['unsent_count'] and not any(x['repair_status'] in ('OFFLINE_REVIEW_REQUIRED','EVAL_INFRA_FAILURE','RESPONSE_CONTRACT_BLOCKED','OPERATIONAL_FAILURE_NO_REPLAY') for x in results) else 'PARTIAL_REPAIR_REVIEW_REQUIRED'
 except Exception as exc:r['stop']=v.safe_stop(exc)
 # Refresh counts even if dispatch threw after a durable lock. Locks are conservative possible POSTs.
 if args.phase=='dispatch' and 'entries' in locals():
  try:
   latest=scan(root,entries);r['tasks']=latest;r['ledger_sha256']=v.sha(encode(latest));r['unsent_count']=sum(x['state']=='UNSENT' for x in latest);r['known_cost_usd'],r['unknown_reserve_estimate_usd'],r['unsent_guard_estimate_usd']=map(str,totals(latest));r['guard_total_usd']=str(sum(totals(latest)))
   if 'initial_unsent' in locals():
    r['new_model_posts_upper_bound']=initial_unsent-r['unsent_count']
    if r['new_model_posts_upper_bound']!=r['new_model_posts']:r['new_model_posts_exact']=False
  except Exception:r['ledger_rescan']='BLOCKED_OR_UNRESOLVED'
 r['wall_seconds']=time.monotonic()-st;safe(args.download,r);return 0 if r['status'] in ('READY','NO_UNSENT','DISPATCH_COMPLETE','REPAIR_BATCH_EVALUATED_DEVELOPMENT_ONLY') else 23
if __name__=='__main__':sys.exit(main())
