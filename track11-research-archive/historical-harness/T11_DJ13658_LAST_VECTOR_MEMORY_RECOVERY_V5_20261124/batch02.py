"""Track 1.1: auditable single paid Qwen code-unit embedding Batch 002.

Only one POST permitted per run ID. Fail-closed on frozen parent, input drift,
unrecognized provider response or a pre-existing attempt marker. No retries.
No Gold, oracle, labels, or test patches are read. Never export raw code.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

MODEL='qwen/qwen3-embedding-8b'
PROVIDER='DeepInfra'

def safe_transport(payload:dict):
    # Verify the local transport *before* importing it. No secret in the body.
    path=HERE/'safe_embedding_transport.py'
    if not path.is_file() or sha(path.read_bytes())!=TRANSPORT_SHA:
        raise RuntimeError('STOP_TRANSPORT_SOURCE_DRIFT')
    from safe_embedding_transport import safe_transport as checked_transport
    return checked_transport(payload)

TASK='django__django-13658'
PARENT='0773837e15bb632afffb6848a58c59a791008fa1'
TREE='b2891298b75e864c23de86c20b74ea440f690744'
CODE_UNITS_SHA='10167e90c5233198a8a123fe7d38cff7bafe0c7221e96e87ac4bf89a5bc84426'
REQ_SHA='764f9340434a4ec85588c26979702eceac011b8e753ca0165b78bbdefae98bb5'
UNIVERSE_SHA='c8747ea0f909db5eed73bfc349f430aadf62386c1e6b044d23ca5bfc85ece653'
UNIT_CSV_SHA='c362f92de84b3945a84c32cad89bde20c06208f134cd10836cd8c09a31a4be1c'
RECEIPT_SHA='7bc6320f994d7bead49fcc319b298dc3502a53c7691feddb72f1df2338947c2b'
TRANSPORT_SHA='596f85bfb8377a38831162d1f3b42b3697e981ef14c361301e0be5174a0fb0c0'
BATCH_SIZE=64
BATCH_START=64
BATCH_END=128
PROVIDER_ALIAS="Qwen/Qwen3-Embedding-8B"
EXPECTED_DIM=4096
DIAG_METADATA_SHA="e8f589be11d5bb7ac2b2ba318e6cf871f761a9dd150f1c084c87a5e7c0bd8ba4"
OLD_BATCH_SHA="1032c875e71da83a709b5d6026a19eca708f196e22b7dae1e73e16f7c99a43d3"
UNIT_COUNT=8694
FILE_COUNT=801
MAX_BATCH_UTF8_BYTES=120000

HERE=Path(__file__).resolve().parent
IMMUTABLE={
  'EXACT_CANDIDATE_UNIVERSE.csv':UNIVERSE_SHA,
  'EXACT_UNIT_SHA_LENGTHS.csv':UNIT_CSV_SHA,
  'REPRO_RECEIPT.json':RECEIPT_SHA,
  'FROZEN_REQUEST.txt':REQ_SHA,
  'safe_embedding_transport.py':TRANSPORT_SHA,
  'PINNED_DIAGNOSTIC_METADATA.json':DIAG_METADATA_SHA,
}


def sha(blob:bytes)->str:
    return hashlib.sha256(blob).hexdigest()


def require_files(here:Path=HERE)->None:
    for name, expected in IMMUTABLE.items():
        p=here/name
        if not p.is_file() or sha(p.read_bytes()) != expected:
            raise RuntimeError('STOP_PINNED_INPUT_DRIFT:'+name)
    receipt=json.loads((here/'REPRO_RECEIPT.json').read_text('utf8'))
    if (receipt.get('task')!=TASK or receipt.get('parent_commit')!=PARENT or
        receipt.get('parent_tree')!=TREE or receipt.get('reconstructed_candidate_count')!=FILE_COUNT or
        receipt.get('unique_unit_text_hashes')!=UNIT_COUNT or
        receipt.get('model_posts')!=0 or receipt.get('gold_read') is not False):
        raise RuntimeError('STOP_SOURCE_RECEIPT_CONTRACT')


def git(repo:Path,*args:str)->str:
    p=subprocess.run(['git','-c','safe.directory=*','-C',str(repo),*args],capture_output=True,check=False)
    if p.returncode:
        raise RuntimeError('STOP_GIT_'+args[0]+'_EXIT_'+str(p.returncode))
    return p.stdout.decode('utf8','surrogateescape').strip()


def load_extractor(source_root:Path):
    f=source_root/'benchmark'/'signal'/'code_units.py'
    if not f.is_file() or sha(f.read_bytes())!=CODE_UNITS_SHA:
        raise RuntimeError('STOP_ORIGINAL_EXTRACTOR_SHA')
    spec=importlib.util.spec_from_file_location('t11_frozen_code_units_live_batch01',f)
    if spec is None or spec.loader is None:
        raise RuntimeError('STOP_EXTRACTOR_IMPORT')
    m=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=m
    spec.loader.exec_module(m)
    if not callable(getattr(m,'extract_code_units',None)) or not callable(getattr(m,'sha256_text',None)):
        raise RuntimeError('STOP_EXTRACTOR_INTERFACE')
    return m


def load_expected_csvs(here:Path):
    with (here/'EXACT_CANDIDATE_UNIVERSE.csv').open(encoding='utf8',newline='') as f:
        universe=list(csv.DictReader(f))
    if len(universe)!=FILE_COUNT or len({r['path'] for r in universe})!=FILE_COUNT:
        raise RuntimeError('STOP_EXACT_UNIVERSE_COUNT')
    if {r['path'] for r in universe} & {'tests/test_patch.py','gold.patch'}:
        raise RuntimeError('STOP_FORBIDDEN_FILE')
    expected={}
    with (here/'EXACT_UNIT_SHA_LENGTHS.csv').open(encoding='utf8',newline='') as f:
        for r in csv.DictReader(f):
            k=r['unit_sha256']; b=int(r['utf8_bytes'])
            if len(k)!=64 or k in expected or b<=0:raise RuntimeError('STOP_UNIT_HASH_TABLE')
            expected[k]=b
    if len(expected)!=UNIT_COUNT:raise RuntimeError('STOP_UNIT_COUNT')
    return universe,expected


def verify_prior_probe(old:Path,diagnostic:Path,here:Path=HERE)->None:
    if not (old/'ATTEMPT_STARTED.json').is_file() or not (old/'HTTP_STATUS.json').is_file():
        raise RuntimeError('STOP_PRIOR_BATCH001_EVIDENCE_MISSING')
    if (old/'PRIVATE_UNIT_VECTORS.json').exists() or (old/'SAFE_RECEIPT.json').exists():
        raise RuntimeError('STOP_PRIOR_BATCH001_UNEXPECTED_RESULT')
    marker=json.loads((old/'ATTEMPT_STARTED.json').read_text('utf8'))
    http=json.loads((old/'HTTP_STATUS.json').read_text('utf8'))
    if marker.get('batch_sha_list_sha256')!=OLD_BATCH_SHA or http.get('status_code')!=200:
        raise RuntimeError('STOP_PRIOR_BATCH001_IDENTITY_DRIFT')
    f=diagnostic/'RESPONSE_METADATA.json'
    if not f.is_file() or sha(f.read_bytes())!=DIAG_METADATA_SHA:
        raise RuntimeError('STOP_DIAGNOSTIC_METADATA_DRIFT')
    meta=json.loads(f.read_text('utf8'))
    if not (meta.get('http_status')==200 and meta.get('model_field_status')=='MISMATCH'
      and meta.get('requested_model')==MODEL and meta.get('reported_model')==PROVIDER_ALIAS
      and meta.get('requested_provider')==PROVIDER and meta.get('vector_dimension')==EXPECTED_DIM
      and meta.get('vectors_returned')==1 and meta.get('vector_validation')=='VECTOR_SHAPE_VALID'
      and meta.get('original_batch001_not_replayed') is True):
        raise RuntimeError('STOP_PROBE_CONTRACT_DRIFT')
    if not (diagnostic/'ATTEMPT_STARTED.json').is_file() or not (diagnostic/'HTTP_STATUS.json').is_file():
        raise RuntimeError('STOP_PROBE_ATTEMPT_MARKER_MISSING')


def alias_status(body:dict)->tuple[str,str]:
    val=body.get('model') if isinstance(body,dict) else None
    if not isinstance(val,str) or len(val)>128 or not val or any(ch not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./:-' for ch in val):
        return 'MISSING_OR_INVALID',''
    if val==MODEL: return 'CANONICAL_EXACT',val
    if val==PROVIDER_ALIAS: return 'PINNED_PROVIDER_ALIAS',val
    return 'UNKNOWN_DIFFERENT_MODEL',val


def reconstruct(repo:Path,source_root:Path,here:Path=HERE)->tuple[list[str],dict[str,str],dict[str,Any]]:
    require_files(here)
    if not (repo/'.git').exists():raise RuntimeError('STOP_PARENT_REPO_MISSING')
    if git(repo,'rev-parse','HEAD') != PARENT or git(repo,'rev-parse','HEAD^{tree}')!=TREE:
        raise RuntimeError('STOP_PARENT_COMMIT_OR_TREE_DRIFT')
    if git(repo,'status','--porcelain'):raise RuntimeError('STOP_PARENT_DIRTY')
    m=load_extractor(source_root)
    universe,expected=load_expected_csvs(here)
    texts:dict[str,str]={}
    occurrences=0
    for r in universe:
        path=r['path']
        if not path or path.startswith('/') or '\\' in path or '..' in path.split('/') or not path.endswith('.py'):
            raise RuntimeError('STOP_INVALID_REL_PATH')
        f=repo.joinpath(*path.split('/'))
        if f.is_symlink() or not f.is_file():raise RuntimeError('STOP_FILE_MISSING_OR_LINK')
        raw=f.read_bytes()
        if sha(raw)!=r['sha256'] or len(raw)!=int(r['bytes']):
            raise RuntimeError('STOP_PARENT_FILE_HASH:'+path)
        text=raw.decode('utf8')
        unit_hashes=[]
        for u in m.extract_code_units(text):
            if not u.strip():continue
            k=m.sha256_text(u)
            if k not in expected or len(u.encode('utf8'))!=expected[k]:
                raise RuntimeError('STOP_CODE_UNIT_SHA_OR_SIZE_DRIFT')
            if k in texts and texts[k]!=u:
                raise RuntimeError('STOP_SHA_COLLISION')
            texts[k]=u
            unit_hashes.append(k)
        if len(unit_hashes)!=int(r['n_code_units']) or len(set(unit_hashes))!=int(r['n_unique_units']):
            raise RuntimeError('STOP_PER_FILE_UNIT_COUNT')
        occurrences+=len(unit_hashes)
    if set(texts)!=set(expected) or sum(expected.values())!=6975903 or occurrences!=8790:
        raise RuntimeError('STOP_CODE_UNIT_INVENTORY_DRIFT')
    keys=sorted(texts)
    chunk=keys[BATCH_START:BATCH_END]
    batch_bytes=sum(len(texts[k].encode('utf8')) for k in chunk)
    if batch_bytes>MAX_BATCH_UTF8_BYTES or max(len(texts[k].encode('utf8')) for k in chunk)>32768:
        raise RuntimeError('STOP_BATCH_INPUT_BOUNDS')
    meta={
      'schema':'t11.dj13658.qwen_embedding_batch02_plan.v1','task':TASK,
      'parent_commit':PARENT,'parent_tree':TREE,'source_files':FILE_COUNT,
      'total_unique_units':UNIT_COUNT,'batch_index':2,'first_unit_index':BATCH_START,'last_unit_index_inclusive':BATCH_END-1,'batch_inputs':len(chunk),
      'batch_utf8_bytes':batch_bytes,'batch_unit_hashes':chunk,
      'unit_sha_list_sha256':sha(('\n'.join(keys)+'\n').encode('ascii')),
      'batch_sha_list_sha256':sha(('\n'.join(chunk)+'\n').encode('ascii')),
      'source_inventory_sha256':UNIVERSE_SHA,'unit_inventory_sha256':UNIT_CSV_SHA,
      'model':MODEL,'reported_model_alias_allowed':PROVIDER_ALIAS,'alias_evidence_sha256':DIAG_METADATA_SHA,'provider_order':[PROVIDER],'allow_fallbacks':False,
      'retry_count':0,'no_gold_or_evaluator':True,
      'planned_full_corpus_batches_including_query':136,
      'pricing_and_token_count':'NO_PREEXECUTION_TOKEN_PRICE_ASSURANCE',
    }
    return chunk,texts,meta


def check_response(body:dict,n:int)->tuple[list[list[float]],dict]:
    if not isinstance(body,dict):raise RuntimeError('STOP_RESPONSE_NOT_OBJECT')
    raw=body.get('data')
    if not isinstance(raw,list) or len(raw)!=n:raise RuntimeError('STOP_RESPONSE_COUNT')
    seen={}
    for p in raw:
        if not isinstance(p,dict) or type(p.get('index')) is not int:
            raise RuntimeError('STOP_RESPONSE_INDEX_TYPE')
        idx=p['index'];vec=p.get('embedding')
        if idx in seen or not 0<=idx<n or not isinstance(vec,list):
            raise RuntimeError('STOP_RESPONSE_INDEX_OR_VECTOR')
        if len(vec)!=EXPECTED_DIM or any(type(x) not in (float,int) or not math.isfinite(x) for x in vec):
            raise RuntimeError('STOP_NONFINITE_OR_DIM_DRIFT')
        seen[idx]=[float(x) for x in vec]
    if set(seen)!=set(range(n)):raise RuntimeError('STOP_RESPONSE_INDEX_GAP')
    usage=body.get('usage')
    usage=usage if isinstance(usage,dict) else {}
    def safe_num(key):
        val=usage.get(key)
        return val if type(val) in (int,float) and math.isfinite(val) and val>=0 else None
    return [seen[i] for i in range(n)],{
        'dim':EXPECTED_DIM,'prompt_tokens':safe_num('prompt_tokens'),
        'total_tokens':safe_num('total_tokens'),'reported_cost_usd':safe_num('cost'),
        'returned_vectors':n,
    }

def atom_write(path:Path,obj:Any)->None:
    temp=path.with_suffix(path.suffix+'.part')
    with temp.open('x',encoding='utf8') as f:
        json.dump(obj,f,indent=2,ensure_ascii=False,sort_keys=True)
        f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(temp,path)


def execute(repo:Path,src:Path,out:Path,old:Path,diagnostic:Path)->None:
    keys,texts,meta=reconstruct(repo,src)
    verify_prior_probe(old,diagnostic)
    secret=os.environ.get('OPENROUTER_API_KEY','')
    if not secret.strip():raise RuntimeError('STOP_OPENROUTER_KEY_NOT_IN_ENV_NO_REQUEST')
    if out.exists():raise RuntimeError('STOP_RUN_DIR_ALREADY_EXISTS_NO_REPEAT')
    out.mkdir(parents=True,exist_ok=False)
    atom_write(out/'ATTEMPT_STARTED.json',{
        'status':'POST_MAY_HAVE_BEEN_SENT_DO_NOT_RERUN',
        'batch_index':2,'input_hash_list':meta['batch_sha_list_sha256'],
        'model_requested':MODEL,'provider_requested':PROVIDER,
        'old_batch001_replayed':False,'max_post_attempts':1,'retry_count':0,
    })
    print('EMBED_BATCH002_ATTEMPT_STARTED=1; NEVER_REPLAY_THIS_RUN_ID',flush=True)
    payload={'api_key':secret,'model':MODEL,'input':[texts[k] for k in keys],
             'encoding_format':'float','provider':{'order':[PROVIDER],'allow_fallbacks':False}}
    try:
        status,body=safe_transport(payload)
        atom_write(out/'HTTP_STATUS.json',{'status_code':status,'response_body_sanitized':True})
        identity,reported=alias_status(body)
        summary={
            'schema':'t11.dj13658.embeddings_batch02_response_identity.v1',
            'requested_model':MODEL,'reported_model':reported,
            'model_field_status':identity,'requested_provider':PROVIDER,
            'http_status':status,'batch_index':2,
            'batch_input_hash_list':meta['batch_sha_list_sha256'],
            'alias_evidence_sha256':DIAG_METADATA_SHA,
            'model_backing_execution_independently_verified':False,
            'vector_validation':'NOT_CHECKED',
        }
        atom_write(out/'RESPONSE_METADATA.json',summary)
        if status!=200:raise RuntimeError('STOP_HTTP_'+str(status)+'_NO_AUTO_RETRY')
        vectors,usage=check_response(body,len(keys))
        summary.update({'vector_validation':'VECTOR_SHAPE_VALID','vector_dimension':usage['dim'],
                        'vectors_returned':len(vectors),'usage':usage})
        # Write a separate validation receipt; do not overwrite original response metadata.
        atom_write(out/'VECTOR_VALIDATION.json',summary)
        if identity not in ('CANONICAL_EXACT','PINNED_PROVIDER_ALIAS'):
            atom_write(out/'PRIVATE_QUARANTINE_VECTORS.json',{
                'schema':'t11.dj13658.batch02.quarantine.v1','unit_hashes':keys,
                'vectors':vectors,'reason':'UNAPPROVED_REPORTED_MODEL','approved_for_selection':False,
            })
            raise RuntimeError('STOP_UNAPPROVED_RESPONSE_MODEL_QUARANTINED')
        matrix={'schema':'t11.dj13658.qwen_embedding_batch02_private.v1',
                'unit_hashes':keys,'vectors':vectors,'metadata':meta,'usage':usage,
                'model_id_validation':identity,'model_name_reported':reported,
                'model_execution_verified_independently':False}
        atom_write(out/'PRIVATE_UNIT_VECTORS.json',matrix)
        receipt={**meta,'status':'ONE_EMBEDDING_POST_COMPLETED',
                 'response_model_id_status':identity,'reported_model':reported,'usage':usage,
                 'vectors_file_sha256':sha((out/'PRIVATE_UNIT_VECTORS.json').read_bytes()),
                 'model_posts':1,'no_retry':True,'batch_coverage':f'{len(keys)}/{UNIT_COUNT}',
                 'batch_indices_inclusive':[BATCH_START,BATCH_END-1],
                 'batch001_prior_http200_but_unusable':True,
                 'gold_read':False,'repair_e2e':'NOT_RUN','authentic_rmcss':'NOT_YET_RUN',
                 'private_vectors_stay_local':True}
        atom_write(out/'SAFE_RECEIPT.json',receipt)
        print('EMBED_BATCH002_COMPLETED=PASS_PINNED_ALIAS',flush=True)
        print('REPORTED_MODEL='+reported+' DIM='+str(usage['dim']),flush=True)
        print('PROMPT_TOKENS='+str(usage['prompt_tokens']),flush=True)
        print('REPORTED_COST_USD='+str(usage['reported_cost_usd']),flush=True)
        print('PRIVATE_VECTORS='+str(out/'PRIVATE_UNIT_VECTORS.json'),flush=True)
        print('RMCSS_SELECTION=NOT_RUN; BATCH001_UNRECOVERED=YES',flush=True)
    except Exception as e:
        msg=str(e)
        print('EMBED_BATCH002_STOP='+msg if msg.startswith('STOP_') else 'EMBED_BATCH002_STOP=REDACTED_RUNTIME_ERROR',file=sys.stderr,flush=True)
        print('ATTEMPT_MARKER_PERSISTS=YES; NO_AUTOMATIC_RERUN',file=sys.stderr,flush=True)
        raise SystemExit(29) from None

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--repo',type=Path,required=True)
    parser.add_argument('--original-src',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--old',type=Path,required=True)
    parser.add_argument('--diagnostic',type=Path,required=True)
    opt=parser.parse_args()
    if opt.out.exists():raise SystemExit('STOP_OUTPUT_EXISTS_NO_REPEAT')
    keys,_,meta=reconstruct(opt.repo,opt.original_src)
    verify_prior_probe(opt.old,opt.diagnostic)
    print('EXACT_UNIVERSE=801 PARENT=PASS UNIT_SHA_AND_BYTES=8694_PASS',flush=True)
    print('BATCH002_INPUTS='+str(len(keys))+' BYTES='+str(meta['batch_utf8_bytes']),flush=True)
    print('BATCH_SHA_LIST_SHA256='+meta['batch_sha_list_sha256'],flush=True)
    print('MODEL='+MODEL+' PROVIDER='+PROVIDER+' RETRIES=0 MAX_POSTS=1',flush=True)
    print('KEY_PRESENT='+str(bool(os.environ.get('OPENROUTER_API_KEY','').strip())),flush=True)
    if not opt.execute:
        print('PREFLIGHT_COMPLETE=YES; MODEL_POSTS=0; NO_RESULTS_WRITTEN',flush=True)
        return
    execute(opt.repo,opt.original_src,opt.out,opt.old,opt.diagnostic)

if __name__=='__main__':
    try:main()
    except SystemExit:raise
    except Exception as e:
        print(str(e) if str(e).startswith('STOP_') else 'STOP_REDACTED_EXCEPTION',file=sys.stderr)
        raise SystemExit(19) from None
