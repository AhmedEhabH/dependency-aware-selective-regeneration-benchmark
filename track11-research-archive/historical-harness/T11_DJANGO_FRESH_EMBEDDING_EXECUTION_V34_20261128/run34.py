"""V34: exact V31 sealed embeddings only, V33 exploratory amendment. No evaluator access."""
import argparse, json, os, re, sys, time, zipfile, math, collections
from pathlib import Path
from decimal import Decimal
import run19 as r
import gate32 as g
H=Path(__file__).resolve().parent
NAME=H.name
AUTH='AUTHORIZE_V34_204_SEALED_EMBEDDINGS_ONLY'
V33='4bf9ace458effb6f6f6dbed359aca21b5fb50229a0bf70706ad4511611c9006f'
PROTOCOL='d3dbf1e41c495ab6196138143032548d92e0e3fdd3c760d68a678ddc1e79f131'
SEAL='222c18638cc8d827f5f27d442ba510b0f1a610aac2be62080546daaac40634ab'
RATE=r.RATE
MAX_CAP=Decimal('0.10')

def need(x,s):r.need(x,s)
def chain():
    a,b=g.receipt(31); g.pin(H/'V33_SAFE.zip',V33)
    with zipfile.ZipFile(H/'V33_SAFE.zip') as z:
        need(z.testzip() is None and set(z.namelist())=={'REPORT.json','PROTOCOL_FREEZE.json'},'V33_ARCHIVE'); rb=z.read('REPORT.json'); pb=z.read('PROTOCOL_FREEZE.json')
    v=json.loads(rb); p=json.loads(pb)
    need(r.sha(pb)==PROTOCOL==v['protocol_sha256'] and v['status']=='EXPLORATORY_PROTOCOL_FROZEN_EMBEDDING_DISPATCH_NOT_AUTHORIZED' and p['status']=='EXPLORATORY_PROTOCOL_FROZEN','PROTOCOL')
    need(v['owner_local_acceptance']==p['owner_local_acceptance']=='ACCEPT_V33_EXPLORATORY_NO_HUMAN_REVIEW_NO_PAID_CALLS' and not v['dispatch_authorized'] and not p['dispatch_authorized'] and not p['confirmatory'] and p['human_review_status']=='NOT_PERFORMED','AMENDMENT')
    need(p['cohort_ids']==g.IDS and p['sealed_embedding_plan_sha256']==a['sealed_plan_sha256']==SEAL and p['prep_roster_sha256']==a['prep_roster_sha256'],'CHAIN')
    e=p['phase1']['embedding'];need(e['model']==r.MODEL and e['provider']==r.PROVIDER and e['fallback'] is False and e['dimension']==4096 and e['sealed_requests']==204 and e['code_requests']==186 and e['query_requests']==18 and e['proposed_budget_usd']=='0.10','PROTOCOL_EMBEDDING')
    return a,b,rb,p

def verify_cache(plan):
    by=collections.defaultdict(list)
    for k,e in plan['cached_unit_sources'].items():by[e['vector_file']].append((k,e))
    for path,rows in by.items():
        f=Path(path); h=r.hf(f);need(all(e['vector_sha256']==h for k,e in rows),'CACHE_FILE_DRIFT');o=r.load(f);ks=o['unit_hashes'];vs=o['vectors'];need(len(ks)==len(vs),'CACHE_SHAPE')
        for k,e in rows:
            j=e['row'];need(type(j)is int and 0<=j<len(ks) and ks[j]==k and valid_vector(vs[j]),'CACHE_ROW_DRIFT')
    return len(plan['cached_unit_sources'])

def valid_vector(v):return isinstance(v,list) and len(v)==4096 and all(type(x) in (int,float) and math.isfinite(x) for x in v) and any(x!=0 for x in v)

def preflight(wp):
    a,b,rb,p=chain(); root=wp/'audit_results'/'T11_DJANGO_FRESH_REUSE_PREFLIGHT_V31_20261128'/'a65f97b206d0'; fr=wp/'audit_results'/'T11_DJANGO_EXPLORATORY_PROTOCOL_V33_20261128'/'f3b44675b059'
    g.pin(root/'REPORT.json',r.sha(b));g.pin(fr/'REPORT.json',r.sha(rb));g.pin(fr/'PROTOCOL_FREEZE.json',PROTOCOL)
    need(g.verify_plan(root,a)==204,'REQUESTS');seal=r.load(root/'SEALED_PLAN.json');plan=r.load(root/'PRIVATE_PLAN.json')
    need(len(plan['cached_unit_sources'])==18274 and len(plan['missing_unit_utf8_lengths'])==1708 and seal['local_code_tokens']+seal['local_query_tokens']==2398012,'COUNTS')
    return root,seal,plan

def receipt(base,s):
    d=base/'groups'/s['id']
    if not d.exists():return None
    # Any started but unaccepted request, including a crash, blocks the entire run.
    need(d.is_dir() and all((d/f).is_file() for f in ('ATTEMPT_STARTED.json','HTTP_STATUS.json','RAW_RESPONSE.bin','PRIVATE_UNIT_VECTORS.json','ACCEPTED.json')),'UNRESOLVED_ATTEMPT_NO_REPLAY')
    lock=r.load(d/'ATTEMPT_STARTED.json');a=r.load(d/'ACCEPTED.json');http=r.load(d/'HTTP_STATUS.json');raw=(d/'RAW_RESPONSE.bin').read_bytes();v,u=r.validate(raw,s);f=d/'PRIVATE_UNIT_VECTORS.json'
    need(lock=={'id':s['id'],'request_sha256':s['request_sha256'],'protocol_sha256':PROTOCOL,'max_posts':1} and http['status']==200,'ATTEMPT_DRIFT')
    need(all(a.get(k)==x for k,x in s.items()) and a['usage']==u and a['response_sha256']==r.sha(raw) and a['vectors_file_sha256']==r.hf(f) and r.load(f)=={'unit_hashes':s['keys'],'vectors':v},'RECEIPT_DRIFT');return a

def guard(s):return Decimal(s['local_tokens']+16*len(s['keys']))*RATE

def collect(base,specs,report):
    groups=base/'groups';groups.mkdir(exist_ok=True);need({x.name for x in groups.iterdir()}<={s['id'] for s in specs},'UNEXPECTED_GROUP')
    done=[];todo=[];unknown=[]
    for s in specs:
        try:a=receipt(base,s)
        except Exception:unknown.append(s['id']);continue
        (done if a is not None else todo).append(a if a is not None else s)
    report.update(accepted_groups=len(done),accepted_new_code_units=sum(len(x['keys']) for x in done if x['kind']=='CODE'),accepted_query_vectors=sum(len(x['keys']) for x in done if x['kind']=='QUERY'),known_total_embedding_cost_usd=str(sum((Decimal(x['usage']['cost_usd']) for x in done),Decimal(0))),known_accepted_prompt_tokens=sum(x['usage']['prompt_tokens'] for x in done),known_accepted_total_tokens=sum(x['usage']['total_tokens'] for x in done),remaining_unsent_groups=len(todo),unresolved_or_invalid_groups=unknown,accepted_usage_receipts=[{'id':x['id'],'kind':x['kind'],'usage':x['usage'],'vectors_file_sha256':x['vectors_file_sha256'],'response_sha256':x['response_sha256']} for x in done])
    need(not unknown,'UNRESOLVED_ATTEMPT_NO_REPLAY');return done,todo

def execute(base,root,seal,cap,key,report,transport=r.dispatch,sleep=time.sleep):
    specs=seal['requests'];done,todo=collect(base,specs,report);cost=Decimal(report['known_total_embedding_cost_usd']);need(cap.is_finite() and 0<cap<=MAX_CAP,'CAP');need(cost+sum((guard(s) for s in todo),Decimal(0))<=cap,'BUDGET_ESTIMATE')
    for s in todo:
        need(cost+guard(s)<=cap,'BUDGET_PREPOST');b=(root/'requests'/(s['id']+'.json')).read_bytes();need(r.sha(b)==s['request_sha256'] and key.encode() not in b,'REQUEST_OR_SECRET_DRIFT');d=base/'groups'/s['id'];d.mkdir();r.put(d/'ATTEMPT_STARTED.json',{'id':s['id'],'request_sha256':s['request_sha256'],'protocol_sha256':PROTOCOL,'max_posts':1});report['new_embedding_posts']+=1
        print('POST='+s['id'],flush=True);t=time.monotonic();status,raw=transport(b,key);r.put(d/'HTTP_STATUS.json',{'status':status,'latency_sec':time.monotonic()-t});need(key.encode() not in raw,'SECRET_RESPONSE');r.write(d/'RAW_RESPONSE.bin',raw);need(status==200,'HTTP_'+str(status)+'_NO_REPLAY');v,u=r.validate(raw,s);f=d/'PRIVATE_UNIT_VECTORS.json';r.put(f,{'unit_hashes':s['keys'],'vectors':v});a={**s,'usage':u,'vectors_file_sha256':r.hf(f),'response_sha256':r.sha(raw)};r.put(d/'ACCEPTED.json',a);done.append(a);cost+=Decimal(u['cost_usd']);print('ACCEPTED='+s['id']+' KNOWN_COST_USD='+str(cost),flush=True);need(cost<=cap,'REPORTED_CAP_EXCEEDED');sleep(5)
    collect(base,specs,report);need(report['accepted_groups']==len(specs),'COVERAGE')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=Path,required=True);ap.add_argument('--download',type=Path,required=True);ap.add_argument('--execute',action='store_true');ap.add_argument('--authorization',default='');ap.add_argument('--budget',default='0');a=ap.parse_args();base=a.wp2/'audit_results'/NAME/'sealed_222c18638cc8';base.mkdir(parents=True,exist_ok=True);lock=base/'SESSION.lock';held=False;seal=None;t=time.monotonic();report={'status':'STOP_REVIEW','admission':'EXPLORATORY_ONLY','confirmatory':False,'protocol_sha256':PROTOCOL,'sealed_plan_sha256':SEAL,'local_artifacts':str(base),'new_embedding_posts':0,'new_model_posts':0,'new_sip_posts':0,'new_repair_posts':0,'new_behavioral_test_runs':0,'billing_complete':False,'human_review':'NOT_PERFORMED','semantic_test_relevance':'NOT_INDEPENDENTLY_VERIFIED','budget_note':'Historical-rate guard, not an invoice cap. Failed/unknown transport may incur unobserved charges.'}
    try:
        r.write(lock,b'V34');held=True;key=os.environ.get('OPENROUTER_API_KEY','').strip();need((a.execute and a.authorization==AUTH and bool(key)) or (not a.execute and not key),'AUTH_OR_KEY');root,seal,plan=preflight(a.wp2);report['verified_requests']=len(seal['requests']);done,todo=collect(base,seal['requests'],report)
        report['remaining_guard_usd']=str(sum((guard(s) for s in todo),Decimal(0)));report['verified_cached_code_units']=verify_cache(plan);report['cache_verification']='VECTOR_FILES_AND_ROWS'
        if a.execute:
            cap=Decimal(a.budget);report['budget_usd']=str(cap);execute(base,root,seal,cap,key,report);need(report['accepted_new_code_units']==1708 and report['accepted_query_vectors']==18,'FINAL_COUNTS');report['status']='FRESH_EMBEDDINGS_COMPLETE_EXPLORATORY_ONLY_BILLING_PENDING'
        else:report['status']='FRESH_EMBEDDINGS_PREFLIGHT_READY_NOT_AUTHORIZED'
    except BaseException as e:
        m=str(e);report['stop']=m if re.fullmatch(r'STOP_[A-Z0-9_]+',m) else type(e).__name__
        if held and seal is not None:
            try:collect(base,seal['requests'],report)
            except Exception:pass
        report['unknown_failed_attempt_cost_possible']=bool(report.get('unresolved_or_invalid_groups')) or report['new_embedding_posts']>0
    finally:
        if held:lock.unlink()
        report['wall_seconds']=time.monotonic()-t;r.NAME=NAME;r.report_zip(a,report)
    return 0 if report['status'] in ('FRESH_EMBEDDINGS_PREFLIGHT_READY_NOT_AUTHORIZED','FRESH_EMBEDDINGS_COMPLETE_EXPLORATORY_ONLY_BILLING_PENDING') else 34
if __name__=='__main__':sys.exit(main())
