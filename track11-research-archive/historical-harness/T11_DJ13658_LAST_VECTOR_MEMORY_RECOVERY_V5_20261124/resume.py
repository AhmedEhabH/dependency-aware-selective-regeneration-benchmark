"""V3 continuation. Original V2 groups/receipts stay in their original locations.
429 is the only deferrable failure; no automatic repeat in the same invocation.
A later explicitly authorized session can make ONE separately named recovery attempt.
"""
import argparse, os, sys, time, uuid, zipfile
from pathlib import Path
from dataclasses import replace
import consolidated as c
import batch02 as b2
import history_worker as h
HERE=Path(__file__).resolve().parent
NAME='T11_DJ13658_CONSOLIDATED_RESUME_V3_20261124'
AUTH='AUTHORIZE_V3_UP_TO_92_POSTS_WITH_429_RECOVERY'
MAX=92; PAUSE=5; COOLDOWN=90

def check_pins(root,base):
    pins=c.load(HERE/'V2_EVIDENCE_PINS.json')
    for n,digest in pins.items():
        p=(root/h.NAME/n) if n=='HISTORY_RECEIPT.json' else base/n
        c.require(p.is_file() and c.sha(p)==digest,'STOP_V2_PIN_DRIFT')
    hist=root/h.NAME; r=c.load(hist/'HISTORY_RECEIPT.json')
    for n,k in [('PRIVATE_PARENT_HISTORY.json','private_history_sha256'),('FILE_HISTORY_COUNTS.json','file_history_counts_sha256')]:
        c.require(c.sha(hist/n)==r[k],'STOP_HISTORY_DATA_DRIFT')
    c.require(r['status']=='FULL_PARENT_HISTORY_READY' and r['parent_commit']==b2.PARENT and r['parent_tree']==b2.TREE and r['ancestor_count']==28960 and r['production_changing_commits']==12360 and not r['repository_shallow'] and not r['gold_read'],'STOP_HISTORY_CONTRACT')

def is_429(g,out):
    if not out.is_dir():return False
    if (out/'SAFE_RECEIPT.json').exists() or (out/'PRIVATE_UNIT_VECTORS.json').exists() or (out/'PRIVATE_QUARANTINE_VECTORS.json').exists():return False
    try:
        a=c.load(out/'ATTEMPT_STARTED.json'); r=c.load(out/'RESPONSE_METADATA.json'); o=c.load(out/'OUTCOME.json'); s=c.load(out/'HTTP_STATUS.json')
        common={'group_id':g.id,'kind':g.kind,'original_batch':g.batch,'unit_hashes':list(g.keys),'unit_list_sha256':c.keyhash(g.keys),'parent_commit':b2.PARENT,'parent_tree':b2.TREE,'model_requested':b2.MODEL,'provider_requested':b2.PROVIDER,'no_retry':True,'no_fallback':True,'gold_read':False}
        return all(a.get(k)==v and r.get(k)==v for k,v in common.items()) and a.get('max_posts')==1 and a.get('status')=='POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY' and r.get('http_status')==429 and s.get('status_code')==429 and o=={'group_id':g.id,'reason':'STOP_HTTP_429','status':'STOPPED'}
    except (OSError,ValueError,KeyError,TypeError):return False

def recover(g):return replace(g,id=g.id+'_429_R2')

def classify(groups,base):
    completed=[]; new=[]; recovery=[]; exhausted=[]; failed=[]
    for g in groups:
        p=base/'groups'/g.id; rg=recover(g); rp=base/'groups'/rg.id
        if is_429(g,p):
            failed.append(g.id)
            if is_429(rg,rp): exhausted.append(g.id);failed.append(rg.id)
            elif c.retained(rg,rp): completed.append(rg)
            else: recovery.append(rg)
        else:
            c.require(not rp.exists(),'STOP_UNEXPECTED_RECOVERY_'+g.id)
            if c.retained(g,p):completed.append(g)
            else:new.append(g)
    return completed,new+recovery,exhausted,failed

def preflight(a):
    c.old_series.legacy(); _,texts,_=b2.reconstruct(a.repo,a.original_src)
    b2.verify_prior_probe(a.root/'T11_DJ13658_QWEN_EMBED_BATCH001_V1_20261123',a.root/'T11_DJ13658_MODEL_ID_DIAGNOSTIC_V1_20261123')
    keys=sorted(texts); c.verify_retained(a.root,keys)
    query=(HERE/'FROZEN_REQUEST.txt').read_bytes().decode('utf8'); c.require(b2.sha(query.encode())==b2.REQ_SHA,'STOP_QUERY_DRIFT')
    groups,deferred=c.build_plan(texts,query)
    normal=[k for g in groups if g.kind=='CODE' for k in g.keys]; dk=[d['unit_sha256'] for d in deferred]
    c.require(len(groups)==122 and len(normal)==7662 and len(dk)==8 and len(set(normal+dk))==7670 and set(normal+dk)==set(keys[1024:]),'STOP_PLAN_COVERAGE')
    c.require(groups[-2].keys==tuple(keys[:64]) and c.keyhash(groups[-2].keys)==b2.OLD_BATCH_SHA,'STOP_RECOVERY_DRIFT')
    for g in groups:
        sizes=[len(x.encode()) for x in c.inputs(g,texts,query)]; c.require(1<=len(sizes)<=64 and max(sizes)<=c.MAX_UNIT and sum(sizes)<=c.MAX_BATCH,'STOP_GROUP_LIMIT')
    for n in range(17,137):c.require(not c.old_series.batch_dir(a.root,n).exists(),'STOP_UNEXPECTED_LEGACY_ATTEMPT')
    base=a.root/c.NAME; c.require(not (base/'SESSION.lock').exists(),'STOP_SESSION_LOCK_PRESENT')
    check_pins(a.root,base)
    completed,pending,exhausted,failed=classify(groups,base)
    c.require(len(pending)<=MAX,'STOP_PENDING_POST_CAP')
    count=960+sum(len(g.keys) for g in completed if g.kind!='ISSUE_QUERY')
    c.require(count>=2877,'STOP_RETAINED_COUNT')
    print(f'PREFLIGHT=PASS RETAINED_CODE_VECTORS={count} NEW_POSTS_MAX={len(pending)} OVERSIZED_DEFERRED=8 EXHAUSTED_429_GROUPS={len(exhausted)} HISTORY=RETAINED_VERIFIED',flush=True)
    return texts,query,groups,deferred,completed,pending,exhausted,failed,base

def execute_groups(pending,texts,query,base,completed):
    cost=0.;attempts=0;fails=[];consecutive=0;reason=None
    for g in pending:
        if attempts>=MAX or cost>=c.COST_STOP:reason='STOP_SESSION_REPORTED_COST_OR_POST_LIMIT';break
        if attempts:
            try:time.sleep(PAUSE)
            except KeyboardInterrupt:reason="STOP_OPERATOR_INTERRUPT";break
        attempts+=1; out=base/'groups'/g.id
        try:
            cost+=c.post(g,texts,query,out);completed.append(g);consecutive=0
        except BaseException as exc:
            if isinstance(exc,KeyboardInterrupt):reason="STOP_OPERATOR_INTERRUPT";break
            if not is_429(g,out):reason=c.safe_error(exc);break
            fails.append(g.id);consecutive+=1
            print(f'{g.id} DEFERRED_HTTP_429_NO_REPLAY',flush=True)
            if consecutive>=2:reason='STOP_TWO_CONSECUTIVE_429';break
            try:time.sleep(COOLDOWN)
            except KeyboardInterrupt:reason="STOP_OPERATOR_INTERRUPT";break
    return cost,attempts,fails,reason

def run(a):
    texts,query,groups,deferred,completed,pending,exhausted,failed,base=preflight(a)
    if not a.execute:return
    c.require(a.authorized==AUTH,'STOP_AUTHORIZATION');c.require(bool(os.environ.get('OPENROUTER_API_KEY','').strip()) or not pending,'STOP_KEY_MISSING')
    lock=base/'SESSION.lock'
    with lock.open('x',encoding='utf8') as f:f.write(str(os.getpid()))
    sid=uuid.uuid4().hex[:12];session=base/'sessions'/('V3_'+sid);session.mkdir();start=time.monotonic();cost=0.;attempts=0;fails=[];reason=None
    try:
        b2.atom_write(session/'PLAN.json',{'logical_groups':[g.__dict__ for g in groups],'pending':[g.__dict__ for g in pending],'deferred':deferred,'rate_limit_policy':'429 defer; 90s cooldown; stop after two consecutive; no same-session retry; one new R2 per logical group only after explicit later authorization','pacing_seconds':PAUSE,'max_new_posts':len(pending)})
        b2.atom_write(session/'SIP_SOURCE_READINESS.json',c.producer_audit(a,base))
        cost,attempts,fails,reason=execute_groups(pending,texts,query,base,completed)
    except BaseException as e:reason=c.safe_error(e)
    finally:
        count=960+sum(len(g.keys) for g in completed if g.kind!='ISSUE_QUERY'); q=any(g.kind=='ISSUE_QUERY' for g in completed)
        done=count==8686 and q
        status='NORMAL_COMPLETE_EIGHT_DEFERRED' if done and reason is None else 'PARTIAL'
        summary={'session':sid,'status':status,'stop_reason':reason,'new_attempts':attempts,'new_accepted_reported_cost_usd':round(cost,12),'elapsed_seconds':round(time.monotonic()-start,3),'accepted_code_units':count,'required_code_units':8694,'missing_code_units':8694-count,'deferred_units':deferred,'prior_429_attempts':failed,'new_429_attempts':fails,'exhausted_429_logical_groups':exhausted,'issue_query_accepted':q,'batch001_recovery_accepted':any(g.kind=='RECOVERY' for g in completed),'history_status':'RETAINED_VERIFIED','sip_status':'NOT_RUN','rmcss_status':'NOT_RUN','repair_e2e':'NOT_RUN','gold_read':False,'private_vectors_exported':False}
        b2.atom_write(session/'SUMMARY.json',summary)
        dest=a.download/f'{NAME}_SAFE_RESULT_{sid}.zip'
        with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
            for n in ('PLAN.json','SIP_SOURCE_READINESS.json','SUMMARY.json'):
                if (session/n).is_file():z.write(session/n,n)
            for g in groups:
                for ident in (g.id,recover(g).id):
                    for n in c.SAFE:
                        p=base/'groups'/ident/n
                        if p.is_file():z.write(p,f'groups/{ident}/{n}')
            for n in range(2,17):
                folder=c.old_series.batch_dir(a.root,n) if n!=2 else a.root/'T11_DJ13658_QWEN_EMBED_BATCH002_ALIAS_LOCK_V1_20261123'
                z.write(folder/'SAFE_RECEIPT.json',f'prior/B{n:03d}_SAFE_RECEIPT.json')
            z.write(a.root/h.NAME/'HISTORY_RECEIPT.json','HISTORY_RECEIPT.json')
        lock.unlink();print(f'SAFE_RESULT={dest} SHA256={c.sha(dest)}',flush=True);print(f'CODE_VECTORS={count}/8694 STATUS={status} NEW_ATTEMPTS={attempts} QUERY={q} RMCSS=NOT_RUN',flush=True)
    if not done or reason:raise RuntimeError('STOP_REVIEW_AGGREGATE_NO_AUTO_REPOST')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('repo','original-src','root','download'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--execute',action='store_true');p.add_argument('--authorized',default='');a=p.parse_args()
    try:run(a)
    except Exception as e:print(c.safe_error(e),file=sys.stderr);sys.exit(29)
