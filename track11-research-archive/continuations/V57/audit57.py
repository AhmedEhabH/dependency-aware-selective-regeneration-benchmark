"""Offline raw receipt audit and frozen selector interface discovery; no scoring or dispatch."""
import argparse, ast, hashlib, json, math, os, re, socket, statistics, sys, time, uuid, zipfile
from decimal import Decimal as D
from pathlib import Path as P
from unittest.mock import patch
H=P(__file__).resolve().parent
NAME='T11_V57_RQ3_SIP_RECEIPT_AUDIT'
PIN56='0c2a78a992682758ba0df4aaf3f57bfe0a4a56f2d3b3906ba665bed001e81418'
MAN56='58c5db4722ce6d1c0510c38d822ba82760ed5394a66a6603f49e3658cc329b97'
PIN55='4c5e743fa748fdc3e896995d028faa8f479486c7a5161226591039373d81d9ff'
SEAL55='65c83ef57a09256af368509638e734652c84d491df4bf26494c8dcd206989dfb'
AUTH='AUTHORIZE_V57_LOCAL_RECEIPT_AUDIT_NO_PAID_CALLS'

def need(ok,msg):
    if not ok: raise RuntimeError('STOP_'+msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def hf(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
def pin(p,h): need(p.is_file() and not p.is_symlink() and hf(p)==h,'HASH_DRIFT')
def read(p): return json.loads(p.read_bytes())
def put(p,x):
    with p.open('xb') as f:
        f.write(json.dumps(x,sort_keys=True,indent=2,allow_nan=False).encode()); f.flush(); os.fsync(f.fileno())
def load(p,h):
    pin(p,h)
    with zipfile.ZipFile(p) as z:
        need(z.namelist()==['REPORT.json'] and z.testzip() is None,'ZIP');return json.loads(z.read('REPORT.json'))
def report_check(r):
    need(r['status']=='V56_SIP_COMPLETE_EXPLORATORY_BILLING_PENDING' and r['mode']=='paid' and r['source_v55_sha256']==PIN55 and r['offline_seal_sha256']==SEAL55,'SOURCE_STATE')
    need(all(r[k]==19 for k in ('accepted_sip_requests','new_model_posts','new_sip_posts')) and all(r[k]==0 for k in ('unsent_count','new_embedding_posts','new_repair_posts','new_image_pulls','new_behavioral_test_runs')) and all(r[k] is False for k in ('gold_read','confirmatory','billing_complete','automatic_retry','fallback')) and D(r['unresolved_attempt_guard_usd'])==0,'SOURCE_COUNTS')
    need(D(r['planning_cap_usd'])==D('.60') and D(r['historical_guard_usd'])==D('.5305978'),'BUDGET')
    rows=r['attempt_receipts'];need([x['ordinal'] for x in rows]==list(range(1,20)),'ORDER')
    ids=set(); costs=[]; tokens=[0,0,0]; sizes=[]
    for x in rows:
        t=x['normalized_telemetry'];u=x['usage'];cost=D(x['reported_cost_usd']);rid=t['response_id']
        need(x['accepted'] is True and x['http']==200 and t['reported_model']=='qwen/qwen3-coder' and t['reported_provider']=='DeepInfra' and t['finish_reason']=='stop' and isinstance(rid,str) and bool(rid) and rid not in ids,'ROUTE_OR_ID')
        ids.add(rid); a,b,c=(u[k] for k in ('prompt_tokens','completion_tokens','total_tokens'))
        need(all(type(v) is int and v>=0 for v in (a,b,c)) and c==a+b and b<=16384 and [a,b,c]==[t['input_tokens'],t['output_tokens'],t['total_tokens']] and u==t['provider_reported_usage'],'TOKENS')
        need(cost==D(str(u['cost']))==D(str(t['cost_usd']))==D(a)*D('.0000003')+D(b)*D('.000001'),'COST')
        need(all(re.fullmatch('[0-9a-f]{64}',x[k]) for k in ('request_sha256','response_sha256','transport_sha256','accepted_sha256')),'HASH_FORMAT')
        need(type(x['sip_files']) is int and x['sip_files']>0,'SIP_COUNT');sizes.append(x['sip_files']);costs.append(cost);tokens=[i+j for i,j in zip(tokens,(a,b,c))]
    need(sum(costs)==D(r['known_cost_usd'])==D('.0796349') and tokens==[246833,5585,252418] and sum(sizes)==25,'TOTALS')
    return {'accepted':19,'input_tokens':tokens[0],'output_tokens':tokens[1],'total_tokens':tokens[2],'reported_cost_usd':str(sum(costs)),'sip_file_incidences':sum(sizes),'sip_scope_histogram':{str(k):sizes.count(k) for k in sorted(set(sizes))}}
def manifest(k,h):
    pin(k/'SHA256SUMS.txt',h); seen=set()
    for line in (k/'SHA256SUMS.txt').read_text().splitlines():
        m=re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9_.-]+)',line);need(m is not None and m[2] not in seen,'MANIFEST');pin(k/m[2],m[1]);seen.add(m[2])
    return seen
def offline(*a,**k): raise RuntimeError('STOP_OFFLINE_NETWORK')
def verify_one(v,r6,p1,tm,s,folder,mp,d,x):
    need(not d.is_symlink() and {f.name for f in d.iterdir()}=={'ATTEMPT_STARTED.json','RAW_RESPONSE.bin','TRANSPORT.json','ACCEPTED.json'},'GROUP_LAYOUT')
    j=x['ordinal']; pin(folder/'SIP_REQUEST.json',s['request_sha256']);need(x['request_sha256']==s['request_sha256'],'REQUEST_JOIN')
    lock=d/'ATTEMPT_STARTED.json';need(lock.is_file() and not lock.is_symlink() and read(lock)=={'ordinal':j,'request_sha256':s['request_sha256'],'offline_seal_sha256':SEAL55,'max_posts':1},'ATTEMPT_LOCK')
    raw=d/'RAW_RESPONSE.bin';tr=d/'TRANSPORT.json';acc=d/'ACCEPTED.json'
    for f,k in [(raw,'response_sha256'),(tr,'transport_sha256'),(acc,'accepted_sha256')]: pin(f,x[k])
    t=read(tr);need(t==x['transport'] and t['http']==200 and t['response_sha256']==hf(raw) and t['request_bytes']==(folder/'SIP_REQUEST.json').stat().st_size and t['response_bytes']==raw.stat().st_size,'TRANSPORT_JOIN')
    obj=read(raw);u,c=v.usage(obj);selected,verified=r6.validate_response(obj,p1,mp);need(u==verified==x['usage'] and c==D(x['reported_cost_usd']) and tm.normalized(obj,t)==x['normalized_telemetry'],'RAW_USAGE')
    a=read(acc);expected={k:w for k,w in x.items() if k!='accepted_sha256'};expected['selected_files']=sorted(selected)
    need(a==expected and len(selected)==x['sip_files'] and set(selected)<=set(mp.values()),'ACCEPTED_JOIN')
    return {'ordinal':j,'accepted_sha256':hf(acc),'sip_files':len(selected)}
def interfaces(k):
    result={}
    for name in ('run_v6.py','offline20.py','signals35.py'):
        f=k/name;tree=ast.parse(f.read_text(encoding='utf-8-sig')); funcs=[]
        for n in tree.body:
            if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):
                funcs.append({'name':n.name,'positional':[a.arg for a in n.args.posonlyargs+n.args.args],'keyword_only':[a.arg for a in n.args.kwonlyargs],'vararg':n.args.vararg.arg if n.args.vararg else None,'kwarg':n.args.kwarg.arg if n.args.kwarg else None,'line':n.lineno})
        result[name]={'sha256':hf(f),'functions':funcs}
    return result

def main(a):
    start=time.perf_counter();cpu=time.process_time();rid=uuid.uuid4().hex[:12];out=a.wp2/'audit_results'/NAME/rid;out.mkdir(parents=True,exist_ok=False)
    rep={'status':'STOP_REVIEW','source_v56_sha256':PIN56,'source_v55_sha256':PIN55,'offline_seal_sha256':SEAL55,'raw_receipts_verified':0,'new_model_posts':0,'new_repair_posts':0,'new_embedding_posts':0,'new_sip_posts':0,'new_behavioral_test_runs':0,'new_image_pulls':0,'scoring_executed':False,'dispatch_authorized':False,'confirmatory':False,'billing_complete':False,'gold_read':False};tm=None
    try:
        need(not os.environ.get('OPENROUTER_API_KEY') and not sys.flags.optimize,'KEY_OR_OPTIMIZE');r=load(a.v56,PIN56);rep['report_totals']=report_check(r)
        k=a.wp2/'kits'/'T11_V56_RQ3_SIP_ACQUISITION';seen=manifest(k,MAN56);need('acquire56.py' in seen,'ACQUIRE56_PIN');sys.path.insert(0,str(k))
        need(input('Type '+AUTH+' or ENTER to stop: ').strip()==AUTH,'OWNER_NOT_APPROVED')
        with patch.object(socket.socket,'connect',offline),patch.object(socket.socket,'connect_ex',offline),patch.object(socket,'create_connection',offline):
            import acquire56 as v
            need(P(v.__file__).resolve().parent==k.resolve(),'IMPORT56');vv,aa,p,tm=v.deps(a.wp2);queue,rr,r6,p1=v.inputs(a.wp2,a.v55,vv,aa,p)
            base=a.wp2/'audit_results'/v.NAME/'b4a1c2a6c216';need(not base.is_symlink(),'BASE_SYMLINK')
            need(read(base/'AUTHORIZATION.json')=={'authorization':v.AUTH,'cap_usd':str(v.CAP),'source_sha256':PIN55,'offline_seal_sha256':SEAL55,'max_posts':19},'AUTH_JOIN')
            need(read(base/'ENDPOINT_CHECK.json')==r['endpoint'],'ENDPOINT_JOIN');et=read(base/'ENDPOINT_TRANSPORT.json');need(et['http']==200,'ENDPOINT_HTTP');need(vv.endpoint(read(base/'ENDPOINT_RAW.json')['data'],[s for s,_,_ in queue])==r['endpoint'],'ENDPOINT_CONTRACT')
            groups=base/'groups';need(not groups.is_symlink() and {d.name for d in groups.iterdir()}=={f'{j:02d}' for j in range(1,20)},'GROUPS');private=[]
            for (s,folder,mp),x in zip(queue,r['attempt_receipts'],strict=True):
                private.append(verify_one(v,r6,p1,tm,s,folder,mp,groups/f"{x['ordinal']:02d}",x));rep['raw_receipts_verified']+=1;print('RAW_RECEIPT_VERIFIED='+str(rep['raw_receipts_verified'])+'/19',flush=True)
            need(rep['raw_receipts_verified']==19,'FINAL_COUNT');harness,*_=p.deps(a.wp2);rep['selector_interfaces']=interfaces(harness)
            put(out/'PRIVATE_RECEIPT_AUDIT_SEAL.json',{'source_v56_sha256':PIN56,'offline_seal_sha256':SEAL55,'receipts':private,'scoring_executed':False,'dispatch_authorized':False});rep['receipt_audit_seal_sha256']=hf(out/'PRIVATE_RECEIPT_AUDIT_SEAL.json');rep['status']='V57_RAW_RECEIPTS_VERIFIED_SCORING_PENDING'
    except Exception as e:
        msg=str(e);rep['stop']=msg if re.fullmatch(r'STOP_[A-Za-z0-9_.-]+',msg) else type(e).__name__
    rep.update(wall_seconds=time.perf_counter()-start,client_cpu_seconds=time.process_time()-cpu,client_process_resources=tm.process_resources() if tm else None);put(out/'REPORT.json',rep)
    z=a.download/(NAME+'_SAFE_RESULT_'+rid+'.zip')
    with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',json.dumps(rep,sort_keys=True,indent=2,allow_nan=False))
    for k in ('status','stop','raw_receipts_verified','new_model_posts','scoring_executed'): print(k.upper()+'='+str(rep.get(k,'NONE')))
    print('SAFE_RESULT='+str(z)+' SHA256='+hf(z));return 0 if rep['status']=='V57_RAW_RECEIPTS_VERIFIED_SCORING_PENDING' else 57
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=P,required=True);ap.add_argument('--v56',type=P,required=True);ap.add_argument('--v55',type=P,required=True);ap.add_argument('--download',type=P,required=True);raise SystemExit(main(ap.parse_args()))
