"""Development transfer: exact frozen sparse renderer, GRAPH OFF per original declaration.
One explicit SIP POST; no embeddings, no repair, no evaluator; separate offline phases.
"""
from __future__ import annotations
import argparse, csv, hashlib, importlib, json, math, os, socket, subprocess, sys, uuid, zipfile
from pathlib import Path
from types import SimpleNamespace
from contextlib import contextmanager
from unittest.mock import patch
from frozen_math import load_model, predict, EXPECTED_FEATURES
HERE=Path(__file__).resolve().parent
NAME='T11_DJ13658_SIP_RMCSS_V6_20261124'
TASK='django__django-13658'; PARENT='0773837e15bb632afffb6848a58c59a791008fa1'; TREE='b2891298b75e864c23de86c20b74ea440f690744'
MODEL='qwen/qwen3-coder'; ROUTE='deepinfra/turbo'; AUTH='AUTHORIZE_V6_ONE_SIP_GRAPH_OFF_POST'
PINS={'benchmark.real_commits.p1_evaluation':'bbc155d9e090340d8d9968d232f66adbe6f9889e29fdcc4197368a6318dc4ba8','benchmark.calibrated.features':'03a15f3fdf5ccb9e16d34e632ecb5a69ded199c3cc9bf368e84ab3a2923171ed','benchmark.memory_rescue.candidates':'782e3dbe2b5b217c6d17c63522fe7030224dbb00f22393d0f626b351cc33d96b','benchmark.memory_rescue.history':'2186fd882c90c9cbd935e0097348cd723251375d59ad87a6e7d830eada7dede7','benchmark.memory_rescue.cochange':'64bcb0f4caeecd39b0c9061b54b434c614554b5bd1524d89d0d01761ade58cb5','benchmark.memory_rescue.episodic':'ef0fb43cbbb8eaf507c0abd0e1cac7f0248d472d7e97e65083c9d2e7a1b43c1a','benchmark.cheap_baselines.bm25':'5541065081f82af06b50fb7b134c078cd74617a25c5b36d93c14a82c08bcca79','benchmark.cheap_baselines.tokenize':'76617e40ea8c5387a447a56a2aaac3e99130effd74ae0786c515cbbaa4b2dc5f'}
V5_SHA='a4800e7ebcf7a07f596562a7478dcf2af718a3c9bc98d5b80af89abdf1b2914a'
REQ_SHA='764f9340434a4ec85588c26979702eceac011b8e753ca0165b78bbdefae98bb5'
UNIVERSE_SHA='c8747ea0f909db5eed73bfc349f430aadf62386c1e6b044d23ca5bfc85ece653'

def need(ok,msg):
    if not ok: raise RuntimeError('STOP_'+msg)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode('utf-8')
def write(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(dump(x))
def load(p):return json.loads(Path(p).read_bytes())
def no_net(*a,**k):raise RuntimeError('STOP_OFFLINE_NETWORK')
@contextmanager
def offline_guard():
    need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT_OFFLINE')
    with patch.object(socket.socket,'connect',no_net),patch.object(socket.socket,'connect_ex',no_net),patch.object(socket,'create_connection',no_net):yield

def git(repo,*args):
    env=os.environ.copy();env['GIT_NO_REPLACE_OBJECTS']='1';env['GIT_OPTIONAL_LOCKS']='0';env['GIT_TERMINAL_PROMPT']='0'
    p=subprocess.run(['git','-C',str(repo),*args],capture_output=True,env=env,check=True,timeout=120)
    return p.stdout.decode('utf-8','strict').strip()
def inputs():
    need(sha(HERE/'V5_SAFE_RESULT.zip')==V5_SHA,'V5_SHA');need(sha(HERE/'EXACT_CANDIDATE_UNIVERSE.csv')==UNIVERSE_SHA,'UNIVERSE_SHA');need(sha(HERE/'FROZEN_REQUEST.txt')==REQ_SHA,'ISSUE_SHA')
    with (HERE/'EXACT_CANDIDATE_UNIVERSE.csv').open(encoding='utf8',newline='') as f: uni=list(csv.DictReader(f))
    paths=sorted(r['path'] for r in uni);need(len(paths)==len(set(paths))==801,'UNIVERSE_COUNT')
    with zipfile.ZipFile(HERE/'V5_SAFE_RESULT.zip') as z:
        need(z.testzip() is None,'V5_CRC')
        s,d,e,t,diag=[json.loads(z.read(n+'.json')) for n in ('HANDOFF_SUMMARY','DENSE_RANKS','EPISODIC_SIGNALS','COCHANGE_TOP1','DIAGNOSTICS')]
    need(s['accepted_code_units']==8694 and s['missing_code_units']==0 and s['phase']=='FINAL' and not diag and s['gold_read'] is False,'V5_NOT_COMPLETE')
    need(d['parent']==PARENT and d['unit_count']==8694 and d['universe']==801 and d['gold_read'] is False,'DENSE_ID')
    rows=d['rows'];need(len(rows)==801 and set(r['path'] for r in rows)==set(paths) and [r['dense_rank'] for r in rows]==list(range(1,802)),'DENSE_COVERAGE')
    need(all((r['dense_file_score'] is None and r['units']==0) or (r['units']>0 and isinstance(r['dense_file_score'],(float,int)) and math.isfinite(r['dense_file_score']) and abs(r['dense_file_score'])<=10) for r in rows),'DENSE_VALUES')
    need(e['query_sha256']==REQ_SHA and e['gold_read'] is False and t['gold_read'] is False and t['dense_rank1_file']==rows[0]['path'],'MEMORY_ID')
    need(all(e['dependency_sha256'][n.replace('.','/')+'.py']==PINS[n] for n in ('benchmark.cheap_baselines.bm25','benchmark.cheap_baselines.tokenize')),'EPISODIC_DEPS')
    need(set(e['signals'])<=set(paths) and set(t['scores'])<=set(paths),'MEMORY_PATHS')
    return uni,paths,rows,e['signals'],t['scores']
def source_modules(src):
    for n,h in PINS.items():need(sha(src/(n.replace('.','/')+'.py'))==h,'SOURCE_DRIFT_'+n)
    sys.path.insert(0,str(src))
    mods={}
    for n in PINS:
        m=importlib.import_module(n);need(Path(m.__file__).resolve()==(src/(n.replace('.','/')+'.py')).resolve(),'IMPORT_ID_'+n);mods[n.rsplit('.',1)[1]]=m
    return mods

def history(a,mods,paths):
    h=a.root/'T11_DJ13658_PARENT_HISTORY_V2_20261124';receipt=load(h/'HISTORY_RECEIPT.json')
    need(receipt['status']=='FULL_PARENT_HISTORY_READY' and receipt['parent_commit']==PARENT and receipt['parent_tree']==TREE and receipt['repository_shallow'] is False and receipt['gold_read'] is False,'HISTORY_RECEIPT')
    need(receipt['original_history_source_sha256']==PINS['benchmark.memory_rescue.history'],'HISTORY_SOURCE')
    need(sha(h/'PRIVATE_PARENT_HISTORY.json')==receipt['private_history_sha256'] and sha(h/'FILE_HISTORY_COUNTS.json')==receipt['file_history_counts_sha256'],'HISTORY_HASHES')
    records=load(h/'PRIVATE_PARENT_HISTORY.json');counts=load(h/'FILE_HISTORY_COUNTS.json');need(len(records)==12360 and set(counts)==set(paths),'HISTORY_COUNTS')
    hist=mods['history'];th=hist.TaskHistory.__new__(hist.TaskHistory);th.repo='django';th.parent=PARENT;th._universe=frozenset(paths);th.commits={r['sha']:hist.CommitRecord(r['sha'],r['subject'],r['body'],tuple(r['paths'])) for r in records};th.history_change_count=counts
    need(len(th.commits)==len(records),'DUPLICATE_HISTORY');return th,receipt

def make_request(p1,paths,uni):
    need((p1.P1_MODEL,p1.P1_PROVIDER_TAG,p1.P1_TEMPERATURE,p1.P1_MAX_COMPLETION_TOKENS)==(MODEL,ROUTE,0,16384),'SIP_ROUTE_CONSTANTS')
    case=p1.P1CaseBundle(case_id=TASK,repository='django/django',repository_url='https://github.com/django/django',parent_commit=PARENT,target_commit='',intent_text=(HERE/'FROZEN_REQUEST.txt').read_bytes().decode('utf8'),candidate_paths=tuple(paths),candidate_records=tuple(uni),graph_edges=(),public_bundle_sha256='')
    mapping=p1.build_p1_candidate_map(case.candidate_paths);mp=dict(mapping.id_to_path);need(set(mp)==set(range(1,802)) and set(mp.values())==set(paths),'SIP_MAP')
    prompt=p1.render_p1_sparse_prompt(case=case,mapping=mapping)
    req={'model':MODEL,'messages':[{'role':'user','content':prompt}],'temperature':0,'max_tokens':16384,'stream':False,'response_format':{'type':'json_schema','json_schema':{'name':'real_commit_p1_common','strict':True,'schema':p1.p1_common_schema(801)}},'provider':{'order':[ROUTE],'allow_fallbacks':False,'require_parameters':True}}
    return req,mp

def score(mods,th,paths,rows,ep,top1,sparse,model):
    import pandas as pd
    co=mods['cochange'];cand=mods['candidates'];need(set(sparse)<=set(paths),'ILLEGAL_SPARSE_PATH')
    cs=co.cochange_sparse_map(th,set(sparse));ct=co.cochange_top1_map(th,rows[0]['path']);need(ct==top1,'V5_TOP1_REPLAY_MISMATCH')
    non=[p for p in paths if p not in sparse];struct=co.structural_candidates(co.cochange_memory_score_map(cs,ct),th.history_change_count,non,k=10)
    episodic=[p for _,p in sorted(((-ep[p]['episode_similarity'],p) for p in non if ep.get(p,{}).get('episode_similarity',0)>0))[:10]]
    bundle=cand.MemoryBundle(history_change_count=th.history_change_count,cochange_sparse=cs,cochange_top1=ct,episode_similarity={p:v['episode_similarity'] for p,v in ep.items()},episode_hit_count={p:v['episode_hit_count'] for p,v in ep.items()},n_production_changing_commits=th.n_production_changing_commits(),structural=struct,episodic=episodic)
    df=pd.DataFrame([{'case_id':TASK,'repository':'django/django','file_path':r['path'],'dense_file_score':float('nan') if r['dense_file_score'] is None else r['dense_file_score'],'dense_rank':r['dense_rank'],'in_sparse':r['path'] in sparse} for r in rows])
    rr,prov=cand.build_rows_with_provenance(df,{TASK:SimpleNamespace(write_set=set(sparse),proxy=set())},{TASK:bundle},top_add_universe=20)
    details=[]
    for r in rr:
        feat={k:getattr(r,k) for k in EXPECTED_FEATURES};pred=predict(model,feat);take=pred['keep_or_add'];dec=('KEEP' if take else 'DROP') if r.file_path in sparse else ('ADD' if take else 'NOT_SELECTED')
        details.append({'path':r.file_path,'dense_rank':r.dense_rank,'features':feat,'probability':pred['probability'],'decision':dec,'channels':sorted(prov[TASK][r.file_path])})
    need(len({x['path'] for x in details})==len(details) and set(sparse)<={x['path'] for x in details},'CANDIDATE_COVERAGE')
    return {'candidate_count':len(details),'sparse_files':sorted(sparse),'structural':struct,'episodic':episodic,'selected_files':sorted(x['path'] for x in details if x['decision'] in ('KEEP','ADD')),'details':details,'cochange_sparse':cs}

def context(a):
    uni,paths,rows,ep,top1=inputs();mods=source_modules(a.src);model=load_model(HERE/'deployment_artifact.json')
    need(git(a.repo,'rev-parse','HEAD')==PARENT and git(a.repo,'rev-parse','HEAD^{tree}')==TREE and not git(a.repo,'status','--porcelain'),'PARENT_TREE_DIRTY')
    for r in uni:
        p=a.repo/r['path'];need(p.is_file() and p.stat().st_size==int(r['bytes']) and sha(p)==r['sha256'],'PARENT_FILE_DRIFT')
    th,receipt=history(a,mods,paths);req,mp=make_request(mods['p1_evaluation'],paths,uni)
    return mods,th,paths,rows,ep,top1,model,req,mp,receipt

def preflight(a):
    with offline_guard():
        mods,th,paths,rows,ep,top1,model,req,mp,receipt=context(a)
        # Readiness only: no synthetic selection reported or persisted.
        score(mods,th,paths,rows,ep,top1,set(),model)
        out=a.root/NAME;out.mkdir(parents=True,exist_ok=True)
        for n,x in [('REQUEST.json',req),('CANDIDATE_MAP.json',mp)]:
            p=out/n
            if p.exists():need(p.read_bytes()==dump(x),'REQUEST_DRIFT')
            else:write(p,x)
        seal={'status':'READY_FOR_ONE_GRAPH_OFF_SIP_DEVELOPMENT_POST','task':TASK,'parent':PARENT,'graph_mode':'OFF_EXPLICIT_DEVELOPMENT_TRANSFER','historical_R039_graph_mode':'ON_DIFFERENT_PILOT','request_sha256':sha(out/'REQUEST.json'),'map_sha256':sha(out/'CANDIDATE_MAP.json'),'v5_sha256':V5_SHA,'history_receipt_sha256':sha(a.root/'T11_DJ13658_PARENT_HISTORY_V2_20261124'/'HISTORY_RECEIPT.json'),'model_sha256':sha(HERE/'deployment_artifact.json'),'source_hashes':PINS,'candidate_universe':801,'embedding_posts':0,'gold_read':False,'prompt_utf8_bytes':len(req['messages'][0]['content'].encode('utf8'))}
        p=out/'PREFLIGHT.json'
        if p.exists():need(load(p)==seal,'PREFLIGHT_DRIFT')
        else:write(p,seal)
        print('PREFLIGHT=PASS 801 FILES; V5 VERIFIED; FROZEN MODEL; GRAPH OFF DEVELOPMENT; NO EMBEDDING POSTS',flush=True);print('REQUEST_SHA256='+seal['request_sha256'],flush=True)
        print('SIP_ALREADY_STARTED='+str((out/'ATTEMPT_STARTED.json').exists()),flush=True)

def paid(a):
    import urllib.request, urllib.error
    out=a.root/NAME;seal=load(out/'PREFLIGHT.json');req=load(out/'REQUEST.json')
    need(a.authorized==AUTH and bool(os.environ.get('OPENROUTER_API_KEY','').strip()),'AUTH_OR_KEY');need(seal['status']=='READY_FOR_ONE_GRAPH_OFF_SIP_DEVELOPMENT_POST' and sha(out/'REQUEST.json')==seal['request_sha256'] and sha(out/'CANDIDATE_MAP.json')==seal['map_sha256'],'UNSEALED_REQUEST')
    need(req['model']==MODEL and req['provider']=={'order':[ROUTE],'allow_fallbacks':False,'require_parameters':True} and req['max_tokens']==16384 and req['temperature']==0,'ROUTE_DRIFT')
    need(not any((out/n).exists() for n in ('ATTEMPT_STARTED.json','RAW_RESPONSE.bin','HTTP_STATUS.json')),'NO_AUTO_REPOST')
    write(out/'ATTEMPT_STARTED.json',{'request_sha256':seal['request_sha256'],'max_posts':1,'task':TASK,'graph_mode':'OFF','attempt_id':'SIP_GRAPH_OFF_R1'})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    op=urllib.request.build_opener(NoRedirect())
    r=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',data=(out/'REQUEST.json').read_bytes(),headers={'Authorization':'Bearer '+os.environ['OPENROUTER_API_KEY'],'Content-Type':'application/json'},method='POST')
    try:
        with op.open(r,timeout=600) as resp:status=resp.status;raw=resp.read(8*1024*1024+1)
    except urllib.error.HTTPError as e:status=e.code;raw=e.read(8*1024*1024+1)
    except Exception as e:
        write(out/'HTTP_STATUS.json',{'status':'TRANSPORT_UNKNOWN_NO_REPOST','error_type':type(e).__name__});return 29
    with (out/'RAW_RESPONSE.bin').open('xb') as f:f.write(raw)
    write(out/'HTTP_STATUS.json',{'status':status,'response_sha256':sha(out/'RAW_RESPONSE.bin'),'response_bytes':len(raw)})
    print('SIP_HTTP_STATUS='+str(status),flush=True);return 0 if status==200 else 29

def validate_response(body,p1,mp):
    need(body.get('model')==MODEL and body.get('provider')=='DeepInfra','RESPONSE_ROUTE')
    usage=body.get('usage');need(isinstance(usage,dict),'USAGE_MISSING')
    need(all(type(usage.get(k)) is int and usage[k]>=0 for k in ('prompt_tokens','completion_tokens','total_tokens')) and type(usage.get('cost')) in (int,float) and math.isfinite(usage['cost']) and usage['cost']>=0,'USAGE_INVALID')
    choices=body.get('choices');need(isinstance(choices,list) and len(choices)==1 and choices[0].get('finish_reason')=='stop','TRUNCATED_OR_BAD_CHOICE')
    content=choices[0]['message']['content'];need(isinstance(content,str) and bool(content.strip()),'EMPTY_CONTENT')
    def unique(pairs):
        result={}
        for k,v in pairs:need(k not in result,'DUPLICATE_JSON_KEY');result[k]=v
        return result
    v=p1.validate_p1_sparse(json.loads(content,object_pairs_hook=unique),candidate_count=len(mp));need(v['valid'],'SIP_SCHEMA_REJECTED')
    ids=v['decoded_write_set_ids'];need(len(set(ids))==len(ids) and all(type(i) is int and i in mp for i in ids),'SIP_DECODE_IDS')
    return {mp[i] for i in ids},usage

def finalize(a):
    out=a.root/NAME;session=out/'handoffs'/uuid.uuid4().hex[:12];session.mkdir(parents=True)
    summary={'status':'STOP','task':TASK,'embedding_posts':0,'repair_e2e':'NOT_RUN','gold_read':False,'graph_mode':'OFF_EXPLICIT_DEVELOPMENT_TRANSFER','confirmatory_claim':False}
    try:
        with offline_guard():
            mods,th,paths,rows,ep,top1,model,req,mp,receipt=context(a);seal=load(out/'PREFLIGHT.json')
            need(dump(req)==(out/'REQUEST.json').read_bytes() and dump(mp)==(out/'CANDIDATE_MAP.json').read_bytes() and sha(out/'REQUEST.json')==seal['request_sha256'] and sha(a.root/'T11_DJ13658_PARENT_HISTORY_V2_20261124'/'HISTORY_RECEIPT.json')==seal['history_receipt_sha256'],'POST_PREFLIGHT_DRIFT')
            status=load(out/'HTTP_STATUS.json');need(status['status']==200 and sha(out/'RAW_RESPONSE.bin')==status['response_sha256'],'NO_VALID_HTTP200')
            raw=out/'RAW_RESPONSE.bin';need(raw.stat().st_size<=8*1024*1024,'RESPONSE_OVERSIZE')
            sparse,usage=validate_response(load(raw),mods['p1_evaluation'],mp);write(session/'SIP_RESULT.json',{'sparse_files':sorted(sparse),'usage':usage,'request_sha256':seal['request_sha256'],'response_sha256':status['response_sha256']})
            result=score(mods,th,paths,rows,ep,top1,sparse,model);result.update({'task':TASK,'parent':PARENT,'threshold':model['threshold'],'frozen_model_sha256':seal['model_sha256'],'status':'RMCSS_DJANGO_GRAPH_OFF_DEVELOPMENT_SELECTION','gold_read':False,'repair_e2e':'NOT_RUN'})
            write(session/'RMCSS_SELECTION.json',result);summary.update({'status':'SIP_AND_RMCSS_COMPLETE_DEVELOPMENT','sip_files':len(sparse),'selected_files':len(result['selected_files']),'candidate_count':result['candidate_count'],'sip_api_cost':usage['cost'],'new_embedding_posts':0})
    except Exception as exc:
        summary['error_type']=type(exc).__name__;summary['safe_stop']=str(exc) if str(exc).startswith('STOP_') and len(str(exc))<150 else 'STOP_REDACTED_RUNTIME_ERROR'
        import traceback
        summary['frames']=[{'file':Path(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(exc.__traceback__)];
        if isinstance(exc,ModuleNotFoundError):summary['missing_module']=exc.name
    write(session/'HANDOFF_SUMMARY.json',summary)
    dest=a.download/f'{NAME}_SAFE_RESULT_{session.name}.zip'
    with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
        for p in session.glob('*.json'):z.write(p,p.name)
        for n in ('PREFLIGHT.json','ATTEMPT_STARTED.json','HTTP_STATUS.json'):
            if (out/n).is_file():z.write(out/n,n)
    print('SAFE_RESULT='+str(dest)+' SHA256='+sha(dest),flush=True);print(summary,flush=True)
    return 0 if summary['status'].startswith('SIP_AND_RMCSS_COMPLETE') else 29

def main():
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=('preflight','paid','finalize'),required=True);p.add_argument('--authorized',default='')
    for n in ('repo','src','root','download'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    try:
        if a.mode=='preflight':preflight(a);return 0
        return paid(a) if a.mode=='paid' else finalize(a)
    except Exception as e:
        import traceback
        print({'error_type':type(e).__name__,'safe_stop':str(e) if str(e).startswith('STOP_') and len(str(e))<150 else 'STOP_REDACTED_RUNTIME_ERROR','frames':[{'file':Path(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(e.__traceback__)],'missing_module':getattr(e,'name',None) if isinstance(e,ModuleNotFoundError) else None},flush=True);return 29
if __name__=='__main__':sys.exit(main())
