"""Finish the 72 missing units; never repeat accepted or unresolved attempts.
Only nine new POSTs can be authorized. Long units remain intact.
"""
import argparse, os, sys, time, uuid, zipfile, urllib.request, math, importlib
from pathlib import Path
import consolidated as c
import resume as r
import batch02 as b
import history_worker as h
HERE=Path(__file__).resolve().parent
NAME='T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124'
AUTH='AUTHORIZE_V4_UP_TO_9_MISSING_UNIT_POSTS'
REV='9782d53e3666059d2a989a8868adccebf465d5f0'
TOKENIZER_URL=f'https://huggingface.co/Qwen/Qwen3-Embedding-8B/resolve/{REV}/tokenizer.json'
TOKEN_LIMIT=32760

def prior_check(a):
    texts,query,groups,deferred,done,pending,exhausted,failed,oldbase=r.preflight(a)
    for n,v in c.load(HERE/'V3_GROUP_PINS.json').items():
        p=oldbase/n;c.require(p.is_file() and c.sha(p)==v,'STOP_V3_GROUP_EVIDENCE_DRIFT')
    summary=oldbase/'sessions'/'V3_e4e951fa5239'/'SUMMARY.json'
    c.require(c.sha(summary)==c.sha(HERE/'V3_SUMMARY_PIN.json'),'STOP_V3_SUMMARY_DRIFT')
    c.require(len(pending)==1 and pending[0].id=='B065_P01_429_R2' and not exhausted,'STOP_V3_PENDING_CHANGED')
    c.require(sum(len(g.keys) for g in done if g.kind!='ISSUE_QUERY')==7662 and any(g.kind=='ISSUE_QUERY' for g in done),'STOP_V3_ACCEPTED_COVERAGE')
    gs=[pending[0]]+[c.Group('LONG_B%03d_I%05d_R1'%(x['batch'],x['index_zero_based']),'CODE',(x['unit_sha256'],),x['batch']) for x in deferred]
    missing=[k for g in gs for k in g.keys]; prior=sorted(texts)[64:1024]+[k for g in done if g.kind!='ISSUE_QUERY' for k in g.keys]
    c.require(len(missing)==72 and len(set(missing))==72 and len(prior)==8622 and len(set(prior))==8622 and not set(missing)&set(prior) and set(missing+prior)==set(texts),'STOP_COVERAGE')
    return texts,query,done,gs,oldbase

def tokenizer(base):
    from tokenizers import Tokenizer
    path=base/'tokenizer.json';receipt=base/'TOKENIZER_RECEIPT.json'
    if not path.exists():
        c.require(not receipt.exists(),'STOP_TOKENIZER_RECEIPT_WITHOUT_FILE')
        c.require(not os.environ.get('OPENROUTER_API_KEY'),'STOP_SECRET_PRESENT_DURING_PUBLIC_DOWNLOAD')
        with urllib.request.urlopen(TOKENIZER_URL,timeout=90) as response:
            raw=response.read(30*1024*1024+1)
        c.require(0<len(raw)<=30*1024*1024,'STOP_TOKENIZER_SIZE')
        tmp=path.with_suffix('.part');tmp.write_bytes(raw);tmp.replace(path)
    digest=c.sha(path)
    if receipt.exists():c.require(c.load(receipt)=={'revision':REV,'sha256':digest,'url':TOKENIZER_URL},'STOP_TOKENIZER_DRIFT')
    else:b.atom_write(receipt,{'revision':REV,'sha256':digest,'url':TOKENIZER_URL})
    t=Tokenizer.from_file(str(path));t.no_truncation();t.no_padding();return t

def counts_for(gs,texts,t):
    return {g.id:len(t.encode(texts[g.keys[0]],add_special_tokens=True).ids) for g in gs if g.id.startswith('LONG_')}

def plan(a):
    texts,query,done,gs,oldbase=prior_check(a);base=a.root/NAME;base.mkdir(exist_ok=True)
    c.require(not (base/'SESSION.lock').exists(),'STOP_V4_LOCK')
    accepted=[];pending=[];blocked=[]
    t=tokenizer(base);counts=counts_for(gs,texts,t)
    for g in gs:
        out=base/'groups'/g.id
        if out.exists():
            if r.is_429(g,out):blocked.append({'id':g.id,'reason':'PRIOR_V4_429_NO_REPLAY'});continue
            try:
                if c.retained(g,out):accepted.append(g);continue
            except (OSError,ValueError,KeyError,RuntimeError,TypeError):
                blocked.append({'id':g.id,'reason':'UNRESOLVED_ATTEMPT_REVIEW_NO_REPLAY'});continue
        if g.id in counts and not 0<counts[g.id]<=TOKEN_LIMIT:
            blocked.append({'id':g.id,'reason':'LOCAL_TOKEN_CONTEXT_LIMIT','tokens':counts[g.id]});continue
        pending.append(g)
    print(f'PREFLIGHT=PASS RETAINED={8622+sum(len(g.keys) for g in accepted)} PENDING_POSTS={len(pending)} BLOCKED={len(blocked)} QUERY=READY',flush=True)
    for g in gs:
        if g.id in counts:print(f'{g.id} BYTES={len(texts[g.keys[0]].encode())} LOCAL_TOKENS={counts[g.id]} LIMIT={TOKEN_LIMIT}',flush=True)
    return texts,query,done,gs,oldbase,base,accepted,pending,blocked,counts

def post_group(g,texts,query,base,counts):
    out=base/'groups'/g.id;original=b.check_response
    def checked(body,n):
        vs,usage=original(body,n)
        if g.id in counts:
            local=counts[g.id]; actual=usage['prompt_tokens']
            ok=actual is not None and actual>=max(1,local-16)
            b.atom_write(out/'LONG_TOKEN_CHECK.json',{'local_tokens':local,'reported_prompt_tokens':actual,'possible_truncation_check_pass':ok,'note':'Heuristic comparison only; provider tokenization/truncation not independently verified.'})
            if not ok:
                b.atom_write(out/'PRIVATE_QUARANTINE_VECTORS.json',{'approved_for_selection':False,'unit_hashes':list(g.keys),'vectors':vs})
                raise RuntimeError('STOP_POSSIBLE_PROVIDER_TRUNCATION')
        return vs,usage
    b.check_response=checked
    try:return c.post(g,texts,query,out)
    finally:b.check_response=original

def execute(a):
    texts,query,done,gs,oldbase,base,accepted,pending,blocked,counts=plan(a)
    if not a.execute:return
    c.require(a.authorized==AUTH and bool(os.environ.get('OPENROUTER_API_KEY','').strip()),'STOP_AUTH_OR_KEY')
    c.require(not any(x['reason']=='UNRESOLVED_ATTEMPT_REVIEW_NO_REPLAY' for x in blocked),'STOP_UNRESOLVED_ATTEMPT_NO_NEW_POSTS')
    # Both old and new locks protect against a concurrent invocation of V2/V3/V4.
    oldlock=oldbase/'SESSION.lock';newlock=base/'SESSION.lock'
    with oldlock.open('x',encoding='utf8') as f:f.write(NAME)
    try:
        with newlock.open('x',encoding='utf8') as f:f.write(NAME)
        sid=uuid.uuid4().hex[:12]; session=base/'sessions'/sid;session.mkdir(parents=True)
        attempts=0;cost=0.;reason=None
        try:
            b.atom_write(session/'PLAN.json',{'groups':[g.__dict__ for g in gs],'token_counts':counts,'max_posts':len(pending),'blocked':blocked,'no_truncation_requested':True,'gold_read':False})
            for g in pending:
                c.require(attempts<9 and cost<c.COST_STOP,'STOP_SESSION_COST_OR_COUNT')
                if attempts:time.sleep(5)
                attempts+=1
                try:cost+=post_group(g,texts,query,base,counts);accepted.append(g)
                except BaseException as exc:
                    if r.is_429(g,base/'groups'/g.id):
                        blocked.append({'id':g.id,'reason':'HTTP_429_NO_REPLAY'});time.sleep(90);continue
                    reason=c.safe_error(exc);break
        except BaseException as exc:reason=c.safe_error(exc)
        finally:
            total=8622+sum(len(g.keys) for g in accepted)
            b.atom_write(session/'SUMMARY.json',{'status':'DENSE_INPUTS_COMPLETE' if total==8694 else 'PARTIAL','new_attempts':attempts,'new_accepted_reported_cost_usd':round(cost,12),'accepted_code_units':total,'missing_code_units':8694-total,'query_accepted':True,'blocked':blocked,'stop_reason':reason,'gold_read':False,'rmcss_status':'NOT_RUN','repair_e2e':'NOT_RUN'})
            b.atom_write(base/'LATEST_SESSION.json',{'session':sid})
            newlock.unlink();print(f'CODE_VECTORS={total}/8694 NEW_ATTEMPTS={attempts} RMCSS=NOT_RUN',flush=True)
    finally:oldlock.unlink()

def verified_import(src,rel,modname,pins):
    p=src/rel;c.require(p.is_file() and c.sha(p)==pins[rel],'STOP_ORIGINAL_SIGNAL_SOURCE_DRIFT')
    mod=importlib.import_module(modname);c.require(Path(mod.__file__).resolve()==p.resolve(),'STOP_WRONG_MODULE_IMPORT');return mod

def dense_signals(a,texts,query,done,gs,oldbase,base,accepted,out):
    import numpy as np
    sys.path.insert(0,str(a.original_src));pins={x['path']:x['sha256'] for x in c.load(HERE/'PRODUCER_SOURCE_PINS.json')['producer_modules']}
    agg=verified_import(a.original_src,'benchmark/signal/swrank_adapter.py','benchmark.signal.swrank_adapter',pins)
    dense=verified_import(a.original_src,'benchmark/issue_grounded/dense.py','benchmark.issue_grounded.dense',pins)
    keys=sorted(texts); idx={k:i for i,k in enumerate(keys)}; mat=np.empty((len(keys),4096),np.float32);seen=set();q=None
    def add(p,is_query=False):
        nonlocal q
        obj=c.load(p);ks=obj['unit_hashes'];vs=np.asarray(obj['vectors'],dtype=np.float32)
        c.require(vs.shape==(len(ks),4096) and np.isfinite(vs).all(),'STOP_MATRIX_SHAPE'); norms=np.linalg.norm(vs.astype(np.float64),axis=1);c.require(bool((norms>0).all()),'STOP_ZERO_NORM_VECTOR')
        if is_query:q=vs[0];return
        c.require(not (set(ks)&seen) and set(ks)<=set(idx),'STOP_DUPLICATE_MATRIX_ROWS');mat[[idx[k] for k in ks]]=(vs.astype(np.float64)/norms[:,None]).astype(np.float32);seen.update(ks)
    for n in range(2,17):
        p=c.old_series.batch_dir(a.root,n) if n!=2 else a.root/'T11_DJ13658_QWEN_EMBED_BATCH002_ALIAS_LOCK_V1_20261123';add(p/'PRIVATE_UNIT_VECTORS.json')
    for g in done:add(oldbase/'groups'/g.id/'PRIVATE_UNIT_VECTORS.json',g.kind=='ISSUE_QUERY')
    for g in accepted:add(base/'groups'/g.id/'PRIVATE_UNIT_VECTORS.json')
    c.require(seen==set(keys) and q is not None,'STOP_INCOMPLETE_DENSE_MATRIX')
    universe,_=b.load_expected_csvs(HERE); file_blobs={x['path']:x['sha256'] for x in universe};blobtexts={x['sha256']:(a.repo/x['path']).read_bytes().decode('utf8') for x in universe};paths=sorted(file_blobs)
    plan_=dense.build_plan(blobtexts);c.require(set(k for ks in plan_.values() for k in ks)==set(keys),'STOP_DENSE_PLAN_COVERAGE')
    ranks=dense.rank_files_full_universe(q,mat,idx,file_blobs,plan_,paths);qnorm=dense._l2(q);rows=[]
    for p in paths:
        ks=plan_[file_blobs[p]];scores=mat[[idx[k] for k in ks]]@qnorm if ks else []
        val=agg.aggregate_file_score([(k,float(v)) for k,v in zip(ks,scores,strict=True)]) if ks else None
        rows.append({'path':p,'dense_rank':ranks[p],'dense_file_score':val,'units':len(ks)})
    rows.sort(key=lambda x:x['dense_rank']); c.require([x['dense_rank'] for x in rows]==list(range(1,802)),'STOP_RANK_COVERAGE')
    b.atom_write(out/'DENSE_RANKS.json',{'status':'COMPLETE_DJANGO_ADAPTED_QUERY_AND_NORMALIZED_MATRIX','model':b.MODEL,'parent':b.PARENT,'query_policy':'EXACT_FROZEN_VERIFIED_ISSUE_TEXT_ADAPTATION','unit_count':8694,'universe':801,'normalization':'L2 float64 then float32, original full-universe ranker; historical realization parity not established','rows':rows,'gold_read':False})
    return rows[0]['path'],pins

def memory_signals(a,base,out,query,rank1,pins):
    histdir=a.root/h.NAME;records=c.load(histdir/'PRIVATE_PARENT_HISTORY.json'); counts=c.load(histdir/'FILE_HISTORY_COUNTS.json')
    c.require(len(records)==12360 and len(counts)==801,'STOP_HISTORY_RECORD_COUNT')
    sys.path.insert(0,str(a.original_src));
    # Record dependency identities; historical BM25 dependency hashes are not yet established.
    ep=verified_import(a.original_src,'benchmark/memory_rescue/episodic.py','benchmark.memory_rescue.episodic',pins)
    deps={}
    for rel in ('benchmark/cheap_baselines/bm25.py','benchmark/cheap_baselines/tokenize.py'):
        deps[rel]=c.sha(a.original_src/rel)
    raw=ep.episode_signals(records,query)
    # Historical commits include non-production paths; original retrieval uses their full text.
    # Only project the resulting file signals onto the frozen candidate universe.
    result={p:v for p,v in raw.items() if p in counts}
    b.atom_write(out/'EPISODIC_SIGNALS.json',{'status':'COMPUTED_ADAPTED_ISSUE_QUERY_DEPENDENCIES_RECORDED_NOT_HISTORICALLY_PINNED','dependency_sha256':deps,'query_sha256':b.REQ_SHA,'signals':result,'nonuniverse_paths_excluded_after_retrieval':len(raw)-len(result),'gold_read':False})
    if rank1:
        co=verified_import(a.original_src,'benchmark/memory_rescue/cochange.py','benchmark.memory_rescue.cochange',pins)
        hist=verified_import(a.original_src,'benchmark/memory_rescue/history.py','benchmark.memory_rescue.history',pins)
        task=hist.TaskHistory.__new__(hist.TaskHistory);task.repo='django';task.parent=b.PARENT;task._universe=frozenset(counts);task.commits={x['sha']:hist.CommitRecord(x['sha'],x['subject'],x['body'],tuple(x['paths'])) for x in records};task.history_change_count=counts
        b.atom_write(out/'COCHANGE_TOP1.json',{'status':'COMPUTED_PARENT_ONLY','dense_rank1_file':rank1,'scores':co.cochange_top1_map(task,rank1),'cochange_sparse':'PENDING_SIP','gold_read':False})

def offline_and_export(a):
    # This phase cannot access the OpenRouter key. Full dense scoring is gated on all units.
    c.require(not os.environ.get('OPENROUTER_API_KEY'),'STOP_KEY_PRESENT_IN_OFFLINE_PHASE')
    texts,query,done,gs,oldbase,base,accepted,pending,blocked,counts=plan(a)
    sid=uuid.uuid4().hex[:12];out=base/'handoffs'/sid;out.mkdir(parents=True);rank1=None;pins={x['path']:x['sha256'] for x in c.load(HERE/'PRODUCER_SOURCE_PINS.json')['producer_modules']}
    total=8622+sum(len(g.keys) for g in accepted);dense_status='BLOCKED_MISSING_VECTORS';memory_status='NOT_RUN'
    if total==8694:
        try:rank1,pins=dense_signals(a,texts,query,done,gs,oldbase,base,accepted,out);dense_status='COMPLETE_DJANGO_ADAPTATION'
        except Exception as e:dense_status=c.safe_error(e)
    try:memory_signals(a,base,out,query,rank1,pins);memory_status='EPISODIC_COMPUTED_COCHANGE_TOP1_'+('COMPUTED' if rank1 else 'PENDING')
    except Exception as e:memory_status=c.safe_error(e)
    summary={'accepted_code_units':total,'required_code_units':8694,'missing_code_units':8694-total,'query_ready':True,'dense_status':dense_status,'memory_status':memory_status,'sip_status':'NOT_RUN','cochange_sparse':'PENDING_SIP','rmcss_status':'NOT_RUN','repair_e2e':'NOT_RUN','gold_read':False,'private_vectors_exported':False,'blocked':blocked}
    b.atom_write(out/'HANDOFF_SUMMARY.json',summary)
    dest=a.download/f'{NAME}_SAFE_RESULT_{sid}.zip'
    with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
        for p in out.glob('*.json'):z.write(p,p.name)
        for g in gs:
            for n in (*c.SAFE,'LONG_TOKEN_CHECK.json'):
                p=base/'groups'/g.id/n
                if p.is_file():z.write(p,f'groups/{g.id}/{n}')
        z.write(base/'TOKENIZER_RECEIPT.json','TOKENIZER_RECEIPT.json')
        latest=base/'LATEST_SESSION.json'
        if latest.is_file():
            session=base/'sessions'/c.load(latest)['session'];z.write(session/'SUMMARY.json','EMBEDDING_SESSION_SUMMARY.json');z.write(session/'PLAN.json','PLAN.json')
    print(f'SAFE_RESULT={dest} SHA256={c.sha(dest)}',flush=True);print(summary,flush=True)
    if total!=8694 or dense_status!='COMPLETE_DJANGO_ADAPTATION':sys.exit(29)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('repo','original-src','root','download'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--execute',action='store_true');p.add_argument('--authorized',default='');p.add_argument('--offline-export',action='store_true');a=p.parse_args()
    try:offline_and_export(a) if a.offline_export else execute(a)
    except Exception as e:print(c.safe_error(e),file=sys.stderr);sys.exit(29)
