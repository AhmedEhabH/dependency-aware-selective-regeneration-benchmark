"""Offline custody and independent-review receipt gate. No model or network code."""
import argparse, collections, datetime, hashlib, json, os, re, sys, uuid, zipfile
from pathlib import Path
H=Path(__file__).resolve().parent; NAME=H.name
PINS={29:'df53ae419356da79d57cadd180b545ac57eeae5bc8fee6eea666832549a934eb',30:'c8d4d37565cfbbd242bc576e0372082d6f9d1622744cd7fe5b90ff3ede805455',31:'2be4897088e6c529ca873d818287da296e56cb4938a9082d2bc8595984c3033d'}
IDS=['django__django-'+s for s in '16082 11815 13807 12419 12308 11400 10973 15103 16595 14725 11138 14787 13933 14376 14771 14631 14311 14608'.split()]
DECL='I independently reviewed the evaluator evidence and did not develop or tune the selector or generator for this study.'
def need(v,tag):
    if not v: raise RuntimeError('STOP_'+tag)
def sha(b):return hashlib.sha256(b).hexdigest()
def hf(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def pin(p,h):need(p.is_file() and hf(p)==h,'PIN_'+p.name)
def load(p):return json.loads(p.read_bytes())
def canonical(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def put(p,o):
    with p.open('xb') as f:f.write(json.dumps(o,indent=2,ensure_ascii=False,allow_nan=False).encode());f.flush();os.fsync(f.fileno())
def receipt(n):
    f=H/f'V{n}_SAFE.zip';pin(f,PINS[n])
    with zipfile.ZipFile(f) as z:
        need(z.namelist()==['REPORT.json'] and z.testzip() is None,'ZIP'); b=z.read('REPORT.json')
    return json.loads(b),b
def verify_plan(root,r):
    pin(root/'PRIVATE_PLAN.json',r['private_plan_sha256']);pin(root/'SEALED_PLAN.json',r['sealed_plan_sha256']);p=load(root/'PRIVATE_PLAN.json');s=load(root/'SEALED_PLAN.json')
    need(p['status']=='PLANNING_ONLY_NOT_AUTHORIZED' and s['status']=='SEALED_NOT_AUTHORIZED' and s['dispatch_authorized'] is False and s['independent_test_review']=='PENDING','PLAN_STATUS')
    need(p['prep_roster_sha256']==s['prep_roster_sha256']==r['prep_roster_sha256'] and s['plan_sha256']==r['private_plan_sha256'] and s['source_v30_sha256']==PINS[30],'PLAN_LINK')
    need(p['model']==s['model']=='qwen/qwen3-embedding-8b' and p['provider']==s['provider']=='DeepInfra' and p['dimension']==4096 and p['allow_fallbacks'] is False and s['no_fallback'] is True,'PLAN_ROUTE')
    need(set(p['maps'])==set(IDS) and set(p['query_requests'])==set(IDS),'PLAN_COHORT')
    hits=p['cached_unit_sources'];missing=p['missing_unit_utf8_lengths'];need(not set(hits)&set(missing) and len(hits)==r['unique_cache_hits'] and len(missing)==r['unique_missing_code_units'],'CACHE_COUNTS')
    allkeys=set(k for m in p['maps'].values() for f in m['files'].values() for k in f['units']);need(allkeys==set(hits)|set(missing),'UNIT_COVERAGE')
    specs=s['requests'];expected=[f'C{x:04d}' for x in range(1,r['code_calls']+1)]+[f'Q{x:02d}' for x in range(1,r['query_calls']+1)]
    need([v['id'] for v in specs]==expected and {f.name for f in (root/'requests').iterdir()}=={x+'.json' for x in expected},'REQUEST_SET')
    code=[];queries=[];counts=collections.Counter();tokens=collections.Counter()
    for v in specs:
        f=root/'requests'/(v['id']+'.json');pin(f,v['request_sha256']);b=f.read_bytes();d=json.loads(b)
        need(len(b)==v['bytes'] and canonical(d)==b and set(d)=={'model','provider','encoding_format','input'} and d['model']==p['model'] and d['provider']=={'order':['DeepInfra'],'allow_fallbacks':False} and d['encoding_format']=='float','REQUEST_CONTRACT')
        k=v['keys'];texts=d['input'];kind=v['kind'];need(kind in ('CODE','QUERY') and len(k)==len(texts)>0 and all(isinstance(t,str) for t in texts) and type(v['local_tokens']) is int and 0<v['local_tokens']<=32760,'REQUEST_CONTENT')
        if kind=='CODE':
            need(v['id'].startswith('C') and all(sha(t.encode())==a and len(t.encode())==missing.get(a) for a,t in zip(k,texts)),'CODE_CONTENT');code.extend(k)
        else:
            need(v['id'].startswith('Q') and len(k)==1 and k[0] in p['query_requests'] and p['query_requests'][k[0]]=={'sha256':sha(texts[0].encode()),'bytes':len(texts[0].encode())},'QUERY_CONTENT');queries.extend(k)
        counts[kind]+=1;tokens[kind]+=v['local_tokens']
    need(len(code)==len(set(code))==len(missing) and set(code)==set(missing) and [v['keys'] for v in specs if v['kind']=='CODE']==p['code_batch_keys'] and queries==IDS,'REQUEST_COVERAGE')
    need(counts['CODE']==s['code_calls']==r['code_calls'] and counts['QUERY']==s['query_calls']==r['query_calls'] and tokens['CODE']==s['local_code_tokens']==r['local_code_tokens'] and tokens['QUERY']==s['local_query_tokens']==r['local_query_tokens'],'TOKEN_TOTALS')
    return len(specs)
def review_rows(wp,r29,r30):
    priv=wp/'T11_DJANGO_V30_EVALUATOR_PRIVATE'/'e93c8c1d0dc6'; ev=wp/'T11_DJANGO_V29_EVALUATOR_PRIVATE'/'e93c8c1d0dc6'
    request=priv/'REVIEW_REQUEST_006209ce3d1f.json';pin(request,r30['review_request_sha256']);j=load(request);need(j['status']=='REVIEW_PENDING' and j['roster_sha256']==r30['prep_roster_sha256'] and [x['instance_id'] for x in j['tasks']]==IDS,'REVIEW_REQUEST')
    pin(ev/'EVAL_MANIFEST.json',r29['evaluator_manifest_sha256']);meta=load(ev/'EVAL_MANIFEST.json');need([x['instance_id'] for x in meta]==IDS,'EVALUATOR_MANIFEST')
    rows=[]
    for t,m,summary in zip(j['tasks'],meta,r30['tasks']):
        i=t['instance_id'];case=priv/i;e=ev/i;need(Path(t['evaluator_only_path']).resolve()==e.resolve() and Path(t['controls_path']).resolve()==case.resolve(),'REVIEW_PATH')
        need(t['evaluator_hashes']==m['hashes'] and set(m['hashes'])=={'row.json','eval.sh','gold.diff'},'REVIEW_HASHES')
        for n,h in m['hashes'].items():pin(e/n,h)
        cp=case/'CHECKPOINT.json';pin(cp,summary['checkpoint_sha256']);c=load(cp);need(c['identity']['instance_id']==i and c['identity']['eval_hashes']==m['hashes'] and c['result']['status']=='CONTROL_QUALIFIED' and c['result']['controls']==summary['controls'],'CHECKPOINT_CONTENT')
        need(set(c['files'])=={x.name for x in case.iterdir() if x.is_file() and x.name!='CHECKPOINT.json'},'CHECKPOINT_FILE_SET')
        for n,h in c['files'].items():need(Path(n).name==n and '/' not in n and '\\' not in n,'CHECKPOINT_PATH');pin(case/n,h)
        g=summary['controls']['grades'];a,b=g['PARENT'],g['REFERENCE'];f=a['f2p_total'];p=a['p2p_total'];need(f>0 and a['f2p_pass']==0 and a['p2p_pass']==p and not a['resolved'] and b['f2p_total']==b['f2p_pass']==f and b['p2p_total']==b['p2p_pass']==p and b['resolved'],'CONTROL_GRADE')
        rows.append({'instance_id':i,'evaluator_only_path':str(e),'controls_path':str(case),'evaluator_hashes':m['hashes'],'control_checkpoint_sha256':summary['checkpoint_sha256'],'f2p_total':f,'p2p_total':p,'decision':None,'rationale':None,'issue_test_relevance':None,'parent_failure_relevant':None,'reference_correction_relevant':None,'preservation_coverage':None})
    return priv,rows
FIELDS=('issue_test_relevance','parent_failure_relevant','reference_correction_relevant')
def validate_review(receipt,template):
    for k in ('review_request_sha256','prep_roster_sha256'):need(receipt.get(k)==template[k],'REVIEW_LINK')
    need(isinstance(receipt.get('reviewer_identity'),str) and receipt['reviewer_identity'].strip() and receipt['reviewer_identity']!='PENDING' and receipt.get('independence_declaration')==DECL,'REVIEWER_ATTESTATION')
    stamp=datetime.datetime.fromisoformat(receipt['reviewed_utc'].replace('Z','+00:00'));need(stamp.utcoffset()==datetime.timedelta(0),'REVIEW_UTC')
    need([x['instance_id'] for x in receipt['tasks']]==[x['instance_id'] for x in template['tasks']],'REVIEW_ORDER')
    decisions={}
    for x,t in zip(receipt['tasks'],template['tasks']):
        for k in ('instance_id','evaluator_only_path','controls_path','evaluator_hashes','control_checkpoint_sha256','f2p_total','p2p_total'):need(x.get(k)==t[k],'REVIEW_EVIDENCE_DRIFT')
        d=x.get('decision');need(d in ('PASS','FAIL','BLOCKED') and isinstance(x.get('rationale'),str) and x['rationale'].strip(),'REVIEW_DECISION')
        need(all(x.get(k) in ('PASS','FAIL','BLOCKED') for k in FIELDS),'REVIEW_CHECKS')
        cov=x.get('preservation_coverage');need(cov in ('ADEQUATE','LIMITED','ABSENT','BLOCKED') and (cov=='ABSENT' if t['p2p_total']==0 else cov!='ABSENT'),'PRESERVATION_COVERAGE')
        if d=='PASS':need(all(x[k]=='PASS' for k in FIELDS) and cov!='BLOCKED','REVIEW_PASS_CONTRADICTION')
        decisions[x['instance_id']]={'decision':d,'preservation_coverage':cov}
    return decisions

def main(wp,download):
    report={'status':'STOP_REVIEW','admission':'NOT_ADMITTED','confirmatory':False,'dispatch_authorized':False,'new_model_posts':0,'new_embedding_posts':0,'new_behavioral_test_runs':0,'assigned_new_tasks':0,'independent_test_review':'PENDING'}
    try:
        need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT');r29,b29=receipt(29);r30,b30=receipt(30);r31,b31=receipt(31)
        need(r30['source_v29_sha256']==PINS[29] and r31['source_v30_sha256']==PINS[30] and r30['control_qualified_tasks']==18 and r31['status']=='FRESH_REUSE_PLAN_SEALED_REVIEW_REQUIRED' and all(not x['dispatch_authorized'] and x['admission']=='NOT_ADMITTED' for x in (r29,r30,r31)),'CHAIN_STATUS')
        need([t['instance_id'] for t in r31['tasks']]==[t['instance_id'] for t in r30['tasks']]==IDS,'COHORT')
        root=wp/'audit_results'/'T11_DJANGO_FRESH_REUSE_PREFLIGHT_V31_20261128'/'a65f97b206d0';p29=wp/'audit_results'/'T11_DJANGO_FRESH_INPUT_PREP_V29_20261127'/'d9bd81a88ea5';p30=wp/'audit_results'/'T11_DJANGO_FRESH_CONTROLS_V30_20261128'/'e93c8c1d0dc6'
        for f,b in [(root/'REPORT.json',b31),(p29/'REPORT_e93c8c1d0dc6.json',b29),(p30/'REPORT_006209ce3d1f.json',b30)]:pin(f,sha(b))
        pin(p29/'PREP_ROSTER.json',r29['prep_roster_sha256']);need(r29['prep_roster_sha256']==r30['prep_roster_sha256']==r31['prep_roster_sha256'],'ROSTER_LINK')
        report['sealed_requests_verified']=verify_plan(root,r31);report['sealed_plan_sha256']=r31['sealed_plan_sha256'];priv,rows=review_rows(wp,r29,r30);report['control_checkpoints_verified']=len(rows)
        template={'review_request_sha256':r30['review_request_sha256'],'prep_roster_sha256':r30['prep_roster_sha256'],'reviewer_identity':None,'reviewed_utc':None,'independence_declaration':None,'tasks':rows}
        folder=priv/'V32_INDEPENDENT_REVIEW';folder.mkdir(exist_ok=True);f=folder/'REVIEW_TEMPLATE.json';completed=folder/'REVIEW_COMPLETED.json'
        if f.exists():need(load(f)==template,'TEMPLATE_DRIFT')
        else:put(f,template)
        report['review_template_path']=str(f);report['review_template_sha256']=hf(f);report['review_request_sha256']=r30['review_request_sha256'];report['completed_review_expected_path']=str(completed)
        if not completed.exists():report['status']='INDEPENDENT_REVIEW_PENDING';report['reviewed_tasks']=0
        else:
            before=hf(completed);d=validate_review(load(completed),template);pin(completed,before);report.update(review_receipt_sha256=before,reviewed_tasks=len(d),decisions=d,independent_test_review='RECEIPT_VALIDATED_ATTESTATION_NOT_AUTHENTICATED',status='REVIEW_RECEIPT_VALIDATED_PROTOCOL_ADMISSION_REQUIRED' if all(x['decision']=='PASS' for x in d.values()) else 'REVIEW_NONPASS_OWNER_DECISION_REQUIRED')
    except Exception as e:report['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
    download.mkdir(parents=True,exist_ok=True);zpath=download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
    with zipfile.ZipFile(zpath,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',canonical(report))
    print(json.dumps(report,indent=2));print('SAFE_RESULT='+str(zpath)+' SHA256='+hf(zpath));return 32 if report['status']=='STOP_REVIEW' else 0
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--wp2',type=Path,required=True);a.add_argument('--download',type=Path,required=True);x=a.parse_args();sys.exit(main(x.wp2,x.download))
