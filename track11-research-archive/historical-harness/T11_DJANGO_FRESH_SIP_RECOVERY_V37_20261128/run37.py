"""Separate recovery lineage; one explicitly authorized replacement of an observed 429, 13 unsent. No retry loops."""
import argparse, json, os, time, uuid, zipfile
from pathlib import Path
from decimal import Decimal
import run36 as m
import telemetry36 as tm
NAME='T11_DJANGO_FRESH_SIP_RECOVERY_V37_20261128'
PIN='f0cc5a7d0b6c2a0de2ce18a638678ce9fcb364b5e3c4d199ba5bc65523041402'
LEDGER='1cd8c4f92b2733a8a6fd51850e43032f864af1be8e5e224be54f13b5b34e5319'
REJECTED='django__django-12308'; AUTH='AUTHORIZE_V37_13_UNSENT_PLUS_ONE_429_REPLACEMENT_USD_0_60'
COOLDOWN=20
need=m.need

def prior():
 r=m.pinned_zip(m.H/'V36_STOP.zip',PIN,'REPORT.json')
 need(r['status']=='SIP_DISPATCH_STOP_REVIEW' and r['ledger_sha256']==LEDGER==m.sha(m.canonical(r['tasks'])) and r['cumulative_attempt_locks']==5 and r['http_200_count']==4 and len(r['unsent'])==13 and r['tasks'][4]['instance_id']==REJECTED and r['tasks'][4]['http']==429 and r['protocol_sha256']==m.PROTOCOL,'V36_CHAIN')
 need(r['known_sip_cost_usd']=='0.0165141' and r['unknown_sip_cost_reserve_estimate_usd']=='0.0281518','V36_COST')
 return r

def rejection(raw):
 b=json.loads(raw);e=b.get('error');need(isinstance(e,dict) and str(e.get('code'))=='429' and not b.get('usage') and not b.get('choices'),'429_BODY_NOT_EXPLICIT_REJECTION')

def verified_copy(s,d,h):
 raw=s.read_bytes();need(m.sha(raw)==h,'ORIGINAL_ARTIFACT_DRIFT')
 if d.exists():need(d.read_bytes()==raw,'COPIED_ARTIFACT_DRIFT')
 else:m.write(d,raw)

def prepare(wp):
 old=prior();rep,root,src=m.inputs(wp);orig=wp/'audit_results'/m.NAME/m.SEAL[:12];out=wp/'audit_results'/NAME/m.SEAL[:12]
 need(not (orig/'SESSION.lock').exists() and not (out/'SESSION.lock').exists(),'SESSION_ACTIVE')
 rows,q,k,r,p=m.scan(root,orig,rep['tasks']);need(rows==old['tasks'] and q==old['unsent'] and k==Decimal(old['known_sip_cost_usd']) and r==Decimal(old['unknown_sip_cost_reserve_estimate_usd']),'V36_LEDGER_DRIFT')
 rejection((orig/REJECTED/'RAW_RESPONSE.bin').read_bytes())
 need(m.hf(orig/'V34_TELEMETRY.json')==old['embedding_telemetry_sha256'],'EMBEDDING_TELEMETRY_DRIFT')
 for x in rows[:4]:
  need(x['http']==200 and x['price_guard_pass'] is True,'ORIGINAL_SUCCESS')
  i=x['instance_id']
  for f,h in [('ATTEMPT_STARTED.json',x['attempt_sha256']),('HTTP_STATUS.json',x['http_receipt_sha256']),('RAW_RESPONSE.bin',x['response_sha256'])]:verified_copy(orig/i/f,out/i/f,h)
 verified_copy(orig/'V34_TELEMETRY.json',out/'V34_TELEMETRY.json',old['embedding_telemetry_sha256'])
 return old,rep,root,src,out

def gate(old,root,out,tasks):
 rows,q,k,r,p=m.scan(root,out,tasks)
 need(all(x.get('http')==200 and x.get('price_guard_pass') is True for x in rows if x['state']!='UNSENT'),'V37_UNRESOLVED_NO_REPLAY')
 need(set(q)<=set(old['unsent'])|{REJECTED},'QUEUE_EXPANSION')
 reserve=Decimal(old['unknown_sip_cost_reserve_estimate_usd']);need(k+r+p+reserve<=m.BUDGET,'CUMULATIVE_BUDGET')
 return rows,q,k,r,p

def ledger(rows):return m.sha(m.canonical(rows))

def emit(a,old,rep,root,out,status,extra):
 rows,q,k,r,p=m.scan(root,out,rep['tasks']);reserve=Decimal(old['unknown_sip_cost_reserve_estimate_usd']);new=[x for x in rows if x['instance_id'] not in {y['instance_id'] for y in old['tasks'][:4]} and x['state']!='UNSENT'];allattempts=old['tasks'][:5]+new
 # Keep successful-only token statistics, but separately include failed/unknown transport timing.
 transports={field:tm.describe([v for x in allattempts if (v:=tm.number((x.get('transport_telemetry') or {}).get(field))) is not None],len(allattempts)) for field in ('response_wall_seconds','http_headers_seconds','body_read_seconds','client_cpu_seconds')}
 obj={'status':status,'admission':'EXPLORATORY_ONLY','confirmatory':False,'human_review':'NOT_PERFORMED','semantic_test_relevance':'NOT_INDEPENDENTLY_VERIFIED','protocol_sha256':m.PROTOCOL,'v35_seal_sha256':m.SEAL,'source_v36_stop_sha256':PIN,'source_v36_ledger_sha256':LEDGER,'local_artifacts':str(out),'graph_mode':'OFF','gold_read':False,'threshold':.2,'frozen_classifier_sha256':m.hf(m.H/'deployment_artifact.json'),'billing_complete':False,'tasks':rows,'original_failed_attempt':old['tasks'][4],'original_successes_reused':4,'original_attempts':5,'new_attempt_locks_cumulative':len(new),'all_attempts_cumulative':len(allattempts),'http_200_count':sum(x.get('http')==200 for x in rows),'unsent':q,'ledger_sha256':ledger(rows),'known_sip_cost_usd':str(k),'new_known_sip_cost_usd':str(k-Decimal(old['known_sip_cost_usd'])),'original_unknown_cost_reserve_usd':str(reserve),'new_unknown_cost_reserve_usd':str(r),'unsent_guard_usd':str(p),'known_plus_reserved_plus_unsent_usd':str(k+r+p+reserve),'budget_usd':str(m.BUDGET),'known_sip_plus_query_cost_usd':str(k+Decimal(rep['query_embedding_cost_usd'])),'known_sip_plus_incremental_embedding_cost_usd':str(k+Decimal(rep['known_incremental_embedding_cost_usd'])),'known_incremental_embedding_tokens':rep['known_incremental_embedding_tokens'],'query_embedding_tokens':rep['query_embedding_tokens'],'resource_summary':tm.aggregate(rows),'all_attempt_transport_summary':transports,'original_paid_stage_wall_seconds':old['stage_wall_seconds'],'original_paid_stage_cpu_seconds':old['stage_cpu_seconds'],'stage_receipts':[m.load(f) for f in sorted(out.glob('STAGE_*.json'))],'embedding_telemetry_sha256':old['embedding_telemetry_sha256'],'embedding_telemetry_summary':old['embedding_telemetry_summary'],'new_embedding_posts':0,'new_repair_posts':0,'new_behavioral_test_runs':0,**extra}
 a.download.mkdir(parents=True,exist_ok=True);f=a.download/f'{NAME}_SAFE_RESULT_{uuid.uuid4().hex[:12]}.zip'
 with zipfile.ZipFile(f,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',m.canonical(obj));z.write(out/'V34_TELEMETRY.json','V34_TELEMETRY.json')
 print(json.dumps(obj,indent=2),flush=True);print(f'SAFE_RESULT={f} SHA256={m.hf(f)}',flush=True);return obj

def run(a):
 start=time.perf_counter();cpu=time.process_time();old,rep,root,src,out=prepare(a.wp2);tasks=rep['tasks'];posted=0;stop=None
 def stage(kind):
  d={'phase':kind,'new_sip_posts':posted,'stage_wall_seconds':time.perf_counter()-start,'stage_cpu_seconds':time.process_time()-cpu,'process_resources':tm.process_resources(),'stop':stop};m.put(out/f'STAGE_{uuid.uuid4().hex}.json',d);return d
 if a.mode=='preflight':
  with m.v6.offline_guard():m.v6.source_modules(src);rows,q,k,r,p=gate(old,root,out,tasks)
  emit(a,old,rep,root,out,'V37_READY_NOT_AUTHORIZED',stage('preflight'));print('UNSENT_COUNT='+str(len(q)));print('LEDGER_SHA256='+ledger(rows));return 0
 if a.mode=='paid':
  key=os.environ.get('OPENROUTER_API_KEY','');need(a.auth==AUTH and key.strip(),'AUTH_KEY');lock=out/'SESSION.lock';m.write(lock,b'ACTIVE')
  try:
   rows,q,k,r,p=gate(old,root,out,tasks);need(ledger(rows)==a.ledger,'LEDGER_DRIFT')
   for i in q:
    # A fixed cooldown before every dispatch, including the replacement. No retry of a V37 lock.
    time.sleep(COOLDOWN);rows,q2,k,r,p=gate(old,root,out,tasks);need(i in q2,'NO_REPLAY');print('SIP_POST='+i,flush=True);posted+=1;m.dispatch(root/i/'SIP_REQUEST.json',out/i,i,key)
  except Exception as e:stop=str(e) if str(e).startswith('STOP_') else type(e).__name__
  finally:lock.unlink()
  emit(a,old,rep,root,out,'V37_DISPATCH_STOP_REVIEW' if stop else 'V37_DISPATCH_FINISHED',stage('paid'));return 23 if stop else 0
 with m.v6.offline_guard():
  rows,q,k,r,p=m.scan(root,out,tasks);mods=m.v6.source_modules(src);model=m.v6.load_model(m.H/'deployment_artifact.json');results=[]
  for t,row in zip(tasks,rows):
   try:need(row.get('http')==200 and row.get('price_guard_pass') is True,'NO_ACCEPTED_RESPONSE');results.append(m.score_task(root,out,t,mods,model))
   except Exception as e:results.append({'instance_id':t['instance_id'],'status':'NOT_SELECTED_OPERATIONAL','stop':str(e) if str(e).startswith('STOP_') else type(e).__name__})
  n=sum(x['status']=='SELECTED' for x in results);emit(a,old,rep,root,out,'FRESH_SIP_RMCSS_COMPLETE_EXPLORATORY_ONLY' if n==18 else 'SIP_RMCSS_PARTIAL_REVIEW',{**stage('finalize'),'scored_tasks':n,'assigned_tasks':18,'selections':results});return 0 if n==18 else 23
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--mode',choices=['preflight','paid','finalize'],required=True);p.add_argument('--wp2',type=Path,required=True);p.add_argument('--download',type=Path,required=True);p.add_argument('--auth',default='');p.add_argument('--ledger',default='');a=p.parse_args()
 try:raise SystemExit(run(a))
 except Exception as e:print(str(e) if str(e).startswith('STOP_') else 'STOP_'+type(e).__name__,flush=True);raise SystemExit(23)
