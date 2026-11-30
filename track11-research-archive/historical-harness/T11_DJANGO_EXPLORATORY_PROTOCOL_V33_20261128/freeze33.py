"""Offline V33 amendment, never a V32 independent-review PASS. No transport code."""
import argparse,collections,csv,datetime,hashlib,importlib.util,io,json,os,re,socket,subprocess,sys,time,uuid,zipfile
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
import gate32 as g
H=Path(__file__).resolve().parent
AUTH='ACCEPT_V33_EXPLORATORY_NO_HUMAN_REVIEW_NO_PAID_CALLS'
V32='4f661bd6ecf4d27d42886e89027e144a1fa428c966a3a82d705da3759c159309'
need=g.need; pin=g.pin; load=g.load; hf=g.hf; sha=g.sha; put=g.put

def scope(p):
    text=p.read_text(encoding='utf-8-sig'); m=re.search(r'\bcandidates=(\d+)\b',text);need(m is not None,'SCOPE_HEADER');paths=[s.strip() for s in text.splitlines() if s.strip() and not s.lstrip().startswith('#')];need(len(paths)==len(set(paths)),'SCOPE_DUP');return int(m[1]),paths

def universe(d,old,folder,allowed,expected=None):
    pin(old,d['old_scope_sha256']);pin(folder/'scope.txt',d['full_scope_sha256']);pin(folder/'trace.json',d['trace_sha256']);n,top=scope(old);m,export=scope(folder/'scope.txt');need(len(top)==5 and n==m==d['original_candidate_count']==d['universe_count']==d['reported_candidate_count']==d['requested_k'] and export[:5]==top and d['top5_match'] and len(export)==d['exported_count'] and n-len(export)==d['nonexported_count'],'TRACE_COUNTS')
    matches=[]
    for x in load(folder/'trace.json'):
        ps=x['paths'];need(ps==sorted(set(ps)) and len(ps)==n and all(isinstance(p,str) and p.endswith('.py') and not p.startswith('/') and '\\' not in p and ':' not in p and not any(k in ('','.','..') for k in p.split('/')) for p in ps) and sha(('\n'.join(ps)+'\n').encode())==x['sha256'],'TRACE_SHAPE')
        if set(export)<=set(ps) and (x['locator'] in allowed if expected is None else set(ps)==expected):matches.append(x)
    need(matches and len({tuple(x['paths']) for x in matches})==1,'TRACE_AMBIGUOUS');ps=matches[0]['paths'];locs={x['locator'] for x in matches};need(locs==set(d['accepted_locators']) and sha(('\n'.join(ps)+'\n').encode())==d['full_universe_sha256'],'TRACE_UNIVERSE_HASH');return ps,locs

def verify_audits(v30):
    routes=load(H/'REVIEW_ROUTE.json');result=[]
    for n,h in routes['advisory_archives'].items():
        pin(H/n,h)
        with zipfile.ZipFile(H/n) as z:
            need(z.testzip() is None and set(z.namelist())=={'AUDIT_REPORT.md','TASK_LEVEL_REVIEW.csv','PROTOCOL_RECOMMENDATIONS.md','AUDIT_VERDICT.json'},'ADVISORY_ZIP')
            rows=list(csv.DictReader(io.StringIO(z.read('TASK_LEVEL_REVIEW.csv').decode('utf-8-sig')))); verdict=json.loads(z.read('AUDIT_VERDICT.json'));need(verdict['reviewer_type']=='AI_ADVISORY' and [r['instance_id'] for r in rows]==g.IDS,'ADVISORY_IDENTITIES')
        for row,t in zip(rows,v30['tasks']):
            for mode in ('PARENT','REFERENCE'):
                for metric in ('f2p_pass','f2p_total','p2p_pass','p2p_total'):
                    need(int(row[mode.lower()+'_'+metric])==t['controls']['grades'][mode][metric],'ADVISORY_COUNT')
            need(row['advisory_decision']=='BLOCKED' and all(row[k]=='BLOCKED' for k in g.FIELDS),'ADVISORY_SEMANTIC_STATUS')
        result.append({'archive':n,'sha256':h,'semantic_review':'BLOCKED','rows':len(rows)})
    return result

def receipts():
    r29,b29=g.receipt(29);r30,b30=g.receipt(30);r31,b31=g.receipt(31);pin(H/'V32_SAFE.zip',V32)
    with zipfile.ZipFile(H/'V32_SAFE.zip') as z:
        need(z.testzip() is None and z.namelist()==['REPORT.json'],'V32_ZIP');r32=json.loads(z.read('REPORT.json'))
    need(r32['status']=='INDEPENDENT_REVIEW_PENDING' and r32['reviewed_tasks']==0 and r32['sealed_requests_verified']==204 and r32['control_checkpoints_verified']==18 and r32['sealed_plan_sha256']==r31['sealed_plan_sha256'] and r32['review_request_sha256']==r30['review_request_sha256'],'V32_PENDING')
    need(all(r['admission']=='NOT_ADMITTED' and not r['dispatch_authorized'] and not r['confirmatory'] for r in (r29,r30,r31,r32)),'PRIOR_STATUS');need(r30['source_v29_sha256']==g.PINS[29] and r31['source_v30_sha256']==g.PINS[30] and r29['prep_roster_sha256']==r30['prep_roster_sha256']==r31['prep_roster_sha256'],'CHAIN')
    need(all([t['instance_id'] for t in r['tasks']]==g.IDS for r in (r29,r30,r31)) and r29['replacements']==r30['replacements']==0 and r29['withheld_ids']==r30['withheld_ids']==r31['withheld_ids']==['django__django-11490','django__django-16263'],'COHORT')
    need(r30['control_qualified_tasks']==18 and r30['new_behavioral_test_runs']==36 and r29['public_issues_verified']==18 and r31['unique_code_units']==19982 and r31['unique_cache_hits']==18274 and r31['unique_missing_code_units']==1708,'COUNTS')
    f2p=p2p=0; absent=[]
    for t in r30['tasks']:
        a,b=(t['controls']['grades'][m] for m in ('PARENT','REFERENCE'));f,p=a['f2p_total'],a['p2p_total'];need(f>0 and a['f2p_pass']==0 and a['p2p_pass']==p and not a['resolved'] and b['f2p_total']==b['f2p_pass']==f and b['p2p_total']==b['p2p_pass']==p and b['resolved'],'CONTROL');f2p+=f;p2p+=p
        if p==0:absent.append(t['instance_id'])
    need((f2p,p2p)==(39,1196) and absent==['django__django-12419','django__django-10973'],'STRATIFICATION');return r29,b29,r30,b30,r31,b31,r32

def git_env():
    e={k:v for k,v in os.environ.items() if not k.upper().startswith(('GIT_CONFIG','GIT_ALTERNATE','GIT_OBJECT','GIT_INDEX','GIT_DIR','GIT_WORK_TREE','GIT_COMMON_DIR','GIT_NAMESPACE')) and not any(x in k.upper() for x in ('API_KEY','TOKEN','SECRET','PASSWORD'))};e.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_NO_REPLACE_OBJECTS='1',GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_ALLOW_PROTOCOL='',GIT_TERMINAL_PROMPT='0');return e

def git(repo,*args,data=None):
    p=subprocess.run(['git','-c','safe.directory=*','-c','core.autocrlf=false','-c','core.fsmonitor=false','-C',str(repo),*args],input=data,capture_output=True,env=git_env(),timeout=300);need(p.returncode==0,'GIT_'+args[0]);return p.stdout

def blobs(repo,paths):
    valid={}
    for x in git(repo,'ls-tree','-r','-z','HEAD').split(b'\0'):
        if x:
            m,p=x.split(b'\t',1);mode,typ,oid=m.split()
            if typ==b'blob' and mode in (b'100644',b'100755'):valid[p.decode('utf8')]=oid
    need(all(p in valid for p in paths),'BLOB_PATH');data=git(repo,'cat-file','--batch',data=b''.join(valid[p]+b'\n' for p in paths));off=0
    for p in paths:
        end=data.index(b'\n',off);oid,typ,n=data[off:end].split();n=int(n);need(oid==valid[p] and typ==b'blob' and n>=0,'BLOB_HEADER');off=end+1;raw=data[off:off+n];off+=n;need(data[off:off+1]==b'\n','BLOB_BOUNDARY');off+=1;yield p,raw
    need(off==len(data),'BLOB_TRAILING')

def count_units(repo,files,counts,extractor,tok):
    paths=[p for p,e in sorted(files.items()) if any(k not in counts for k in e['units'])]
    for p,raw in blobs(repo,paths):
        e=files[p];need(sha(raw)==e['blob_sha256'],'BLOB_HASH');keys=[]
        for u in extractor(raw.decode('utf8')):
            if not u.strip():continue
            k=sha(u.encode());keys.append(k)
            if k not in counts:counts[k]=len(tok.encode(u,add_special_tokens=True).ids)
        need(keys==e['units'],'UNIT_SEQUENCE')

def cold(wp,root,p29,plan,r29,r31):
    from tokenizers import Tokenizer
    tokbase=wp/'audit_results'/'T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124';tr=tokbase/'TOKENIZER_RECEIPT.json';pin(tr,'52b030067c9021021cbcdf8d548a44829afc5431db49697f578e07a76478301a');tr=load(tr);seal=load(root/'SEALED_PLAN.json');pin(tokbase/'tokenizer.json',tr['sha256']);need(tr['sha256']==seal['tokenizer_sha256'] and tr['revision']==seal['tokenizer_revision'],'TOKENIZER');tok=Tokenizer.from_file(str(tokbase/'tokenizer.json'));tok.no_truncation();tok.no_padding()
    f=wp/'active'/'d7-r4-integration'/'src'/'benchmark'/'signal'/'code_units.py';pin(f,'10167e90c5233198a8a123fe7d38cff7bafe0c7221e96e87ac4bf89a5bc84426');spec=importlib.util.spec_from_file_location('frozen_v33_code_units',f);ex=importlib.util.module_from_spec(spec);sys.modules[spec.name]=ex;spec.loader.exec_module(ex)
    counts={}; per_task=0
    for t in r29['tasks']:
        i=t['instance_id'];print('COLD_TOKEN_ESTIMATE='+i,flush=True);repo=p29/'parents'/i/'repo';need(git(repo,'rev-parse','HEAD').decode().strip()==t['parent']['parent'] and git(repo,'rev-parse','HEAD^{tree}').decode().strip()==t['parent']['verified']['tree'] and not git(repo,'remote').strip() and not (repo/'.git'/'objects'/'info'/'alternates').exists(),'PARENT_CUSTODY');files=plan['maps'][i]['files'];count_units(repo,files,counts,ex.extract_code_units,tok);ks={k for e in files.values() for k in e['units']};need(ks<=counts.keys(),'TASK_UNIT_COVERAGE');per_task+=sum(counts[k] for k in ks)
    missing=set(plan['missing_unit_utf8_lengths']);hits=set(plan['cached_unit_sources']);need(set(counts)==missing|hits and sum(counts[k] for k in missing)==r31['local_code_tokens'],'COLD_COUNTS');qt=0
    for x in seal['requests']:
        if x['kind']=='CODE':need(sum(counts[k] for k in x['keys'])==x['local_tokens'],'CODE_BATCH_TOKENS')
        else:
            n=len(tok.encode(load(root/'requests'/(x['id']+'.json'))['input'][0],add_special_tokens=True).ids);need(n==x['local_tokens'],'QUERY_TOKENS');qt+=n
    need(qt==r31['local_query_tokens'],'QUERY_TOTAL'); rate=Decimal('0.00000001');tot=sum(counts.values());return {'local_cold_unique_code_tokens':tot,'local_cold_unique_code_plus_query_tokens':tot+qt,'local_per_task_no_reuse_code_plus_query_tokens':per_task+qt,'local_incremental_code_plus_query_tokens':r31['local_code_tokens']+qt,'estimated_cold_unique_usd_at_historical_rate':str(Decimal(tot+qt)*rate),'estimated_per_task_no_reuse_usd_at_historical_rate':str(Decimal(per_task+qt)*rate),'estimated_incremental_usd_at_historical_rate':r31['estimated_cost_usd_at_historical_rate'],'actual_new_billed_tokens':None,'actual_new_cost_usd':None,'cost_basis':'Local tokenizer estimates, not provider usage or invoice; historical acquisition separately accounted.'}

def no_net(*a,**k):raise RuntimeError('STOP_NETWORK_FORBIDDEN')

def main(wp,download,auth):
    t0=time.monotonic();out=wp/'audit_results'/H.name/uuid.uuid4().hex[:12];out.mkdir(parents=True);report={'status':'STOP_REVIEW','admission':'NOT_ADMITTED','confirmatory':False,'dispatch_authorized':False,'independent_human_review':'NOT_PERFORMED','semantic_test_relevance':'NOT_INDEPENDENTLY_VERIFIED','new_model_posts':0,'new_embedding_posts':0,'new_sip_posts':0,'new_behavioral_test_runs':0,'assigned_new_tasks':0,'local_artifacts':str(out)}
    try:
        need(auth==AUTH and not os.environ.get('OPENROUTER_API_KEY'),'AUTH_OR_KEY');r29,b29,r30,b30,r31,b31,r32=receipts();report['advisories']=verify_audits(r30);root=wp/'audit_results'/'T11_DJANGO_FRESH_REUSE_PREFLIGHT_V31_20261128'/'a65f97b206d0';p29=wp/'audit_results'/'T11_DJANGO_FRESH_INPUT_PREP_V29_20261127'/'d9bd81a88ea5';p30=wp/'audit_results'/'T11_DJANGO_FRESH_CONTROLS_V30_20261128'/'e93c8c1d0dc6'
        for f,b in [(root/'REPORT.json',b31),(p29/'REPORT_e93c8c1d0dc6.json',b29),(p30/'REPORT_006209ce3d1f.json',b30)]:pin(f,sha(b))
        pin(p29/'PREP_ROSTER.json',r29['prep_roster_sha256']);pin(p29/'OWNER_PREP_DECISION.json',r29['decision_sha256']);report['sealed_requests_verified']=g.verify_plan(root,r31);plan=load(root/'PRIVATE_PLAN.json')
        sp=load(H/'LOCAL_SOURCE_PINS.json')
        for n,h in sp.items():pin(wp/n,h)
        pin(H/'deployment_artifact.json','7e9f82bc4d0a4acba114e80000a4246cb05e9f9b01a1ca2ce3c7c0a672dc4171');report['source_files_verified']=len(sp)
        ds=r31['full_k_diagnostics'];need([d['instance_id'] for d in ds]==['anchor']+g.IDS,'TRACE_ORDER');pin(H/'ANCHOR_UNIVERSE.csv','c8747ea0f909db5eed73bfc349f430aadf62386c1e6b044d23ca5bfc85ece653');anchor={x['path'] for x in csv.DictReader((H/'ANCHOR_UNIVERSE.csv').open(encoding='utf8'))};_,allowed=universe(ds[0],wp/'audit_results'/'T11_DJANGO_BATCH_PREP_V17_20261126'/'anchor'/'b2e7be9b85d7'/'scope.txt',root/'full'/'anchor',set(),anchor)
        diagnostics=[]
        for t,d,s in zip(r29['tasks'],ds[1:],r31['tasks']):
            i=t['instance_id'];old=Path(t['bm25_location'])/'scope.txt';need(d['old_scope_sha256']==t['scope_sha256'],'BM25_SCOPE_LINK');pin(old.parent/'ranking.json',d['old_ranking_sha256']);ps,_=universe(d,old,root/'full'/i,allowed);pin(root/'inventories'/(i+'.json'),s['inventory_sha256']);inv=load(root/'inventories'/(i+'.json'));need(inv['inventory']==plan['maps'][i] and set(ps)==set(plan['maps'][i]['files']) and len(ps)==s['candidate_files'],'INVENTORY_UNIVERSE');diagnostics.append({'instance_id':i,'eligible_files':len(ps),'exported_files':d['exported_count'],'nonexported_files':d['nonexported_count'],'top5_match':True,'complete_eligible_set_verified':True,'full_bm25_rank_metrics_reportable':False})
        need(sum(x['nonexported_files'] for x in diagnostics)==1247,'SHORT_EXPORT_COUNT');report['universe_diagnostics']=diagnostics;report['control_checkpoints_previously_verified_v32']=18
        with patch.object(socket.socket,'connect',no_net),patch.object(socket.socket,'connect_ex',no_net),patch.object(socket,'create_connection',no_net):report['resource_estimates']=cold(wp,root,p29,plan,r29,r31)
        frozen=load(H/'PROTOCOL_PROPOSAL.json');frozen.update(amendment_file_pins={n:hf(H/n) for n in ('freeze33.py','gate32.py','analysis33.py','PROTOCOL_PROPOSAL.json','AUDIT_RESOLUTION.md','LOCAL_SOURCE_PINS.json')},status='EXPLORATORY_PROTOCOL_FROZEN',accepted_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),owner_local_acceptance=AUTH,receipt_sha256={**{str(k):v for k,v in g.PINS.items()},'32':V32},prep_roster_sha256=r29['prep_roster_sha256'],cohort_ids=g.IDS,source_pins=sp,review_route_sha256=hf(H/'REVIEW_ROUTE.json'),advisory_archives=report['advisories'],sealed_embedding_plan_sha256=r31['sealed_plan_sha256'],resource_estimates=report['resource_estimates'],v31_wall_seconds=r31['wall_seconds']);put(out/'PROTOCOL_FREEZE.json',frozen);report.update(status='EXPLORATORY_PROTOCOL_FROZEN_EMBEDDING_DISPATCH_NOT_AUTHORIZED',admission='EXPLORATORY_PROTOCOL_ONLY',protocol_sha256=hf(out/'PROTOCOL_FREEZE.json'),fixed_candidates=18,preservation_candidates=16,full_rank_censored_tasks=6,owner_local_acceptance=AUTH)
    except Exception as e:report['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
    report['wall_seconds']=time.monotonic()-t0;put(out/'REPORT.json',report);download.mkdir(parents=True,exist_ok=True);zpath=download/(H.name+'_SAFE_RESULT_'+out.name+'.zip')
    with zipfile.ZipFile(zpath,'x',zipfile.ZIP_DEFLATED) as z:
        z.write(out/'REPORT.json','REPORT.json')
        if (out/'PROTOCOL_FREEZE.json').exists():z.write(out/'PROTOCOL_FREEZE.json','PROTOCOL_FREEZE.json')
    print(json.dumps(report,indent=2));print('SAFE_RESULT='+str(zpath)+' SHA256='+hf(zpath));return 0 if report['status'].startswith('EXPLORATORY_PROTOCOL_FROZEN') else 33
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--wp2',type=Path,required=True);a.add_argument('--download',type=Path,required=True);a.add_argument('--authorization',required=True);x=a.parse_args();sys.exit(main(x.wp2,x.download,x.authorization))
