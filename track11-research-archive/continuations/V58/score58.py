"""V58: immutable V57/V56 receipt joins and original V6 scoring; offline only."""
import argparse, collections, hashlib, json, math, os, re, socket, sys, time, traceback, uuid, zipfile
from pathlib import Path as P
from decimal import Decimal as D
from unittest.mock import patch
H=P(__file__).resolve().parent
NAME='T11_V58_RQ3_FROZEN_SCORING'
PIN57='a472d310e1b994abc2074c879d3f5bcb68fbe8fe1dd6ededdf5681b9ef9737c9'
MAN57='1c5e5f4f303e68ca2ebcd237d8b763fdcb38aa7206d98bf359d8b91afbabdd01'
SEAL57='30027bcf2eb1815c87a0bd3508fab7ec7004d6725096fbd2cbb9fb275ebde849'
PIN56='0c2a78a992682758ba0df4aaf3f57bfe0a4a56f2d3b3906ba665bed001e81418'
PIN55='4c5e743fa748fdc3e896995d028faa8f479486c7a5161226591039373d81d9ff'
SEAL55='65c83ef57a09256af368509638e734652c84d491df4bf26494c8dcd206989dfb'
CLASSIFIER='7e9f82bc4d0a4acba114e80000a4246cb05e9f9b01a1ca2ce3c7c0a672dc4171'
SOURCE={'run_v6.py':'5b07b8c87a560bff9e8f7064be8d69d9dad035612408e57ba0c7d5f82ff60ffc','offline20.py':'adf5766635ad51cc1fa1973553b2336b97b4b1ce6bafda9a53df7e0ceea82bdd','signals35.py':'8865b223d861b53ebbee7f5c2f6668d0b886b5ffa6821e6165fae905adbdcde8'}
AUTH='AUTHORIZE_V58_FROZEN_SCORING_19_NO_PAID_CALLS'
ARMS=('NATIVE_LIKE','SOFT','HARD_COMMON','HARD_COMPACT','ADAPTIVE_COMPACT')
def need(ok,s):
    if not ok:raise RuntimeError('STOP_'+s)
def hf(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pin(p,h):need(p.is_file() and not p.is_symlink() and hf(p)==h,'PIN_DRIFT')
def read(p):return json.loads(p.read_bytes())
def put(p,x):
    with p.open('xb') as f:f.write(json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False).encode());f.flush();os.fsync(f.fileno())
def load(p,h):
    pin(p,h)
    with zipfile.ZipFile(p) as z:
        need(z.namelist()==['REPORT.json'] and z.testzip() is None,'ZIP');return json.loads(z.read('REPORT.json'))
def check57(r):
    need(r['status']=='V57_RAW_RECEIPTS_VERIFIED_SCORING_PENDING' and r['raw_receipts_verified']==19 and r['source_v56_sha256']==PIN56 and r['source_v55_sha256']==PIN55 and r['offline_seal_sha256']==SEAL55 and r['receipt_audit_seal_sha256']==SEAL57,'V57_STATE')
    need(all(r[k] is False for k in ('scoring_executed','dispatch_authorized','confirmatory','billing_complete','gold_read')) and all(r[k]==0 for k in ('new_model_posts','new_sip_posts','new_embedding_posts','new_repair_posts','new_behavioral_test_runs','new_image_pulls')),'V57_BOUNDARY')
    need({n:x['sha256'] for n,x in r['selector_interfaces'].items()}==SOURCE,'V57_SOURCE_PINS')
    need(r['report_totals']=={'accepted':19,'input_tokens':246833,'output_tokens':5585,'total_tokens':252418,'reported_cost_usd':'0.0796349','sip_file_incidences':25,'sip_scope_histogram':{'1':16,'2':1,'3':1,'4':1}},'V57_TOTALS')
def no_net(*a,**k):raise RuntimeError('STOP_OFFLINE_NETWORK')
def read_signals(folder,mp,t,mods):
    paths=sorted(mp.values());ps=set(paths);need(len(paths)==len(ps)==t['files'],'UNIVERSE')
    rows=read(folder/'DENSE_RANKS.json');need(len(rows)==len(paths) and {r['path'] for r in rows}==ps and [r['dense_rank'] for r in rows]==list(range(1,len(paths)+1)),'RANKS')
    need(all(type(r['units']) is int and r['units']>=0 and ((r['units']==0 and r['dense_file_score'] is None) or (r['units']>0 and type(r['dense_file_score']) in (float,int) and math.isfinite(r['dense_file_score']))) for r in rows),'DENSE_VALUES')
    need(rows[0]['path']==t['dense_top1'],'TOP1')
    ep=read(folder/'EPISODIC_SIGNALS.json');top=read(folder/'COCHANGE_TOP1.json');counts=read(folder/'FILE_HISTORY_COUNTS.json');records=read(folder/'PRIVATE_PARENT_HISTORY.json')
    need(set(ep)<=ps and set(top)<=ps and set(counts)==ps and len(ep)==t['episode_files'] and len(top)==t['cochange_top1_files'] and len(records)==t['production_changing_commits'],'HISTORY_SHAPE')
    need(len({r['sha'] for r in records})==len(records) and all(set(r['paths'])&ps for r in records),'HISTORY_RECORDS')
    hist=mods['history'];th=hist.TaskHistory.__new__(hist.TaskHistory);th.repo='django';th.parent=t['parent'];th._universe=frozenset(paths);th.commits={r['sha']:hist.CommitRecord(r['sha'],r['subject'],r['body'],tuple(r['paths'])) for r in records};th.history_change_count=counts
    actual=collections.Counter(p for r in records for p in set(r['paths'])&ps);need(counts=={p:actual[p] for p in paths} and th.n_production_changing_commits()==len(records),'HISTORY_COUNTS')
    return paths,rows,ep,top,th

def scopes(paths,bm,dense,sip,selected):
    universe=set(paths); b,d,i,s=map(set,(bm,dense,sip,selected));need(len(bm)==len(b)==5 and len(dense)==len(d)==5 and len(sip)==len(i)>0 and len(selected)==len(s)>0 and all(x<=universe for x in (b,d,i,s)),'SCOPE_INVALID')
    r=b|d|i|s;route='HARD_COMPACT' if 3*len(s)>=len(r) else 'SOFT'
    policies={'NATIVE_LIKE':(r,r,False),'SOFT':(r,r,True),'HARD_COMMON':(r,s,True),'HARD_COMPACT':(s,s,True)};policies['ADAPTIVE_COMPACT']=policies[route]
    return {'BM25':sorted(b),'DENSE_K5':sorted(d),'SIP':sorted(i),'RMCSS':sorted(s),'R':sorted(r),'S':sorted(s),'adaptive_route':route,'policies':{k:{'read':sorted(v[0]),'write':sorted(v[1]),'guidance':sorted(s) if v[2] else []} for k,v in policies.items()}}
def run(a,rep,out):
    r57=load(a.v57,PIN57);check57(r57);k57=a.wp2/'kits'/'T11_V57_RQ3_SIP_RECEIPT_AUDIT';pin(k57/'SHA256SUMS.txt',MAN57)
    seen=set()
    for line in (k57/'SHA256SUMS.txt').read_text().splitlines():
        m=re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9_.-]+)',line);need(m is not None and m[2] not in seen,'V57_MANIFEST');pin(k57/m[2],m[1]);seen.add(m[2])
    need('audit57.py' in seen,'V57_AUDITOR');sys.path.insert(0,str(k57));import audit57 as audit
    need(P(audit.__file__).resolve().parent==k57.resolve(),'IMPORT57');r56=load(a.v56,PIN56);need(audit.report_check(r56)==r57['report_totals'],'V56_JOIN')
    prior=a.wp2/'audit_results'/audit.NAME/'a56faf503232';pin(prior/'PRIVATE_RECEIPT_AUDIT_SEAL.json',SEAL57);old=read(prior/'PRIVATE_RECEIPT_AUDIT_SEAL.json');need(old['source_v56_sha256']==PIN56 and old['offline_seal_sha256']==SEAL55 and old['scoring_executed'] is False and old['dispatch_authorized'] is False and [x['ordinal'] for x in old['receipts']]==list(range(1,20)),'V57_SEAL')
    k56=a.wp2/'kits'/'T11_V56_RQ3_SIP_ACQUISITION';audit.manifest(k56,audit.MAN56);sys.path.insert(0,str(k56));import acquire56 as v
    need(P(v.__file__).resolve().parent==k56.resolve(),'IMPORT56');vv,aa,p,tm=v.deps(a.wp2);queue,_,v6,p1=v.inputs(a.wp2,a.v55,vv,aa,p)
    k,*_=p.deps(a.wp2);need(P(v6.__file__).resolve()==(k/'run_v6.py').resolve(),'SELECTOR_IMPORT')
    for n,h in SOURCE.items():pin(k/n,h)
    need(audit.interfaces(k)==r57['selector_interfaces'],'INTERFACE_DRIFT');pin(k/'deployment_artifact.json',CLASSIFIER);model=v6.load_model(k/'deployment_artifact.json');need(D(str(model['threshold']))==D('.20'),'THRESHOLD')
    mods=v6.source_modules(a.wp2/'active'/'d7-r4-integration'/'src');root=a.wp2/'audit_results'/vv.NAME/'b4a1c2a6c216';pin(root/'OFFLINE_SEAL_LOCAL.json',SEAL55);seal=read(root/'OFFLINE_SEAL_LOCAL.json');need(seal['graph_mode']=='OFF' and seal['classifier_sha256']==CLASSIFIER,'GRAPH_CLASSIFIER')
    base=a.wp2/'audit_results'/v.NAME/'b4a1c2a6c216';groups=base/'groups';need(not groups.is_symlink() and {f.name for f in groups.iterdir()}=={f'{j:02d}' for j in range(1,20)},'GROUPS')
    # Recheck all receipts and original sealed signals before scoring any task.
    for j,((s,folder,mp),x,oldrec) in enumerate(zip(queue,r56['attempt_receipts'],old['receipts'],strict=True),1):
        need(audit.verify_one(v,v6,p1,tm,s,folder,mp,groups/f'{j:02d}',x)==oldrec,'RAW_JOIN');rep['raw_receipts_reverified']+=1
    need(rep['raw_receipts_reverified']==19,'AUDIT_COUNT')
    private=[];rep['scoring_executed']=True
    for j,((spec,folder,mp),t) in enumerate(zip(queue,seal['tasks'],strict=True),1):
        st=time.perf_counter();cpu=time.process_time();need(spec['instance_id']==t['instance_id'],'TASK_JOIN')
        for n,h in t['files_sha256'].items():pin(folder/n,h)
        paths,rows,ep,top,th=read_signals(folder,mp,t,mods);sparse=read(groups/f'{j:02d}'/'ACCEPTED.json')['selected_files'];need(set(sparse)<=set(paths),'SIP_SCOPE')
        result=v6.score(mods,th,paths,rows,ep,top,set(sparse),model)
        # score() uses a constant internal case label, but handles exactly one case at a time. No label is published.
        need(result['sparse_files']==sorted(sparse) and result['candidate_count']==len(result['details']) and all(x['path'] in set(paths) and x['decision'] in ('KEEP','DROP','ADD','NOT_SELECTED') for x in result['details']) and sorted(x['path'] for x in result['details'] if x['decision'] in ('KEEP','ADD'))==result['selected_files'],'SCORE_RESULT')
        sc=scopes(paths,t['bm25_top5'],[x['path'] for x in rows[:5]],sparse,result['selected_files']);f=out/f'{j:02d}';f.mkdir();put(f/'PRIVATE_SCORE.json',result);put(f/'PRIVATE_SCOPES.json',sc)
        uni=read(folder/'CANDIDATE_UNIVERSE.json');sizes={x['path']:int(x['bytes']) for x in uni};need(set(sizes)==set(paths),'SOURCE_BYTES')
        private.append({'ordinal':j,'instance_id':t['instance_id'],'parent':t['parent'],'score_sha256':hf(f/'PRIVATE_SCORE.json'),'scopes_sha256':hf(f/'PRIVATE_SCOPES.json'),'sip_receipt_sha256':old['receipts'][j-1]['accepted_sha256']})
        rep['tasks'].append({'ordinal':j,'universe_files':len(paths),'bm25_files':5,'dense_files':5,'sip_files':len(sparse),'candidate_count':result['candidate_count'],'S_files':len(sc['S']),'R_files':len(sc['R']),'S_source_bytes':sum(sizes[x] for x in sc['S']),'R_source_bytes':sum(sizes[x] for x in sc['R']),'adaptive_route':sc['adaptive_route'],'decision_counts':dict(collections.Counter(x['decision'] for x in result['details'])),'wall_seconds':time.perf_counter()-st,'client_cpu_seconds':time.process_time()-cpu});rep['scored_tasks']+=1;print(f'SCORED={j}/19',flush=True)
    need(rep['scored_tasks']==19,'FINAL_COUNT');put(out/'PRIVATE_SCORING_SEAL.json',{'source_v57_sha256':PIN57,'receipt_audit_seal_sha256':SEAL57,'offline_seal_sha256':SEAL55,'classifier_sha256':CLASSIFIER,'source_pins':SOURCE,'threshold':'0.20','graph_mode':'OFF','adaptive_rule':'3*S>=R','tasks':private,'dispatch_authorized':False,'repair_requests_sealed':False});rep['scoring_seal_sha256']=hf(out/'PRIVATE_SCORING_SEAL.json');rep['aggregate']={k:sum(x[k] for x in rep['tasks']) for k in ('S_files','R_files','S_source_bytes','R_source_bytes','sip_files','candidate_count')};rep['adaptive_counts']={k:sum(x['adaptive_route']==k for x in rep['tasks']) for k in ('HARD_COMPACT','SOFT')};rep['potential_repair_requests_per_model']=95;rep['status']='V58_FROZEN_SCOPES_COMPLETE_REPAIR_PREFLIGHT_PENDING';return tm

def main(a):
    st=time.perf_counter();cpu=time.process_time();rid=uuid.uuid4().hex[:12];out=a.wp2/'audit_results'/NAME/rid;out.mkdir(parents=True,exist_ok=False);rep={'status':'STOP_REVIEW','source_v57_sha256':PIN57,'receipt_audit_seal_sha256':SEAL57,'scored_tasks':0,'raw_receipts_reverified':0,'scoring_executed':False,'dispatch_authorized':False,'repair_requests_sealed':False,'billing_complete':False,'confirmatory':False,'gold_read':False,'new_model_posts':0,'new_embedding_posts':0,'new_sip_posts':0,'new_repair_posts':0,'new_behavioral_test_runs':0,'new_image_pulls':0,'tasks':[]};tm=None
    try:
        need(not os.environ.get('OPENROUTER_API_KEY') and not sys.flags.optimize,'KEY_OR_OPTIMIZE');check57(load(a.v57,PIN57));need(input('Type '+AUTH+' or ENTER to stop: ').strip()==AUTH,'OWNER_NOT_APPROVED');os.environ.update(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_ALLOW_PROTOCOL='')
        with patch.object(socket.socket,'connect',no_net),patch.object(socket.socket,'connect_ex',no_net),patch.object(socket,'create_connection',no_net):tm=run(a,rep,out)
    except Exception as e:
        rep['stop']=str(e) if re.fullmatch(r'STOP_[A-Za-z0-9_.-]+',str(e)) else type(e).__name__;rep['frames']=[{'file':P(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(e.__traceback__)]
    rep.update(wall_seconds=time.perf_counter()-st,client_cpu_seconds=time.process_time()-cpu,client_process_resources=tm.process_resources() if tm else None);put(out/'REPORT.json',rep);z=a.download/(NAME+'_SAFE_RESULT_'+rid+'.zip')
    with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',json.dumps(rep,sort_keys=True,indent=2,allow_nan=False))
    for key in ('status','stop','raw_receipts_reverified','scored_tasks','new_model_posts','adaptive_counts','aggregate'):print(key.upper()+'='+str(rep.get(key,'NONE')))
    print('SAFE_RESULT='+str(z)+' SHA256='+hf(z));return 0 if rep['status'].startswith('V58_FROZEN_SCOPES_COMPLETE') else 58
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=P,required=True);ap.add_argument('--v57',type=P,required=True);ap.add_argument('--v56',type=P,required=True);ap.add_argument('--v55',type=P,required=True);ap.add_argument('--download',type=P,required=True);raise SystemExit(main(ap.parse_args()))
