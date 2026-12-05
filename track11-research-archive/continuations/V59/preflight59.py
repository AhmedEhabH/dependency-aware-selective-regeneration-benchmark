"""V59: offline candidate repair payload sealing. No transport/evaluator access."""
import argparse, collections, hashlib, json, os, re, socket, subprocess, sys, time, traceback, uuid, zipfile
from pathlib import Path as P, PurePosixPath
from decimal import Decimal as D
from unittest.mock import patch
H=P(__file__).resolve().parent
NAME='T11_V59_RQ3_REPAIR_PREFLIGHT'
PIN58='969a9a7412eaf810da7c1fa6f00301c19bfd28833a395e35d968c954cf14ee76'
SEAL58='bfcb6abf06eaf766c7b0735a4509f187357460ac5e4b3ff1338683ea8d6a8925'
SEAL55='65c83ef57a09256af368509638e734652c84d491df4bf26494c8dcd206989dfb'
SEAL57='30027bcf2eb1815c87a0bd3508fab7ec7004d6725096fbd2cbb9fb275ebde849'
PIN57='a472d310e1b994abc2074c879d3f5bcb68fbe8fe1dd6ededdf5681b9ef9737c9'
PIN53='ef0170b03d2b04ba1fedf63f6f4d09a05aa175958beaf7463ce17dcabb88f804'
ADMISSION='ce29dcd302ddcaa349b28a0dba8c49422285e89c1e4769782ecf0909e45da713'
ROSTER='04e88dacd175dce082f8eb1ce8fa281fbec07ec29c3c4bdaae995cb80af2dff1'
PROTOCOL='d426107ae950ddb6053754ffb6e98c6f9887bd76b5ae227b4f029e0613584c94'
CLASSIFIER='7e9f82bc4d0a4acba114e80000a4246cb05e9f9b01a1ca2ce3c7c0a672dc4171'
MAN58='4d4fda0046863650dfff1896501fd8fa74c75b012742afcac82f3bbc2e78b532'
TOK_RECEIPT='52b030067c9021021cbcdf8d548a44829afc5431db49697f578e07a76478301a'
SOURCE={'run_v6.py':'5b07b8c87a560bff9e8f7064be8d69d9dad035612408e57ba0c7d5f82ff60ffc','offline20.py':'adf5766635ad51cc1fa1973553b2336b97b4b1ce6bafda9a53df7e0ceea82bdd','signals35.py':'8865b223d861b53ebbee7f5c2f6668d0b886b5ffa6821e6165fae905adbdcde8'}
RID='261646dad851'; ARMS=('NATIVE_LIKE','SOFT','HARD_COMMON','HARD_COMPACT','ADAPTIVE_COMPACT')
MODEL='qwen/qwen3-coder'; PROVIDER={'order':['deepinfra/turbo'],'allow_fallbacks':False}; MAXOUT=16384; CONTEXT=262144
IN=D('0.0000003'); OUT=D('0.000001'); AUTH='AUTHORIZE_V59_OFFLINE_95_QWEN_CANDIDATE_REQUESTS_NO_PAID_CALLS'
SYSTEM='You are a software repair model. Resolve the supplied issue using only the provided pre-change source and the stated write allowlist. Preserve existing behavior. Return only exact SEARCH/REPLACE blocks or NEED_FILE lines. Do not output markdown fences, commentary, test changes, new files, renames, or deletions. For each edit use the following syntax, with exact existing source lines and a unique SEARCH match:\n@@@ FILE: relative/path.py\n<<<<<<< SEARCH\nexisting lines\n=======\nreplacement lines\n>>>>>>> REPLACE\nIf an additional file is necessary, report NEED_FILE: relative/path.py; do not edit outside the write allowlist. No additional tool calls are available.'
def need(ok,s):
    if not ok: raise RuntimeError('STOP_'+s)
def sha(b):return hashlib.sha256(b).hexdigest()
def hf(p):return sha(p.read_bytes())
def pin(p,h):need(p.is_file() and not p.is_symlink() and hf(p)==h,'PIN_'+p.name)
def read(p):return json.loads(p.read_bytes())
def enc(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')
def put(p,x):
    with p.open('xb') as f:f.write(enc(x));f.flush();os.fsync(f.fileno())
def load(p):
    pin(p,PIN58)
    with zipfile.ZipFile(p) as z:
        need(z.namelist()==['REPORT.json'] and z.testzip() is None,'ZIP');return json.loads(z.read('REPORT.json'))
def check_report(r):
    need(r['status']=='V58_FROZEN_SCOPES_COMPLETE_REPAIR_PREFLIGHT_PENDING' and r['scoring_seal_sha256']==SEAL58 and r['source_v57_sha256']==PIN57 and r['receipt_audit_seal_sha256']==SEAL57 and r['scored_tasks']==r['raw_receipts_reverified']==19 and r['scoring_executed'] is True and r['potential_repair_requests_per_model']==95,'V58_STATE')
    need(all(r[k] is False for k in ('billing_complete','confirmatory','dispatch_authorized','gold_read','repair_requests_sealed')) and all(r[k]==0 for k in ('new_model_posts','new_sip_posts','new_embedding_posts','new_repair_posts','new_behavioral_test_runs','new_image_pulls')),'V58_BOUNDARY')
    tasks=r['tasks'];need([x['ordinal'] for x in tasks]==list(range(1,20)),'ORDER')
    keys=('S_files','R_files','S_source_bytes','R_source_bytes','sip_files','candidate_count');need({k:sum(x[k] for x in tasks) for k in keys}==r['aggregate']=={'S_files':37,'R_files':156,'S_source_bytes':1251371,'R_source_bytes':5000425,'sip_files':25,'candidate_count':641},'AGGREGATE')
    need(dict(collections.Counter(x['adaptive_route'] for x in tasks))==r['adaptive_counts']=={'HARD_COMPACT':5,'SOFT':14},'ADAPTIVE')
    for x in tasks:need(0<x['S_files']<=x['R_files'] and x['adaptive_route']==route(x['S_files'],x['R_files']) and sum(x['decision_counts'].values())==x['candidate_count'],'TASK_SUMMARY')
    return tasks
def manifest(k,h):
    pin(k/'SHA256SUMS.txt',h);seen=set()
    for l in (k/'SHA256SUMS.txt').read_text().splitlines():
        m=re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9_.-]+)',l);need(m is not None and m[2] not in seen,'MANIFEST');pin(k/m[2],m[1]);seen.add(m[2])
    return seen
def route(s,r):return 'HARD_COMPACT' if 3*s>=r else 'SOFT'
def order(j):
    n=(j-1)%len(ARMS);a=ARMS[n:]+ARMS[:n];return a[::-1] if j%2 else a
def scope_check(sc,score,paths):
    universe=set(paths);need(len(paths)==len(universe),'UNIVERSE_DUPLICATE');need(set(sc)=={'BM25','DENSE_K5','SIP','RMCSS','R','S','adaptive_route','policies'},'SCOPE_KEYS')
    for k in ('BM25','DENSE_K5','SIP','RMCSS','R','S'):need(sc[k]==sorted(set(sc[k])) and len(sc[k])>0 and set(sc[k])<=universe,'SCOPE_'+k)
    need(len(sc['BM25'])==len(sc['DENSE_K5'])==5 and sc['RMCSS']==sc['S']==score['selected_files'] and sc['SIP']==score['sparse_files'],'SELECTOR_JOIN')
    need(score['candidate_count']==len(score['details']) and len({x['path'] for x in score['details']})==len(score['details']) and all(x['path'] in universe and x['decision'] in ('KEEP','ADD','DROP','NOT_SELECTED') for x in score['details']) and sorted(x['path'] for x in score['details'] if x['decision'] in ('KEEP','ADD'))==sc['S'],'SCORE_JOIN')
    need(sc['R']==sorted(set(sc['BM25'])|set(sc['DENSE_K5'])|set(sc['SIP'])|set(sc['S'])),'UNION');s,r=sc['S'],sc['R'];rt=route(len(s),len(r));need(sc['adaptive_route']==rt,'ROUTE')
    p={'NATIVE_LIKE':{'read':r,'write':r,'guidance':[]},'SOFT':{'read':r,'write':r,'guidance':s},'HARD_COMMON':{'read':r,'write':s,'guidance':s},'HARD_COMPACT':{'read':s,'write':s,'guidance':s}};p['ADAPTIVE_COMPACT']=p[rt];need(sc['policies']==p,'POLICIES');return p

def env():
    e={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ('API_KEY','TOKEN','SECRET','PASSWORD','GIT_','PYTHONOPTIMIZE'))};e.update(GIT_TERMINAL_PROMPT='0',GIT_NO_REPLACE_OBJECTS='1',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='');return e
def git(repo,*args):
    q=subprocess.run(['git','--no-optional-locks','-c','safe.directory=*','-c','core.autocrlf=false','-C',str(repo),*args],env=env(),capture_output=True,timeout=300);need(q.returncode==0,'GIT_'+args[0]);return q.stdout
def textgit(repo,*args):return git(repo,*args).decode('utf8').strip()
def parent(repo,x):
    need(textgit(repo,'rev-parse','HEAD')==x['parent'] and textgit(repo,'rev-parse','HEAD^{tree}')==x['tree'],'PARENT_IDENTITY');need(textgit(repo,'rev-parse','--is-shallow-repository')=='false' and not textgit(repo,'status','--porcelain','--untracked-files=all') and not textgit(repo,'remote') and not textgit(repo,'for-each-ref','--format=%(refname)'),'PARENT_STATE');need(not (repo/'.git'/'objects'/'info'/'alternates').exists() and not list((repo/'.git'/'objects'/'pack').glob('*.promisor')),'EXTERNAL_OBJECTS');need(int(textgit(repo,'rev-list','--count','HEAD'))==x['ancestor_count'],'ANCESTRY')
def valid_path(x):
    p=PurePosixPath(x);return isinstance(x,str) and bool(x) and not p.is_absolute() and '..' not in p.parts and p.as_posix()==x and '\\' not in x and ':' not in x and not any(ord(c)<32 for c in x)
def blob(repo,path,entry):
    need(valid_path(path),'PATH');raw=git(repo,'cat-file','blob','HEAD:'+path);need(sha(raw)==entry['sha256'] and len(raw)==int(entry['bytes']),'BLOB_DRIFT');return raw.decode('utf8')
def render(issue,source,p):
    need(p['read']==sorted(set(p['read'])) and p['write']==sorted(set(p['write'])) and p['guidance']==sorted(set(p['guidance'])) and 0<len(p['write']) and set(p['write'])<=set(p['read']) and set(p['guidance'])<=set(p['read']) and set(p['read'])<=set(source),'RENDER_POLICY')
    # No arm/ordinal/model labels, hashes, evaluator hints or results in messages.
    guide=json.dumps(p['guidance'],ensure_ascii=False) if p['guidance'] else 'None (no recommended subset).'
    context='\n'.join('SOURCE_FILE '+json.dumps(f,ensure_ascii=False)+'\n'+source[f]+'\nEND_SOURCE_FILE' for f in p['read'])
    user='ISSUE\n'+issue+'\nEND_ISSUE\n\nWRITE_ALLOWLIST\n'+json.dumps(p['write'],ensure_ascii=False)+'\n\nRECOMMENDED_FILES\n'+guide+'\n\nPARENT_SOURCE\n'+context+'\nEND_PARENT_SOURCE\n'
    return {'model':MODEL,'provider':PROVIDER.copy(),'temperature':0,'max_tokens':MAXOUT,'usage':{'include':True},'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':user}]},sha(context.encode('utf8'))
def estimate(q,tok):
    n=sum(len(m['content'].encode('utf8')) for m in q['messages']);k=sum(len(tok.encode(m['content'],add_special_tokens=False).ids) for m in q['messages']);screen=min(n+1024,2*k+2048)
    return {'prompt_utf8_bytes':n,'proxy_input_tokens':k,'context_screen_prompt_tokens':screen,'context_screen_pass':screen+MAXOUT<=CONTEXT,'historical_proxy_input_usd':str(D(k)*IN),'historical_proxy_plus_max_output_usd':str(D(k)*IN+D(MAXOUT)*OUT),'historical_byte_guard_usd':str(D(n+1024)*IN+D(MAXOUT)*OUT)}
def no_net(*a,**k):raise RuntimeError('STOP_OFFLINE_NETWORK')
def run(wp,r,out,rep):
    tasks=check_report(r);k58=wp/'kits'/'T11_V58_RQ3_FROZEN_SCORING';need('score58.py' in manifest(k58,MAN58),'V58_MANIFEST')
    b58=wp/'audit_results'/'T11_V58_RQ3_FROZEN_SCORING'/'12b80a22d5ed';need(read(b58/'REPORT.json')==r,'LOCAL_REPORT');pin(b58/'PRIVATE_SCORING_SEAL.json',SEAL58);s58=read(b58/'PRIVATE_SCORING_SEAL.json');need(s58['source_v57_sha256']==PIN57 and s58['receipt_audit_seal_sha256']==SEAL57 and s58['offline_seal_sha256']==SEAL55 and s58['classifier_sha256']==CLASSIFIER and s58['source_pins']==SOURCE and s58['threshold']=='0.20' and s58['graph_mode']=='OFF' and s58['adaptive_rule']=='3*S>=R' and s58['dispatch_authorized'] is False and s58['repair_requests_sealed'] is False,'SCORING_SEAL')
    need([x['ordinal'] for x in s58['tasks']]==list(range(1,20)),'SEAL_ORDER');b55=wp/'audit_results'/'T11_V55_RQ3_DENSE_HISTORY_PREFLIGHT'/'b4a1c2a6c216';pin(b55/'OFFLINE_SEAL_LOCAL.json',SEAL55);s55=read(b55/'OFFLINE_SEAL_LOCAL.json');need(s55['roster_sha256']==ROSTER and s55['protocol_sha256']==PROTOCOL and s55['selection_seal_sha256']==PIN53 and s55['classifier_sha256']==CLASSIFIER and s55['graph_mode']=='OFF' and s55['dispatch_authorized'] is False and len(s55['tasks'])==19,'OFFLINE_SEAL')
    b53=wp/'audit_results'/'T11_V53_RQ3_OFFLINE_SELECTION_PREFLIGHT'/'da678f51ea07';pin(b53/'SELECTION_SEAL.json',PIN53);s53=read(b53/'SELECTION_SEAL.json');need(s53['roster_sha256']==ROSTER and s53['protocol_sha256']==PROTOCOL and s53['classifier_sha256']==CLASSIFIER and s53['source_pins']==s55['source_pins'] and len(s53['sip_requests'])==19 and s53['dispatch_authorized'] is False,'SELECTION_SEAL')
    b52=wp/'audit_results'/'T11_V52_RQ3_PROTOCOL_FREEZE'/RID;pin(b52/'ADMISSION.json',ADMISSION);pin(b52/'PUBLIC_INPUT_ROSTER_LOCAL.json',ROSTER);pin(wp/'kits'/'T11_V52_RQ3_PROTOCOL_FREEZE'/'PROTOCOL.md',PROTOCOL);a=read(b52/'ADMISSION.json');rr=read(b52/'PUBLIC_INPUT_ROSTER_LOCAL.json');need(a['status']=='V52_EXPLORATORY_DESIGN_FROZEN_NOT_DISPATCH_AUTHORIZED' and a['qualified']==19 and a['excluded']==1 and a['replacements']==0 and a['dispatch_authorized'] is False and rr['status']=='EXPLORATORY_PLANNING_ONLY','ADMISSION');roster=rr['tasks'];need(len(roster)==19 and len({x['instance_id'] for x in roster})==19,'ROSTER')
    # Original historical proxy tokenizer (not provider-native chat tokenizer).
    from tokenizers import Tokenizer
    tb=wp/'audit_results'/'T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124';pin(tb/'TOKENIZER_RECEIPT.json',TOK_RECEIPT);tr=read(tb/'TOKENIZER_RECEIPT.json');pin(tb/'tokenizer.json',tr['sha256']);tok=Tokenizer.from_file(str(tb/'tokenizer.json'));tok.no_truncation();tok.no_padding()
    src=wp/'audit_results'/'T11_V50_2_PARENT_RECOVERY'/RID;entries=[];cache={}
    for j,(row,scrow,sig,sip,summary) in enumerate(zip(roster,s58['tasks'],s55['tasks'],s53['sip_requests'],tasks,strict=True),1):
        st=time.perf_counter();cpu=time.process_time();i=row['instance_id'];need(re.fullmatch(r'django__django-[0-9]+',i) and i==scrow['instance_id']==sig['instance_id']==sip['instance_id'] and row['parent']==scrow['parent']==sig['parent'] and sig['sip_spec']==sip and row['ancestor_count']==sig['ancestor_count'],'TASK_JOIN');folder=b58/f'{j:02d}';pin(folder/'PRIVATE_SCORE.json',scrow['score_sha256']);pin(folder/'PRIVATE_SCOPES.json',scrow['scopes_sha256']);sc=read(folder/'PRIVATE_SCOPES.json');score=read(folder/'PRIVATE_SCORE.json');sf=b55/i;pin(sf/'CANDIDATE_UNIVERSE.json',sip['universe_sha256']);pin(sf/'DENSE_RANKS.json',sig['files_sha256']['DENSE_RANKS.json']);uni=read(sf/'CANDIDATE_UNIVERSE.json');idx={x['path']:x for x in uni};need(len(idx)==len(uni)==summary['universe_files'],'UNIVERSE');pol=scope_check(sc,score,list(idx));dense=read(sf/'DENSE_RANKS.json');need(sc['BM25']==sorted(sig['bm25_top5']) and sc['DENSE_K5']==sorted(x['path'] for x in dense[:5]),'BASELINE_JOIN')
        computed={'S_files':len(sc['S']),'R_files':len(sc['R']),'S_source_bytes':sum(int(idx[f]['bytes']) for f in sc['S']),'R_source_bytes':sum(int(idx[f]['bytes']) for f in sc['R']),'sip_files':len(sc['SIP']),'candidate_count':score['candidate_count'],'adaptive_route':sc['adaptive_route'],'decision_counts':dict(collections.Counter(x['decision'] for x in score['details']))};need(all(summary[k]==v for k,v in computed.items()),'SUMMARY_JOIN')
        repo=src/'parents'/i/'repo';parent(repo,row);issuepath=src/'public'/i/'request.txt';pin(issuepath,row['issue_sha256']);issue=issuepath.read_bytes().decode('utf8');source={f:blob(repo,f,idx[f]) for f in sc['R']};fout=out/f'{j:02d}';fout.mkdir();qmap={};contextmap={};taskentries=[]
        for arm in order(j):
            q,ch=render(issue,source,pol[arm]);raw=enc(q);h=sha(raw);metrics=cache.get(h)
            if metrics is None:metrics=estimate(q,tok);cache[h]=metrics
            d=fout/arm;d.mkdir();put(d/'REQUEST.json',q);put(d/'POLICY.json',pol[arm]);need(hf(d/'REQUEST.json')==h,'REQUEST_BYTES');qmap[arm]=h;contextmap[arm]=ch;entry={'ordinal':j,'arm':arm,'instance_id':i,'parent':row['parent'],'request_sha256':h,'policy_sha256':hf(d/'POLICY.json'),'context_sha256':ch,'request_bytes':len(raw),'read_files':len(pol[arm]['read']),'write_files':len(pol[arm]['write']),'guidance_files':len(pol[arm]['guidance']),'read_source_bytes':sum(int(idx[f]['bytes']) for f in pol[arm]['read']),'effective_arm':sc['adaptive_route'] if arm=='ADAPTIVE_COMPACT' else arm,**metrics};entries.append(entry);taskentries.append({k:v for k,v in entry.items() if k not in ('instance_id','parent','request_sha256','policy_sha256','context_sha256')})
        need(contextmap['NATIVE_LIKE']==contextmap['SOFT']==contextmap['HARD_COMMON'] and qmap['ADAPTIVE_COMPACT']==qmap[sc['adaptive_route']] and len({qmap[a] for a in ARMS if a!='ADAPTIVE_COMPACT'})==4,'MATCHED_PROMPTS');parent(repo,row);rep['tasks'].append({'ordinal':j,'assignments':taskentries,'wall_seconds':time.perf_counter()-st,'client_cpu_seconds':time.process_time()-cpu});print(f'PREPARED={j}/19; REQUESTS={len(entries)}/95',flush=True)
    need(len(entries)==95 and len({(e['ordinal'],e['arm']) for e in entries})==95,'ASSIGNMENTS');blocked=sum(not e['context_screen_pass'] for e in entries);rep.update(prepared_requests=95,context_screen_pass=95-blocked,context_screen_blocked=blocked,proxy_tokenizer_sha256=tr['sha256'])
    def aggregate(es):return {'requests':len(es),'read_files':sum(e['read_files'] for e in es),'write_files':sum(e['write_files'] for e in es),'read_source_bytes':sum(e['read_source_bytes'] for e in es),'proxy_input_tokens':sum(e['proxy_input_tokens'] for e in es),'max_proxy_screen_prompt_tokens':max(e['context_screen_prompt_tokens'] for e in es),'historical_proxy_input_usd':str(sum((D(e['historical_proxy_input_usd']) for e in es),D(0))),'historical_proxy_plus_max_output_usd':str(sum((D(e['historical_proxy_plus_max_output_usd']) for e in es),D(0))),'historical_byte_guard_usd':str(sum((D(e['historical_byte_guard_usd']) for e in es),D(0))),'context_blocked':sum(not e['context_screen_pass'] for e in es)}
    rep['by_arm']={a:aggregate([e for e in entries if e['arm']==a]) for a in ARMS};rep['total']=aggregate(entries);rep['status']='V59_CONTEXT_SCREEN_BLOCKED_NO_DISPATCH' if blocked else 'V59_95_CANDIDATE_REQUESTS_SEALED_PARSER_AND_ENDPOINT_REVIEW_PENDING';seal={'status':rep['status'],'source_v58_sha256':PIN58,'scoring_seal_sha256':SEAL58,'protocol_sha256':PROTOCOL,'roster_sha256':ROSTER,'renderer_sha256':hf(P(__file__)),'tokenizer_sha256':tr['sha256'],'model':MODEL,'provider':PROVIDER,'max_tokens':MAXOUT,'temperature':0,'context_screen_only':True,'parser_compatibility_verified':False,'endpoint_verified':False,'dispatch_authorized':False,'entries':entries};put(out/'PRIVATE_REPAIR_CANDIDATE_SEAL.json',seal);rep['candidate_seal_sha256']=hf(out/'PRIVATE_REPAIR_CANDIDATE_SEAL.json')
def resources():
    try:
        if os.name=='nt':
            import ctypes as c
            from ctypes import wintypes as w
            class PMC(c.Structure):_fields_=[('cb',w.DWORD),('PageFaultCount',w.DWORD)]+[(k,c.c_size_t) for k in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
            p=PMC();p.cb=c.sizeof(p);kernel=c.WinDLL('kernel32');kernel.GetCurrentProcess.restype=w.HANDLE;fn=c.WinDLL('psapi').GetProcessMemoryInfo;fn.argtypes=[w.HANDLE,c.POINTER(PMC),w.DWORD];fn.restype=w.BOOL
            if fn(kernel.GetCurrentProcess(),c.byref(p),p.cb):return {'peak_rss_bytes':p.PeakWorkingSetSize,'current_rss_bytes':p.WorkingSetSize,'scope':'client_process_lifetime_only','provider_peak_ram_bytes':None,'provider_peak_vram_bytes':None}
        else:
            import resource
            return {'peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024),'scope':'client_process_lifetime_only','provider_peak_ram_bytes':None,'provider_peak_vram_bytes':None}
    except Exception:pass
    return {'peak_rss_bytes':None,'scope':'client_process_lifetime_only','provider_peak_ram_bytes':None,'provider_peak_vram_bytes':None}
def main(a):
    st=time.perf_counter();cpu=time.process_time();rid=uuid.uuid4().hex[:12];out=a.wp2/'audit_results'/NAME/rid;out.mkdir(parents=True,exist_ok=False);rep={'status':'STOP_REVIEW','source_v58_sha256':PIN58,'scoring_seal_sha256':SEAL58,'model':MODEL,'provider':PROVIDER,'temperature':0,'max_output_tokens':MAXOUT,'historical_context_length':CONTEXT,'dispatch_authorized':False,'confirmatory':False,'gold_read':False,'parser_compatibility_verified':False,'endpoint_verified':False,'new_model_posts':0,'new_embedding_posts':0,'new_sip_posts':0,'new_repair_posts':0,'new_behavioral_test_runs':0,'new_image_pulls':0,'tasks':[]}
    try:
        need(not os.environ.get('OPENROUTER_API_KEY') and not sys.flags.optimize,'KEY_OR_OPTIMIZE');r=load(a.source);check_report(r);need(input('Type '+AUTH+' or ENTER to stop: ').strip()==AUTH,'OWNER_NOT_APPROVED')
        with patch.object(socket.socket,'connect',no_net),patch.object(socket.socket,'connect_ex',no_net),patch.object(socket,'create_connection',no_net):run(a.wp2,r,out,rep)
    except Exception as e:
        rep['stop']=str(e) if re.fullmatch(r'STOP_[A-Za-z0-9_.-]+',str(e)) else type(e).__name__;rep['frames']=[{'file':P(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(e.__traceback__)]
    rep.update(wall_seconds=time.perf_counter()-st,client_cpu_seconds=time.process_time()-cpu,client_process_resources=resources());put(out/'REPORT.json',rep);z=a.download/(NAME+'_SAFE_RESULT_'+rid+'.zip')
    with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',json.dumps(rep,sort_keys=True,indent=2,allow_nan=False))
    for k in ('status','stop','prepared_requests','context_screen_pass','context_screen_blocked','new_model_posts','by_arm','total'):print(k.upper()+'='+str(rep.get(k,'NONE')))
    print('SAFE_RESULT='+str(z)+' SHA256='+hf(z));return 0 if rep['status'].startswith('V59_95_CANDIDATE') or rep['status']=='V59_CONTEXT_SCREEN_BLOCKED_NO_DISPATCH' else 59
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--source',type=P,required=True);p.add_argument('--download',type=P,required=True);raise SystemExit(main(p.parse_args()))
