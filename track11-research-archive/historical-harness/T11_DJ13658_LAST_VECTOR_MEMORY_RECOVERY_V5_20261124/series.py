"""Bounded Qwen embeddings continuation for Django Verified task (batches 003..135).

- Uses untouched SHA-pinned Batch002 source and original code-unit extractor.
- Max 8 explicitly approved new embedding POSTs per invocation, sequential.
- No replays, no fallbacks, no retries, no repair calls, no Gold.
- Data and raw vectors stay local, each POST creates an irrevocable marker.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
BATCH02_SHA = '4736b7fd4b65ab3084c5fdeacecea5e21276073a64c80567257d8e7b440390d5'
PRIOR_RECEIPT_SHA = 'e162bee5a15b0c53763036558d4db317808bee7f2a8f55edd07e5aead89afdc4'
EXPECTED_BATCH002_VECTORS_SHA = '2769d46cbc9b7d0249a7500a26ba4f2d1d784d51da95e21d50e677495e3ade1f'
MAX_NEW_POSTS = 8
FIRST_BATCH = 3
LAST_BATCH = 135 # 136 contains final units plus issue query and needs separate protocol
BUDGET_CONTINUE_LIMIT_USD = 0.01  # post-spend stop; cannot guarantee a provider charge cap


def digest(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def legacy():
    if digest((HERE/'batch02.py').read_bytes()) != BATCH02_SHA:
        raise RuntimeError('STOP_BATCH002_SOURCE_DRIFT')
    if digest((HERE/'PRIOR_BATCH002_SAFE_RECEIPT.json').read_bytes()) != PRIOR_RECEIPT_SHA:
        raise RuntimeError('STOP_PINNED_PRIOR_RECEIPT_DRIFT')
    import batch02 as b2
    b2.require_files()
    return b2


def batch_bounds(batch: int) -> tuple[int,int]:
    if type(batch) is not int or not FIRST_BATCH <= batch <= LAST_BATCH:
        raise RuntimeError('STOP_BATCH_OUT_OF_ALLOWED_RANGE')
    return (batch-1)*64, batch*64


def batch_dir(root: Path, batch: int) -> Path:
    return root / f'T11_DJ13658_QWEN_EMBED_BATCH{batch:03d}_SERIES_V1_20261123'


def safe_zip(out: Path, download: Path, batch: int):
    name=f'T11_DJ13658_QWEN_BATCH{batch:03d}_SAFE_RECEIPT_V1_20261123.zip'
    dest=download/name
    if dest.exists():
        raise RuntimeError('STOP_EXISTING_RECEIPT_ZIP_NO_OVERWRITE')
    allow=('ATTEMPT_STARTED.json','HTTP_STATUS.json','RESPONSE_METADATA.json','VECTOR_VALIDATION.json','SAFE_RECEIPT.json','OUTCOME.json')
    members=[out/f for f in allow if (out/f).is_file()]
    if not members: raise RuntimeError('STOP_NO_AUDIT_MEMBERS')
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for p in members: z.write(p,p.name)
    print(f'SAFE_RECEIPT_ZIP={dest} SHA256={digest(dest.read_bytes())}',flush=True)


def validate_retained(batch:int, root:Path, expected_sha: str|None=None, keys: list[str]|None=None, b2=None) -> None:
    if b2 is None: b2=legacy()
    folder = batch_dir(root,batch) if batch!=2 else root/'T11_DJ13658_QWEN_EMBED_BATCH002_ALIAS_LOCK_V1_20261123'
    rs=folder/'SAFE_RECEIPT.json'
    vf=folder/'PRIVATE_UNIT_VECTORS.json'
    if not rs.is_file() or not vf.is_file():raise RuntimeError(f'STOP_PREVIOUS_BATCH{batch:03d}_MISSING')
    blob=rs.read_bytes()
    if batch==2 and digest(blob)!=PRIOR_RECEIPT_SHA:
        raise RuntimeError('STOP_PRIOR_BATCH002_RECEIPT_DRIFT')
    r=json.loads(blob)
    vectors_sha=digest(vf.read_bytes())
    if vectors_sha!=r.get('vectors_file_sha256') or (expected_sha is not None and vectors_sha!=expected_sha):
        raise RuntimeError(f'STOP_PREVIOUS_BATCH{batch:03d}_VECTOR_DRIFT')
    first=(batch-1)*64
    last=batch*64-1
    if (r.get('batch_index')!=batch or r.get('batch_indices_inclusive')!=[first,last]
        or r.get('response_model_id_status') not in ('CANONICAL_EXACT','PINNED_PROVIDER_ALIAS')
        or r.get('reported_model') not in (b2.MODEL,b2.PROVIDER_ALIAS)
        or r.get('usage',{}).get('dim')!=4096
        or r.get('usage',{}).get('returned_vectors')!=64
        or r.get('model_posts')!=1 or r.get('gold_read') is not False):
        raise RuntimeError(f'STOP_PREVIOUS_BATCH{batch:03d}_RECEIPT_INVALID')
    if keys is not None:
        start,end=(batch-1)*64,batch*64
        expected_hash=digest(('\n'.join(keys[start:end])+'\n').encode('ascii'))
        if r.get('batch_sha_list_sha256')!=expected_hash:
            raise RuntimeError(f'STOP_PREVIOUS_BATCH{batch:03d}_HASH_IDENTITY_DRIFT')


def preflight(repo:Path,src:Path,root:Path,old:Path,diagnostic:Path, start:int,count:int, download:Path):
    if type(start) is not int or type(count) is not int or count<1 or count>MAX_NEW_POSTS or start<FIRST_BATCH or start+count-1>LAST_BATCH:
        raise RuntimeError('STOP_RANGE_MAX_8_OR_QUERY_EXCLUDED')
    b2=legacy()
    _, texts, meta=b2.reconstruct(repo,src)
    b2.verify_prior_probe(old,diagnostic)
    keys=sorted(texts)
    if len(keys)!=8694 or meta['total_unique_units']!=8694:
        raise RuntimeError('STOP_INPUT_UNIVERSE_DRIFT')
    validate_retained(2,root,EXPECTED_BATCH002_VECTORS_SHA,keys,b2)
    for prior in range(3,start): validate_retained(prior,root,keys=keys,b2=b2)
    for batch in range(start,start+count):
        st,en=batch_bounds(batch)
        payload=[texts[k] for k in keys[st:en]]
        sz=sum(len(x.encode('utf8')) for x in payload)
        if len(payload)!=64 or sz>120000 or any(len(x.encode('utf8'))>32768 for x in payload):
            raise RuntimeError(f'STOP_BATCH{batch:03d}_INPUT_LIMIT')
        out=batch_dir(root,batch)
        zip_path=download/f'T11_DJ13658_QWEN_BATCH{batch:03d}_SAFE_RECEIPT_V1_20261123.zip'
        if out.exists() or zip_path.exists():
            raise RuntimeError(f'STOP_BATCH{batch:03d}_ALREADY_PRESENT_NO_REPLAY')
    print(f'PREFLIGHT=PASS UNIVERSE=801 UNITS=8694 BATCH002_ACCEPTED=YES',flush=True)
    print(f'PLANNED_BATCH_RANGE={start:03d}..{start+count-1:03d} MAX_NEW_POSTS={count} REPLAY_001=NO REPLAY_002=NO',flush=True)
    print('MODEL=qwen/qwen3-embedding-8b PROVIDER=DeepInfra ALLOW_FALLBACKS=FALSE',flush=True)
    return b2,keys,texts


def single_post(b2, keys:list[str], texts:dict[str,str], root:Path, download:Path, batch:int):
    st,en=batch_bounds(batch)
    unit_hashes=keys[st:en]
    unit_list_hash=digest(('\n'.join(unit_hashes)+'\n').encode('ascii'))
    out=batch_dir(root,batch)
    if out.exists():raise RuntimeError('STOP_EXISTING_ATTEMPT_NO_REPLAY')
    out.mkdir(parents=True,exist_ok=False)
    b2.atom_write(out/'ATTEMPT_STARTED.json',{
        'status':'POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY_THIS_RUN_ID','batch':batch,
        'batch_input_sha256':unit_list_hash,'max_posts':1,'model':b2.MODEL,
        'provider':b2.PROVIDER,'retries':0,'fall_back':False,'parent_commit':b2.PARENT,
    })
    print(f'BATCH{batch:03d}_ATTEMPT_STARTED=1; NEVER_REPLAY_THIS_RUN_ID',flush=True)
    status=None
    try:
        secret=os.environ.get('OPENROUTER_API_KEY','')
        if not secret:raise RuntimeError('STOP_NO_KEY_AFTER_MARKER')
        payload={'api_key':secret,'model':b2.MODEL,'input':[texts[k] for k in unit_hashes],
                 'encoding_format':'float','provider':{'order':[b2.PROVIDER],'allow_fallbacks':False}}
        status,body=b2.safe_transport(payload)
        b2.atom_write(out/'HTTP_STATUS.json',{'status_code':status,'response_body_sanitized':True})
        identity,reported=b2.alias_status(body)
        identity_payload={
            'schema':'t11.dj13658.embedding_series_model_identity.v1','batch':batch,
            'model_requested':b2.MODEL,'model_reported':reported,'provider_requested':b2.PROVIDER,
            'http_status':status,'model_identity_status':identity,'batch_input_sha256':unit_list_hash,
            'provider_execution_independently_verified':False,
        }
        b2.atom_write(out/'RESPONSE_METADATA.json',identity_payload)
        if status!=200:raise RuntimeError(f'STOP_HTTP_{status}_NO_RETRY')
        vectors,usage=b2.check_response(body,64)
        b2.atom_write(out/'VECTOR_VALIDATION.json',{**identity_payload,'vector_shape':'VALID_64_X_4096','usage':usage})
        if identity not in ('CANONICAL_EXACT','PINNED_PROVIDER_ALIAS'):
            b2.atom_write(out/'PRIVATE_QUARANTINE_VECTORS.json',{
                'schema':'t11.dj13658.embedding_series_quarantine.v1','batch':batch,
                'unit_hashes':unit_hashes,'vectors':vectors,'approved_for_selection':False})
            raise RuntimeError('STOP_UNAPPROVED_RESPONSE_MODEL_QUARANTINED')
        if usage.get('reported_cost_usd') is None:
            b2.atom_write(out/'PRIVATE_QUARANTINE_VECTORS.json',{
                'schema':'t11.dj13658.embedding_series_quarantine.v1','batch':batch,
                'unit_hashes':unit_hashes,'vectors':vectors,'approved_for_selection':False})
            raise RuntimeError('STOP_COST_UNAVAILABLE_REVIEW_BEFORE_CONTINUE')
        if usage['dim']!=4096 or usage['returned_vectors']!=64:
            raise RuntimeError('STOP_VECTOR_SHAPE')
        private={'schema':'t11.dj13658.embedding_series_private.v1','batch_index':batch,
                 'unit_hashes':unit_hashes,'vectors':vectors,'usage':usage,
                 'reported_model':reported,'alias_check':identity,'parent_commit':b2.PARENT,
                 'approved_for_selection':True}
        b2.atom_write(out/'PRIVATE_UNIT_VECTORS.json',private)
        receipt={
            'schema':'t11.dj13658.embedding_series_receipt.v1','task':b2.TASK,
            'parent_commit':b2.PARENT,'parent_tree':b2.TREE,
            'batch_index':batch,'batch_indices_inclusive':[st,en-1],
            'batch_sha_list_sha256':unit_list_hash,'source_files':801,
            'total_unique_units':8694,'batch_inputs':64,'model_requested':b2.MODEL,
            'provider_requested':b2.PROVIDER,'model_posts':1,'gold_read':False,
            'response_model_id_status':identity,'reported_model':reported,
            'usage':usage,'vectors_file_sha256':digest((out/'PRIVATE_UNIT_VECTORS.json').read_bytes()),
            'private_vectors_stay_local':True,'rmcss_selection':'NOT_RUN','repair_e2e':'NOT_RUN',
            'no_fallback':True,'no_retry':True,
        }
        b2.atom_write(out/'SAFE_RECEIPT.json',receipt)
        b2.atom_write(out/'OUTCOME.json',{'status':'ACCEPTED','batch':batch,'posts':1,'cost_usd':usage['reported_cost_usd'],'vector_count':64})
        print(f'BATCH{batch:03d}=PASS VECTORS=64 DIM=4096 TOKENS={usage.get("prompt_tokens")} REPORTED_COST_USD={usage["reported_cost_usd"]}',flush=True)
        return usage['reported_cost_usd']
    except BaseException as e:
        msg=str(e)
        safe_error=msg if msg.startswith('STOP_') and len(msg)<160 else 'STOP_REDACTED_RUNTIME_ERROR'
        try:
            if not (out/'OUTCOME.json').exists():b2.atom_write(out/'OUTCOME.json',{'status':'STOPPED','batch':batch,'posts_may_have_occurred':1,'reason':safe_error})
        except BaseException: pass
        print(f'BATCH{batch:03d}_STOP={safe_error}; NO_RETRY',file=sys.stderr,flush=True)
        raise RuntimeError('STOP_BATCH_FAILED_REVIEW_NO_AUTO_REPOST') from None
    finally:
        try: safe_zip(out,download,batch)
        except Exception: print(f'BATCH{batch:03d}_SAFE_ZIP_PACKAGING_FAILED_REVIEW_LOCAL',file=sys.stderr,flush=True)


def execute(repo,src,root,old,diagnostic,download,start,count):
    b2,keys,texts=preflight(repo,src,root,old,diagnostic,start,count,download)
    if not os.environ.get('OPENROUTER_API_KEY','').strip():
        raise RuntimeError('STOP_NO_API_KEY_NO_POST')
    total=0.0
    for idx in range(start,start+count):
        if total>=BUDGET_CONTINUE_LIMIT_USD:
            raise RuntimeError('STOP_REPORTED_SPEND_LIMIT_REACHED_NO_FURTHER_POSTS')
        value=single_post(b2,keys,texts,root,download,idx)
        if not isinstance(value,(int,float)) or not math.isfinite(value) or value<0:
            raise RuntimeError('STOP_REPORTED_COST_INVALID_NO_FURTHER_POSTS')
        total+=value
    print(f'SERIES_COMPLETED=PASS BATCHES={count} REQUESTS={count} REPORTED_COST_USD_SUM={total:.9f}',flush=True)
    print('BATCH001_UNRECOVERED=YES QUERY_EMBEDDING=NOT_RUN RMCSS_SELECTION=NOT_RUN',flush=True)


def main():
    a=argparse.ArgumentParser()
    for name in ('repo','original-src','root','old','diagnostic','download'):
        a.add_argument('--'+name,required=True,type=Path)
    a.add_argument('--start-batch',type=int,default=3)
    a.add_argument('--count',type=int,default=8)
    a.add_argument('--execute',action='store_true')
    op=a.parse_args()
    args=(op.repo,op.original_src,op.root,op.old,op.diagnostic,op.download,op.start_batch,op.count)
    if not op.execute:
        preflight(op.repo,op.original_src,op.root,op.old,op.diagnostic,op.start_batch,op.count,op.download)
        print('DRY_RUN=PASS MODEL_POSTS=0',flush=True)
    else:
        execute(*args)

if __name__=='__main__':
    try:main()
    except Exception as e:
        msg=str(e)
        print(msg if msg.startswith('STOP_') and len(msg)<160 else 'STOP_REDACTED_RUNTIME_ERROR',file=sys.stderr,flush=True)
        raise SystemExit(29) from None
