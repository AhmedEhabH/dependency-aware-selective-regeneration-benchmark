"""One explicitly authorized singleton recovery; original scoring functions, safe diagnostics."""
import argparse, contextlib, os, sys, uuid, zipfile, re, traceback, socket
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch
import finish as f
import consolidated as c
import resume as r
import batch02 as b
HERE=Path(__file__).resolve().parent
NAME='T11_DJ13658_LAST_VECTOR_MEMORY_RECOVERY_V5_20261124'
AUTH='AUTHORIZE_V5_ONE_LAST_VECTOR_POST'
OLD='LONG_B132_I08424_R1'; NEW='LONG_B132_I08424_R2'
KEY='f84f110b8f9e36df4edff53ebadeaf4d25d0e4436de79103fe187aaae0db6625'

def diag(exc):
    # Never export raw messages, local variable values, source lines or full paths.
    clean=lambda s: s if isinstance(s,str) and re.fullmatch(r'[A-Za-z0-9_.-]{1,100}',s) else 'REDACTED'
    info={'error_type':clean(type(exc).__name__),'safe_stop':c.safe_error(exc),'frames':[{'file':clean(Path(x.filename).name),'line':x.lineno,'function':clean(x.name)} for x in traceback.extract_tb(exc.__traceback__)]}
    if isinstance(exc,ModuleNotFoundError):info['missing_module']=clean(exc.name)
    return info

def classify(a):
    texts,query,done,gs,oldbase=f.prior_check(a)
    v4=a.root/f.NAME; base=a.root/NAME
    for p in (oldbase,v4,base):c.require(not (p/'SESSION.lock').exists(),'STOP_EXISTING_LOCK')
    for n,d in c.load(HERE/'V4_EVIDENCE_PINS.json').items():
        p=v4/n;c.require(p.is_file() and c.sha(p)==d,'STOP_V4_EVIDENCE_DRIFT')
    for a1,n in [('SUMMARY.json','EMBEDDING_SESSION_SUMMARY.json'),('PLAN.json','PLAN.json')]:
        # Actual embedding session id is in LATEST_SESSION, not the handoff id.
        sid=c.load(v4/'LATEST_SESSION.json')['session'];c.require(bool(re.fullmatch('[0-9a-f]{12}',sid)),'STOP_V4_SESSION_ID')
        p=v4/'sessions'/sid/a1;c.require(p.is_file() and c.sha(p)==c.sha(HERE/('V4_'+n)),'STOP_V4_SESSION_DRIFT')
    c.require(c.sha(v4/'tokenizer.json')==c.load(v4/'TOKENIZER_RECEIPT.json')['sha256'],'STOP_TOKENIZER_DRIFT')
    accepted=[]; target=None
    for g in gs:
        p=v4/'groups'/g.id
        if g.id==OLD:
            c.require(g.keys==(KEY,) and g.batch==132 and r.is_429(g,p),'STOP_LAST_UNIT_NOT_CONFIRMED_429');target=replace(g,id=NEW)
        else:
            c.require(c.retained(g,p),'STOP_V4_ACCEPTED_MISSING');accepted.append(g)
    c.require(target is not None and len(accepted)==8 and sum(len(g.keys) for g in accepted)==71,'STOP_V4_COVERAGE')
    t=f.tokenizer(v4); count=f.counts_for([target],texts,t)[NEW]
    c.require(count==6842 and len(texts[KEY].encode())==34800 and b.sha(texts[KEY].encode())==KEY,'STOP_LAST_INPUT_DRIFT')
    dest=base/'groups'/NEW; blocked=False; recovered=False
    if dest.exists():
        try:recovered=c.retained(target,dest)
        except Exception:blocked=True
        if not recovered:blocked=True
    return texts,query,done,oldbase,v4,base,accepted,target,count,recovered,blocked

@contextlib.contextmanager
def locks(*roots):
    acquired=[]
    try:
        for root in roots:
            root.mkdir(parents=True,exist_ok=True); p=root/'SESSION.lock'
            with p.open('x',encoding='utf8') as out:out.write(NAME)
            acquired.append(p)
        yield
    finally:
        for p in reversed(acquired):p.unlink()

def paid(a):
    texts,query,done,oldbase,v4,base,accepted,target,count,recovered,blocked=classify(a)
    c.require(a.authorized==AUTH and bool(os.environ.get('OPENROUTER_API_KEY','').strip()),'STOP_AUTH_OR_KEY')
    c.require(not recovered and not blocked,'STOP_NO_NEW_POST_ALLOWED')
    with locks(oldbase,v4,base):
        c.require(not (base/'groups'/NEW).exists(),'STOP_R2_ALREADY_STARTED')
        f.post_group(target,texts,query,base,{NEW:count})

def no_net(*args,**kwargs):raise RuntimeError('STOP_NETWORK_IN_OFFLINE_PHASE')

def offline(a,pre=False):
    c.require(not os.environ.get('OPENROUTER_API_KEY'),'STOP_KEY_PRESENT_OFFLINE')
    texts,query,done,oldbase,v4,base,accepted,target,count,recovered,blocked=classify(a)
    base.mkdir(parents=True,exist_ok=True); sid=uuid.uuid4().hex[:12];out=base/'handoffs'/sid;out.mkdir(parents=True)
    pins={x['path']:x['sha256'] for x in c.load(HERE/'PRODUCER_SOURCE_PINS.json')['producer_modules']}
    errors={}; rank1=None; dense='BLOCKED_MISSING_VECTOR'; memory='NOT_RUN'; co='PENDING_DENSE'
    total=8693+int(recovered)
    # Original function remains unchanged except path resolution in copied adapter below.
    with patch.object(socket.socket,'connect',no_net),patch.object(socket.socket,'connect_ex',no_net),patch.object(socket,'create_connection',no_net):
        if recovered:
            try:rank1,pins=dense_mixed(a,texts,query,done,[],oldbase,v4,accepted+[target],out,base);dense='COMPLETE_DJANGO_ADAPTATION'
            except Exception as e:errors['dense']=diag(e);dense='ERROR'
        else:
            try:
                sys.path.insert(0,str(a.original_src));f.verified_import(a.original_src,'benchmark/signal/swrank_adapter.py','benchmark.signal.swrank_adapter',pins);f.verified_import(a.original_src,'benchmark/issue_grounded/dense.py','benchmark.issue_grounded.dense',pins)
            except Exception as e:errors['dense_import']=diag(e)
        try:
            f.memory_signals(a,v4,out,query,None,pins);memory='EPISODIC_COMPUTED'
        except Exception as e:errors['episodic']=diag(e);memory='ERROR'
        if rank1:
            try:cochange_only(a,rank1,pins,out);co='COMPUTED_PARENT_ONLY'
            except Exception as e:errors['cochange_top1']=diag(e);co='ERROR'
    summary={'accepted_code_units':total,'required_code_units':8694,'missing_code_units':8694-total,'pending_new_posts':int(not recovered and not blocked),'r2_blocked':blocked,'dense_status':dense,'memory_status':memory,'cochange_top1':co,'sip_status':'NOT_RUN','cochange_sparse':'PENDING_SIP','rmcss_status':'NOT_RUN','repair_e2e':'NOT_RUN','gold_read':False,'private_vectors_exported':False,'query_ready':True,'new_post_limit':1,'phase':'PREFLIGHT' if pre else 'FINAL'}
    b.atom_write(out/'HANDOFF_SUMMARY.json',summary);b.atom_write(out/'DIAGNOSTICS.json',errors)
    dest=a.download/f'{NAME}_SAFE_RESULT_{sid}.zip'
    with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
        for p in out.glob('*.json'):z.write(p,p.name)
        for folder,ident in ((v4,OLD),(base,NEW)):
            for n in (*c.SAFE,'LONG_TOKEN_CHECK.json'):
                p=folder/'groups'/ident/n
                if p.is_file():z.write(p,f'groups/{ident}/{n}')
    print('SAFE_RESULT='+str(dest)+' SHA256='+c.sha(dest),flush=True);print(summary,flush=True);print(errors,flush=True)
    # Machine-readable exit: 10 authorizable, 0 complete, 29 blocked/partial.
    if pre:
        if not os.environ.get('T11_V5_PYDANTIC_TRIED') and any(x.get('missing_module') in ('pydantic','pydantic_core') for x in errors.values()):return 11
        return 10 if summary['pending_new_posts'] else (0 if dense.startswith('COMPLETE') and memory=='EPISODIC_COMPUTED' and co=='COMPUTED_PARENT_ONLY' else 29)
    return 0 if dense.startswith('COMPLETE') and memory=='EPISODIC_COMPUTED' and co=='COMPUTED_PARENT_ONLY' else 29

def cochange_only(a,rank1,pins,out):
    import history_worker as h
    histdir=a.root/h.NAME;records=c.load(histdir/'PRIVATE_PARENT_HISTORY.json');counts=c.load(histdir/'FILE_HISTORY_COUNTS.json')
    c.require(len(records)==12360 and len(counts)==801,'STOP_HISTORY_RECORD_COUNT')
    sys.path.insert(0,str(a.original_src))
    hist=f.verified_import(a.original_src,'benchmark/memory_rescue/history.py','benchmark.memory_rescue.history',pins)
    co=f.verified_import(a.original_src,'benchmark/memory_rescue/cochange.py','benchmark.memory_rescue.cochange',pins)
    task=hist.TaskHistory.__new__(hist.TaskHistory);task.repo='django';task.parent=b.PARENT;task._universe=frozenset(counts);task.commits={x['sha']:hist.CommitRecord(x['sha'],x['subject'],x['body'],tuple(x['paths'])) for x in records};task.history_change_count=counts
    b.atom_write(out/'COCHANGE_TOP1.json',{'status':'COMPUTED_PARENT_ONLY','dense_rank1_file':rank1,'scores':co.cochange_top1_map(task,rank1),'cochange_sparse':'PENDING_SIP','gold_read':False})

def dense_mixed(a,texts,query,done,gs,oldbase,base,accepted,out,newbase):
    import numpy as np
    sys.path.insert(0,str(a.original_src));pins={x['path']:x['sha256'] for x in c.load(HERE/'PRODUCER_SOURCE_PINS.json')['producer_modules']}
    agg=f.verified_import(a.original_src,'benchmark/signal/swrank_adapter.py','benchmark.signal.swrank_adapter',pins)
    dense=f.verified_import(a.original_src,'benchmark/issue_grounded/dense.py','benchmark.issue_grounded.dense',pins)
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
    for g in accepted:add((newbase if g.id==NEW else base)/'groups'/g.id/'PRIVATE_UNIT_VECTORS.json')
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

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('repo','original-src','root','download'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--mode',choices=('preflight','paid','offline'),required=True);p.add_argument('--authorized',default='');a=p.parse_args()
    try:
        if a.mode=='paid':paid(a)
        else:sys.exit(offline(a,a.mode=='preflight'))
    except Exception as e:
        print(diag(e) if not os.environ.get('OPENROUTER_API_KEY') else c.safe_error(e),flush=True);sys.exit(29)
