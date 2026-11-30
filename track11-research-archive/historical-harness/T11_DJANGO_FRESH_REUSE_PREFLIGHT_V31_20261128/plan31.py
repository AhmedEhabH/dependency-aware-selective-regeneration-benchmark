"""Read-only reuse planning. Never dispatch; never read private evaluator/test content."""
import argparse, collections, csv, importlib.util, json, os, re, socket, sys, time, uuid, zipfile
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal
import qualify30 as q
import plan18 as p
import offline20 as o
import run19 as r
H=Path(__file__).resolve().parent
NAME=H.name
PIN30='c8d4d37565cfbbd242bc576e0372082d6f9d1622744cd7fe5b90ff3ede805455'
RUN30='006209ce3d1f'

def need(ok,tag):q.need(ok,tag)

def receipts():
    v29,raw29=q.receipt(); q.pin(H/'V30_SAFE.zip',PIN30)
    with zipfile.ZipFile(H/'V30_SAFE.zip') as z:
        need(z.testzip() is None and z.namelist()==['REPORT.json'],'V30_ZIP');raw30=z.read('REPORT.json')
    v30=json.loads(raw30)
    need(v30['status']=='FRESH_CONTROLS_QUALIFIED_INDEPENDENT_REVIEW_REQUIRED' and v30['source_v29_sha256']==q.PIN29 and v30['admission']=='NOT_ADMITTED' and v30['independent_test_review']=='PENDING' and not v30['dispatch_authorized'] and not v30['confirmatory'],'V30_CONTRACT')
    need(v30['control_qualified_tasks']==18 and v30['qualified_tasks']==v30['assigned_new_tasks']==v30['new_model_posts']==v30['new_embedding_posts']==v30['new_sip_posts']==0 and v30['new_behavioral_test_runs']==36,'V30_COUNTS')
    need([t['instance_id'] for t in v30['tasks']]==q.IDS and all(t['status']=='CONTROL_QUALIFIED' and q.qualified(t['controls']['grades'],t['controls']['grades']['PARENT']['f2p_total'],t['controls']['grades']['PARENT']['p2p_total']) for t in v30['tasks']),'V30_TASKS')
    need(all(v30[k]==v29[k] for k in ('prep_roster_sha256','decision_sha256','evaluator_manifest_sha256','withheld_ids','replacements')),'V29_V30_DRIFT')
    return v29,raw29,v30,raw30

def public_inputs(wp,v29,raw29,v30,raw30):
    # Read public evidence only. Private evaluator paths remain out of the selection process.
    src=wp/'audit_results'/'T11_DJANGO_FRESH_INPUT_PREP_V29_20261127'/q.ROOT29
    v30root=wp/'audit_results'/'T11_DJANGO_FRESH_CONTROLS_V30_20261128'/q.RUN29
    need((src/('REPORT_'+q.RUN29+'.json')).read_bytes()==raw29 and (v30root/('REPORT_'+RUN30+'.json')).read_bytes()==raw30,'LOCAL_REPORT_DRIFT')
    q.pin(src/'PREP_ROSTER.json',v29['prep_roster_sha256']);q.pin(src/'OWNER_PREP_DECISION.json',v29['decision_sha256'])
    roster=q.read(src/'PREP_ROSTER.json');ts=roster['tasks'];need([t['instance_id'] for t in ts]==q.IDS and roster['revision']=='c104f840cc67f8b6eec6f759ebc8b2693d585d4a','ROSTER')
    seal=q.read(src/'PUBLIC_SEAL.json');need(seal['roster_sha256']==v29['prep_roster_sha256'] and re.fullmatch('[a-f0-9]{12}',seal['run']),'PUBLIC_SEAL')
    pub=src/'public'/seal['run'];return src,pub,ts

def add_index(index,k,e):
    need(isinstance(k,str) and re.fullmatch('[a-f0-9]{64}',k) and k not in index,'CACHE_KEY_DUPLICATE_OR_INVALID');index[k]=e

def verified_cache(wp):
    base=wp/o.fin.prior.old.BASE;need(not (base/'SESSION.lock').exists(),'PRIOR_EMBEDDING_SESSION_ACTIVE')
    specs,mapping=o.final_inputs(base);plan,texts,queries=r.inputs(wp);del texts,queries
    idx={};byfile=collections.defaultdict(list)
    for k,e in plan['cached_unit_sources'].items():byfile[e['vector_file']].append((k,e))
    for file,es in byfile.items():
        f=Path(file);digest=r.hf(f);need(all(e['vector_sha256']==digest for _,e in es),'CACHE_HASH');keys,_,_=o.checked_array(r.load(f))
        for k,e in es:
            j=e['row'];need(type(j) is int and 0<=j<len(keys) and keys[j]==k,'CACHE_ROW');add_index(idx,k,e)
    for s in specs:
        if s['kind']!='CODE':continue
        folder=base/mapping[s['id']];a=r.load(folder/'ACCEPTED.json');f=folder/'PRIVATE_UNIT_VECTORS.json';digest=r.hf(f);need(digest==a['vectors_file_sha256'],'NEW_CACHE_HASH');ks,_,_=o.checked_array(r.load(f));need(ks==s['keys'],'NEW_CACHE_KEYS')
        for j,k in enumerate(ks):add_index(idx,k,{'vector_file':str(f),'vector_sha256':digest,'row':j})
    need(len(idx)==18737 and set(idx)==set(plan['cached_unit_sources'])|set(plan['missing_unit_utf8_lengths']),'CACHE_COVERAGE');return idx

def inventory(repo,paths,extractor,lengths,missing,idx):
    files={};keys=set()
    for path,raw in r.blobs(repo,paths):
        us=[]
        for u in extractor.extract_code_units(raw.decode('utf8')):
            if not u.strip():continue
            b=u.encode('utf8');k=r.sha(b);need(extractor.sha256_text(u)==k and (k not in lengths or lengths[k]==len(b)),'UNIT_HASH_OR_LENGTH');lengths[k]=len(b);us.append(k);keys.add(k)
            if k not in idx:
                need(k not in missing or missing[k]==u,'UNIT_CONTENT_CONFLICT');missing[k]=u
        files[path]={'blob_sha256':r.sha(raw),'units':us}
    return files,keys

def build_requests(missing,queries,tokenizer,out):
    lengths={k:len(v.encode()) for k,v in missing.items()};counts={k:len(tokenizer.encode(v,add_special_tokens=True).ids) for k,v in missing.items()};qc={k:len(tokenizer.encode(v,add_special_tokens=True).ids) for k,v in queries.items()}
    need(all(0<n<=r.LIMIT for n in [*counts.values(),*qc.values()]),'CONTEXT_LIMIT')
    groups=r.split_batches(p.groups(lengths),counts,lengths);flat=[k for g in groups for k in g];need(len(flat)==len(set(flat))==len(missing) and set(flat)==set(missing),'BATCH_COVERAGE')
    out.mkdir();specs=[]
    def add(gid,kind,keys,texts,tokens):
        b=r.body_for(texts);r.write(out/(gid+'.json'),b);specs.append({'id':gid,'kind':kind,'keys':keys,'local_tokens':tokens,'request_sha256':r.sha(b),'bytes':len(b)})
    for j,g in enumerate(groups,1):add(f'C{j:04d}','CODE',g,[missing[k] for k in g],sum(counts[k] for k in g))
    for j,k in enumerate(queries,1):add(f'Q{j:02d}','QUERY',[k],[queries[k]],qc[k])
    return specs,sum(counts.values()),sum(qc.values())

def main(wp,download):
    start=time.monotonic();out=wp/'audit_results'/NAME/uuid.uuid4().hex[:12];out.mkdir(parents=True);report={'status':'STOP_REVIEW','admission':'NOT_ADMITTED','confirmatory':False,'dispatch_authorized':False,'independent_test_review':'PENDING','assigned_new_tasks':0,'new_model_posts':0,'new_embedding_posts':0,'new_sip_posts':0,'new_behavioral_test_runs':0,'source_v30_sha256':PIN30,'local_artifacts':str(out),'tasks':[],'full_k_diagnostics':[]}
    try:
        need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT');r.sanitize_git();os.environ.update(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_ALLOW_PROTOCOL='file');v29,raw29,v30,raw30=receipts();src,pub,ts=public_inputs(wp,v29,raw29,v30,raw30);report['prep_roster_sha256']=v29['prep_roster_sha256'];report['withheld_ids']=v29['withheld_ids'];report['review_request_sha256']=v30['review_request_sha256']
        with patch.object(socket.socket,'connect',o.no_net),patch.object(socket.socket,'connect_ex',o.no_net),patch.object(socket,'create_connection',o.no_net):
            source=wp/'active'/'d7-r4-integration'/'src';need(all(r.hf(source/n)==h for n,h in r.load(H/'SOURCE_PINS.json').items()),'SOURCE_DRIFT');need(r.hf(H/'deployment_artifact.json')=='7e9f82bc4d0a4acba114e80000a4246cb05e9f9b01a1ca2ce3c7c0a672dc4171','MODEL_DRIFT')
            print('VERIFY_PRIOR_CACHE_18737',flush=True);idx=verified_cache(wp);report['verified_prior_code_cache']=len(idx)
            f=source/'benchmark'/'signal'/'code_units.py';q.pin(f,'10167e90c5233198a8a123fe7d38cff7bafe0c7221e96e87ac4bf89a5bc84426');spec=importlib.util.spec_from_file_location('frozen_v31_code_units',f);ex=importlib.util.module_from_spec(spec);sys.modules[spec.name]=ex;spec.loader.exec_module(ex)
            anchor=wp/'audit_results'/p.V17/'anchor'/p.RID;ar=wp/'runs'/p.OLD;aq=wp/'swe_lane_work'/'tasks'/'django__django-13658'/'request.txt';need(q.git(ar,'rev-parse','HEAD')=='0773837e15bb632afffb6848a58c59a791008fa1' and q.git(ar,'rev-parse','HEAD^{tree}')=='b2891298b75e864c23de86c20b74ea440f690744' and not q.git(ar,'status','--porcelain'),'ANCHOR_PARENT');q.pin(aq,'764f9340434a4ec85588c26979702eceac011b8e753ca0165b78bbdefae98bb5');q.pin(H/'ANCHOR_UNIVERSE.csv','c8747ea0f909db5eed73bfc349f430aadf62386c1e6b044d23ca5bfc85ece653');expected={x['path'] for x in csv.DictReader((H/'ANCHOR_UNIVERSE.csv').open(encoding='utf8'))};need(len(expected)==801 and set(p.full_scope(wp,ar,aq,anchor,out/'full'/'anchor',report['full_k_diagnostics']))==expected,'ANCHOR_UNIVERSE');report['anchor_universe_verified']=True
            lengths={};missing={};queries={};maps={};out.joinpath('inventories').mkdir()
            for t,prev in zip(ts,v29['tasks']):
                st=time.monotonic();i=t['instance_id'];print('INVENTORY='+i,flush=True);d=src/'parents'/i;repo=d/'repo';need(t['base_commit']==prev['parent']['parent'] and q.read(d/'PARENT.json')==prev['parent'],'PARENT_RECEIPT');q.verify_parent(repo,t['base_commit'],prev['parent']['verified']['tree'],prev['parent']['verified']['ancestor_count']);req=pub/i/'request.txt';q.pin(req,t['issue_sha256']);folder=d/'bm25'/q.RUN29;s=q.read(d/'BM25_SEAL.json');need(s['run']==q.RUN29 and s['scope_sha256']==prev['scope_sha256'] and s['issue_sha256']==t['issue_sha256'] and s['script_sha256']==p.BM25_SHA,'BM25_SEAL');q.pin(folder/'scope.txt',prev['scope_sha256']);q.pin(folder/'ranking.json',s['ranking_sha256']);paths=p.full_scope(wp,repo,req,folder,out/'full'/i,report['full_k_diagnostics']);files,keys=inventory(repo,paths,ex,lengths,missing,idx);b=req.read_bytes();queries[i]=b.decode('utf8');maps[i]={'files':files,'query':{'sha256':r.sha(b),'bytes':len(b)}};rec={'instance_id':i,'candidate_files':len(paths),'unique_code_units':len(keys),'cache_hits':len(keys&idx.keys()),'missing_vs_prior_cache':len(keys-idx.keys()),'wall_seconds':time.monotonic()-st};f=out/'inventories'/(i+'.json');r.put(f,{'inventory':maps[i],'summary':rec,'unit_utf8_lengths':{k:lengths[k] for k in sorted(keys)}});rec['inventory_sha256']=r.hf(f);report['tasks'].append(rec)
            need(len(maps)==18 and set(lengths)==(set(lengths)&idx.keys())|set(missing),'INVENTORY_COVERAGE');tok,digest=r.tokenizer(wp);specs,ct,qt=build_requests(missing,queries,tok,out/'requests');hits={k:idx[k] for k in sorted(set(lengths)&idx.keys())};plan={'status':'PLANNING_ONLY_NOT_AUTHORIZED','model':r.MODEL,'provider':r.PROVIDER,'dimension':4096,'encoding_format':'float','allow_fallbacks':False,'cached_unit_sources':hits,'missing_unit_utf8_lengths':{k:lengths[k] for k in missing},'query_requests':{i:maps[i]['query'] for i in maps},'maps':maps,'code_batch_keys':[s['keys'] for s in specs if s['kind']=='CODE'],'prep_roster_sha256':v29['prep_roster_sha256']};r.put(out/'PRIVATE_PLAN.json',plan)
            seal={'status':'SEALED_NOT_AUTHORIZED','plan_sha256':r.hf(out/'PRIVATE_PLAN.json'),'source_v30_sha256':PIN30,'prep_roster_sha256':v29['prep_roster_sha256'],'tokenizer_sha256':digest,'tokenizer_revision':r.REV,'model':r.MODEL,'provider':r.PROVIDER,'no_fallback':True,'local_token_limit':r.LIMIT,'requests':specs,'code_calls':len(specs)-18,'query_calls':18,'local_code_tokens':ct,'local_query_tokens':qt,'dispatch_authorized':False,'independent_test_review':'PENDING'};r.put(out/'SEALED_PLAN.json',seal)
            report.update(status='FRESH_REUSE_PLAN_SEALED_REVIEW_REQUIRED',unique_code_units=len(lengths),unique_cache_hits=len(hits),unique_missing_code_units=len(missing),sum_task_code_units=sum(t['unique_code_units'] for t in report['tasks']),sum_task_missing=sum(t['missing_vs_prior_cache'] for t in report['tasks']),code_calls=len(specs)-18,query_calls=18,local_code_tokens=ct,local_query_tokens=qt,estimated_cost_usd_at_historical_rate=str(Decimal(ct+qt)*r.RATE),private_plan_sha256=seal['plan_sha256'],sealed_plan_sha256=r.hf(out/'SEALED_PLAN.json'),billing_complete=False,limitations=['Code cache uses the 18,737 previously verified union; 25 unused anchor-only units not included. No query reuse.','Historical tokenizer estimate only, not a current price or invoice cap.','No evaluator files read by planner. Independent review and explicit admission remain required.','No new task assignment or repair outcomes.'])
    except Exception as e:report['stop']=q.error(e)
    report['wall_seconds']=time.monotonic()-start;r.put(out/'REPORT.json',report);r.NAME=NAME;r.report_zip(argparse.Namespace(download=download),report);return 0 if report['status']=='FRESH_REUSE_PLAN_SEALED_REVIEW_REQUIRED' else 31
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--wp2',type=Path,required=True);a.add_argument('--download',type=Path,required=True);x=a.parse_args();sys.exit(main(x.wp2,x.download))
