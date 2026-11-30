"""Single authorized session: unchanged code units, one attempt per group, durable resume.
No repair/SIP model call, no evaluator, no reference answer input. Deferred units are NOT imputed.
"""
import argparse, hashlib, json, math, os, subprocess, sys, time, uuid, zipfile
from pathlib import Path
from dataclasses import dataclass
import batch02 as b2
import series as old_series
HERE=Path(__file__).resolve().parent
MAX_UNIT=32768; MAX_BATCH=120000; MAX_POSTS=122; COST_STOP=0.05
NAME='T11_DJ13658_CONSOLIDATED_V2_20261124'
SAFE=('ATTEMPT_STARTED.json','HTTP_STATUS.json','RESPONSE_METADATA.json','VECTOR_VALIDATION.json','SAFE_RECEIPT.json','OUTCOME.json')
@dataclass(frozen=True)
class Group:
    id:str
    kind:str
    keys:tuple[str,...]
    batch:int|None

def load(p): return json.loads(p.read_text('utf8'))
def sha(p): return b2.sha(p.read_bytes())
def require(condition,reason):
    if not condition: raise RuntimeError(reason)
def keyhash(keys):return b2.sha(('\n'.join(keys)+'\n').encode('ascii'))
def build_plan(texts,query):
    keys=sorted(texts);groups=[];deferred=[]
    for batch in range(17,137):
        subset=keys[(batch-1)*64:batch*64]; current=[]; total=0; part=1
        for idx,k in enumerate(subset,(batch-1)*64):
            n=len(texts[k].encode('utf8'))
            if n>MAX_UNIT:
                deferred.append({'batch':batch,'index_zero_based':idx,'unit_sha256':k,'utf8_bytes':n,'reason':'LOCAL_UNIT_BYTE_LIMIT','status':'DEFERRED_NOT_ATTEMPTED'}); continue
            if total+n>MAX_BATCH:
                groups.append(Group(f'B{batch:03d}_P{part:02d}','CODE',tuple(current),batch));current=[];total=0;part+=1
            current.append(k);total+=n
        if current:groups.append(Group(f'B{batch:03d}_P{part:02d}','CODE',tuple(current),batch))
    # Explicit new recovery attempt, never overwrite old attempt directory.
    groups.append(Group('B001_RECOVERY_R2','RECOVERY',tuple(keys[:64]),1))
    qhash=b2.sha(query.encode('utf8')); groups.append(Group('ISSUE_QUERY_R1','ISSUE_QUERY',(qhash,),None))
    return groups,deferred

def inputs(g,texts,query):return [query] if g.kind=='ISSUE_QUERY' else [texts[k] for k in g.keys]

def verify_retained(root,keys):
    pins=load(HERE/'PRIOR_RECEIPT_PINS.json')
    for n in range(2,17):
        old_series.validate_retained(n,root,expected_sha=pins[str(n)]['vectors_sha256'],keys=keys,b2=b2)
        folder=old_series.batch_dir(root,n) if n!=2 else root/'T11_DJ13658_QWEN_EMBED_BATCH002_ALIAS_LOCK_V1_20261123'
        require(sha(folder/'SAFE_RECEIPT.json')==pins[str(n)]['receipt_sha256'],f'STOP_PRIOR_RECEIPT{n:03d}_DRIFT')
        matrix=load(folder/'PRIVATE_UNIT_VECTORS.json')
        require(matrix['unit_hashes']==keys[(n-1)*64:n*64],f'STOP_PRIOR_UNIT{n:03d}_ORDER')
        require(len(matrix['vectors'])==64 and all(len(v)==4096 and all(type(x) in (float,int) and math.isfinite(x) for x in v) for v in matrix['vectors']),f'STOP_PRIOR_VECTOR{n:03d}_SHAPE')

def retained(g,out):
    if not out.exists():return False
    rpath=out/'SAFE_RECEIPT.json'; vpath=out/'PRIVATE_UNIT_VECTORS.json'
    require(rpath.is_file() and vpath.is_file() and (out/'ATTEMPT_STARTED.json').is_file() and (out/'OUTCOME.json').is_file(),'STOP_UNRESOLVED_ATTEMPT_'+g.id)
    r=load(rpath); v=load(vpath)
    require(r['group_id']==g.id and r['kind']==g.kind and r['unit_hashes']==list(g.keys) and r['unit_list_sha256']==keyhash(g.keys) and r['parent_commit']==b2.PARENT and r['parent_tree']==b2.TREE and r['model_requested']==b2.MODEL and r['reported_model'] in (b2.MODEL,b2.PROVIDER_ALIAS) and r['provider_requested']==b2.PROVIDER and r['model_posts']==1 and r['gold_read'] is False and r['no_retry'] is True and r['no_fallback'] is True and r['vectors_file_sha256']==sha(vpath) and r['usage']['dim']==4096 and r['usage']['returned_vectors']==len(g.keys) and v['unit_hashes']==list(g.keys) and load(out/'OUTCOME.json')['status']=='ACCEPTED','STOP_RETAINED_GROUP_DRIFT_'+g.id)
    require(len(v['vectors'])==len(g.keys) and all(len(x)==4096 and all(type(y) in (float,int) and math.isfinite(y) for y in x) for x in v['vectors']),'STOP_RETAINED_VECTOR_SHAPE_'+g.id)
    return True

def preflight(a):
    old_series.legacy(); _,texts,_=b2.reconstruct(a.repo,a.original_src)
    b2.verify_prior_probe(a.root/'T11_DJ13658_QWEN_EMBED_BATCH001_V1_20261123',a.root/'T11_DJ13658_MODEL_ID_DIAGNOSTIC_V1_20261123')
    keys=sorted(texts); verify_retained(a.root,keys)
    query=(HERE/'FROZEN_REQUEST.txt').read_bytes().decode('utf8'); require(b2.sha(query.encode('utf8'))==b2.REQ_SHA,'STOP_QUERY_DRIFT')
    groups,deferred=build_plan(texts,query)
    normal=[k for g in groups if g.kind=='CODE' for k in g.keys]; dk=[x['unit_sha256'] for x in deferred]
    require(len(groups)==122 and len(normal)==7662 and len(dk)==8 and len(set(normal+dk))==7670 and set(normal+dk)==set(keys[1024:]),'STOP_PLAN_COVERAGE')
    require(groups[-2].keys==tuple(keys[:64]) and keyhash(groups[-2].keys)==b2.OLD_BATCH_SHA,'STOP_RECOVERY_INPUT_DRIFT')
    for g in groups:
        inp=inputs(g,texts,query); sizes=[len(x.encode('utf8')) for x in inp]
        require(1<=len(inp)<=64 and max(sizes)<=MAX_UNIT and sum(sizes)<=MAX_BATCH,'STOP_GROUP_INPUT_LIMIT_'+g.id)
    for n in range(17,137):require(not old_series.batch_dir(a.root,n).exists(),'STOP_UNEXPECTED_LEGACY_ATTEMPT_'+str(n))
    base=a.root/NAME; completed=[];pending=[]
    for g in groups:
        (completed if retained(g,base/'groups'/g.id) else pending).append(g)
    print(f'PREFLIGHT=PASS PRIOR_VECTORS=960 NORMAL_GROUPS=120 DEFERRED_UNITS=8 RECOVERY001=1 QUERY=1 PENDING_POSTS={len(pending)}',flush=True)
    return texts,query,groups,deferred,completed,pending,base

def post(g,texts,query,out):
    secret=os.environ.get('OPENROUTER_API_KEY','').strip();require(bool(secret),'STOP_KEY_MISSING')
    out.mkdir(parents=True,exist_ok=False)
    meta={'group_id':g.id,'kind':g.kind,'original_batch':g.batch,'unit_hashes':list(g.keys),'unit_list_sha256':keyhash(g.keys),'parent_commit':b2.PARENT,'parent_tree':b2.TREE,'model_requested':b2.MODEL,'provider_requested':b2.PROVIDER,'no_retry':True,'no_fallback':True,'gold_read':False}
    b2.atom_write(out/'ATTEMPT_STARTED.json',{**meta,'status':'POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY','max_posts':1})
    print(g.id+' ATTEMPT_STARTED=1',flush=True)
    t=time.monotonic()
    try:
        status,body=b2.safe_transport({'api_key':secret,'model':b2.MODEL,'input':inputs(g,texts,query),'encoding_format':'float','provider':{'order':[b2.PROVIDER],'allow_fallbacks':False}})
        b2.atom_write(out/'HTTP_STATUS.json',{'status_code':status});identity,reported=b2.alias_status(body)
        # Only the two approved identity strings may appear in exported metadata.
        # An unexpected response field could echo a credential.
        if identity not in ('CANONICAL_EXACT','PINNED_PROVIDER_ALIAS'): reported='REDACTED_UNAPPROVED_IDENTITY'
        b2.atom_write(out/'RESPONSE_METADATA.json',{**meta,'http_status':status,'reported_model':reported,'response_model_id_status':identity,'provider_execution_independently_verified':False})
        require(status==200,'STOP_HTTP_'+str(status))
        vectors,usage=b2.check_response(body,len(g.keys)); b2.atom_write(out/'VECTOR_VALIDATION.json',{'usage':usage,'response_model_id_status':identity})
        if identity not in ('CANONICAL_EXACT','PINNED_PROVIDER_ALIAS') or usage['reported_cost_usd'] is None:
            b2.atom_write(out/'PRIVATE_QUARANTINE_VECTORS.json',{**meta,'vectors':vectors,'approved_for_selection':False});raise RuntimeError('STOP_IDENTITY_OR_COST_QUARANTINED')
        b2.atom_write(out/'PRIVATE_UNIT_VECTORS.json',{**meta,'vectors':vectors,'reported_model':reported,'usage':usage})
        receipt={**meta,'model_posts':1,'reported_model':reported,'response_model_id_status':identity,'usage':usage,'vectors_file_sha256':sha(out/'PRIVATE_UNIT_VECTORS.json'),'elapsed_seconds':round(time.monotonic()-t,3),'query_policy':'EXACT_FROZEN_VERIFIED_ISSUE_TEXT_ADAPTATION' if g.kind=='ISSUE_QUERY' else None}
        b2.atom_write(out/'SAFE_RECEIPT.json',receipt);b2.atom_write(out/'OUTCOME.json',{'status':'ACCEPTED','group_id':g.id})
        print(f'{g.id} PASS VECTORS={len(g.keys)} TOKENS={usage["prompt_tokens"]} COST={usage["reported_cost_usd"]}',flush=True)
        return usage['reported_cost_usd']
    except BaseException as exc:
        if not (out/'OUTCOME.json').exists():b2.atom_write(out/'OUTCOME.json',{'status':'STOPPED','group_id':g.id,'reason':safe_error(exc)})
        raise RuntimeError('STOP_GROUP_FAILED_'+g.id) from None

def safe_error(e):
    s=str(e);return s if s.startswith('STOP_') and len(s)<100 and all(c.isalnum() or c in '_-' for c in s) else 'STOP_REDACTED_RUNTIME_ERROR'

def producer_audit(a,base):
    records=load(HERE/'PRODUCER_SOURCE_PINS.json')['producer_modules'];out=[]
    for r in records:
        p=a.original_src/r['path']; actual=sha(p) if p.is_file() else None
        out.append({'path':r['path'],'sha256':actual,'matches_export':actual==r['sha256'],'categories':r['categories']})
    return {'source_modules':out,'matches':sum(x['matches_export'] for x in out),'total':len(out),'sip_status':'SOURCE_CONTRACT_INVENTORIED_ACTUAL_HISTORICAL_SIP_PROMPT_AND_ROUTE_PENDING','no_sip_posts':True,'no_bm25_substitution':True}

def run(a):
    texts,query,groups,deferred,completed,pending,base=preflight(a)
    if not a.execute:return
    require(a.authorized=='AUTHORIZE_UP_TO_122_POSTS_INCLUDING_BATCH001_RECOVERY','STOP_AUTHORIZATION_MISSING')
    require(bool(os.environ.get('OPENROUTER_API_KEY','').strip()) or not pending,'STOP_KEY_MISSING')
    base.mkdir(parents=True,exist_ok=True); sessions=base/'sessions';sessions.mkdir(exist_ok=True)
    # Exclusive lock prevents concurrent paid runs. Never auto-break after a crash.
    lock=base/'SESSION.lock'
    with lock.open('x',encoding='utf8') as f:f.write(str(os.getpid()))
    sid=uuid.uuid4().hex[:12]; session=sessions/sid;session.mkdir();started=time.monotonic(); cost=0.;status='PASS';reason=None;attempts=0;history=None; history_exit=None
    try:
        b2.atom_write(session/'PLAN.json',{'groups':[{'id':g.id,'kind':g.kind,'batch':g.batch,'keys':list(g.keys)} for g in groups],'deferred':deferred,'prior_accepted':960,'pending_posts':len(pending),'reported_spend_stop_usd':COST_STOP,'old_batch001_not_overwritten':True})
        b2.atom_write(session/'SIP_SOURCE_READINESS.json',producer_audit(a,base))
        if a.prepare_history:
            env=os.environ.copy();env.pop('OPENROUTER_API_KEY',None);env['GIT_TERMINAL_PROMPT']='0';env['GIT_NO_REPLACE_OBJECTS']='1'
            log=(session/'PRIVATE_HISTORY_WORKER.log').open('w',encoding='utf8')
            history=subprocess.Popen([sys.executable,'-B',str(HERE/'history_worker.py'),'--root',str(a.root),'--original-src',str(a.original_src)],env=env,stdout=log,stderr=log);log.close()
        for g in pending:
            require(attempts<MAX_POSTS and cost<COST_STOP,'STOP_SESSION_REPORTED_COST_OR_POST_LIMIT')
            attempts+=1; cost+=post(g,texts,query,base/'groups'/g.id);completed.append(g)
    except BaseException as e:status='STOPPED';reason=safe_error(e);print(reason,flush=True)
    finally:
        # Wait for the independent zero-API worker; do not leave a background task.
        if history is not None:
            print('WAITING_FOR_LOCAL_PARENT_HISTORY_WORKER',flush=True)
            try:history_exit=history.wait()
            except KeyboardInterrupt:history.terminate();history_exit=history.wait()
        hist=a.root/'T11_DJ13658_PARENT_HISTORY_V2_20261124'/'HISTORY_RECEIPT.json'
        count=960+sum(len(g.keys) for g in completed if g.kind!='ISSUE_QUERY')
        summary={'session':sid,'status':status,'stop_reason':reason,'new_attempts':attempts,'new_accepted_reported_cost_usd':round(cost,12),'elapsed_seconds':round(time.monotonic()-started,3),'accepted_code_units':count,'required_code_units':8694,'missing_code_units':8694-count,'deferred_units':deferred,'batch001_recovery_accepted':any(g.kind=='RECOVERY' for g in completed),'issue_query_accepted':any(g.kind=='ISSUE_QUERY' for g in completed),'issue_query_policy':'EXACT_FROZEN_VERIFIED_ISSUE_TEXT_ADAPTATION','history_receipt_present':hist.is_file(),'history_worker_exit':history_exit,'history_status':('RECEIPT_AVAILABLE_REVIEW' if hist.is_file() else 'NOT_READY'), 'phase_status':('NORMAL_AND_RECOVERY_COMPLETE_EIGHT_DEFERRED' if count==8686 and any(g.kind=='ISSUE_QUERY' for g in completed) else 'PARTIAL'),'sip_status':'NOT_RUN_SOURCE_READINESS_ONLY','rmcss_status':'NOT_RUN','repair_e2e':'NOT_RUN','gold_read':False,'private_vectors_exported':False}
        b2.atom_write(session/'SUMMARY.json',summary)
        dest=a.download/f'{NAME}_SAFE_RESULT_{sid}.zip'
        with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
            for n in ('PLAN.json','SIP_SOURCE_READINESS.json','SUMMARY.json'):z.write(session/n,n)
            for g in groups:
                for n in SAFE:
                    p=base/'groups'/g.id/n
                    if p.is_file():z.write(p,f'groups/{g.id}/{n}')
            for n in range(2,17):
                folder=old_series.batch_dir(a.root,n) if n!=2 else a.root/'T11_DJ13658_QWEN_EMBED_BATCH002_ALIAS_LOCK_V1_20261123'
                z.write(folder/'SAFE_RECEIPT.json',f'prior/B{n:03d}_SAFE_RECEIPT.json')
            if hist.is_file():z.write(hist,'HISTORY_RECEIPT.json')
        lock.unlink();print(f'SAFE_RESULT={dest} SHA256={sha(dest)}',flush=True);print(f'CODE_VECTORS={count}/8694 STATUS={status} NEW_ATTEMPTS={attempts} RMCSS=NOT_RUN',flush=True)
    if status!='PASS':raise RuntimeError('STOP_REVIEW_AGGREGATED_RESULT_NO_AUTO_RETRY')

def main():
    p=argparse.ArgumentParser()
    for n in ('repo','original-src','root','download'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--execute',action='store_true');p.add_argument('--authorized',default='');p.add_argument('--prepare-history',action='store_true');a=p.parse_args();run(a)
if __name__=='__main__':
    try:main()
    except Exception as e:print(safe_error(e),file=sys.stderr);sys.exit(29)
