"""V60: amend only the NEED_FILE output contract, test pinned parser, keyless endpoint GET. No POST capability."""
import argparse, collections, copy, hashlib, importlib.util, json, os, re, socket, subprocess, sys, tempfile, time, traceback, urllib.request, urllib.error, uuid, zipfile
from pathlib import Path as P
from decimal import Decimal as D
from unittest.mock import patch
H=P(__file__).resolve().parent
NAME='T11_V60_RQ3_PARSER_COMPATIBILITY'
V59='T11_V59_RQ3_REPAIR_PREFLIGHT'; RID='a0257dea567f'
PIN59='347085d6c8f3c6f241dd6f3c2c6770bf6ba175083d2edea4127fc81baf955829'
MAN59='d3458164fe696a36bfc8ff2748e725d91f6dcdaaedd9b5848882bbedd5a0a094'
RENDER59='65d7be131fcfe06ed2750856fa3a76b687ff75694b9a8707076c6da12034fc41'
PARSER='573cedc079b43471a4a317f9063abf419ef2ce07b511fd9f083f89c9eca62f30'
PARSER_KIT='T11_DJANGO_POLICY_PREFLIGHT_V43_20261130'
AUTH='AUTHORIZE_V60_PARSER_GATE_RESEAL_95_AND_KEYLESS_GET_NO_PAID_CALLS'
OLD_STATUS='V59_95_CANDIDATE_REQUESTS_SEALED_PARSER_AND_ENDPOINT_REVIEW_PENDING'
ARMS=('NATIVE_LIKE','SOFT','HARD_COMMON','HARD_COMPACT','ADAPTIVE_COMPACT')
PRIVATE=('instance_id','parent','request_sha256','policy_sha256','context_sha256')
MODEL='qwen/qwen3-coder'; ROUTE='deepinfra/turbo'; MAXOUT=16384; CONTEXT=262144
IN=D('0.0000003'); OUT=D('0.000001')
URL='https://openrouter.ai/api/v1/models/qwen/qwen3-coder/endpoints'
EXPECTED=json.loads((H/'V59_LOG_AGGREGATE.json').read_bytes())
def need(ok,tag):
    if not ok:raise RuntimeError('STOP_'+tag)
def sha(b):return hashlib.sha256(b).hexdigest()
def hf(p):return sha(p.read_bytes())
def pin(p,h):need(p.is_file() and not p.is_symlink() and hf(p)==h,'PIN_'+p.name)
def read(p):return json.loads(p.read_bytes())
def enc(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')
def write(p,b):
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def put(p,x):write(p,enc(x))
def import_pinned(name,p,h):
    pin(p,h);s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def v59(wp):
    k=wp/'kits'/V59;v=import_pinned('frozen_preflight59',k/'preflight59.py',RENDER59);need('preflight59.py' in v.manifest(k,MAN59),'MAN59');return v
def parser_path(wp):
    a=wp/'kits'/PARSER_KIT/'generate.py';b=wp/'research'/'track11-public-evidence-20261130'/'track11-research-archive'/'historical-harness'/PARSER_KIT/'generate.py'
    p=a if a.exists() else b;pin(p,PARSER);return p
def load59(p):
    pin(p,PIN59)
    with zipfile.ZipFile(p) as z:
        need(z.namelist()==['REPORT.json'] and z.testzip() is None,'SOURCE_ZIP');return json.loads(z.read('REPORT.json'))
def report_check(r,v):
    need(r['status']==OLD_STATUS and r.get('stop') in (None,'NONE') and r['source_v58_sha256']==v.PIN58 and r['scoring_seal_sha256']==v.SEAL58,'V59_STATE')
    need(r['prepared_requests']==r['context_screen_pass']==95 and r['context_screen_blocked']==0,'V59_COUNTS')
    need(all(r[k] is False for k in ('dispatch_authorized','confirmatory','gold_read','parser_compatibility_verified','endpoint_verified')) and all(r[k]==0 for k in ('new_model_posts','new_embedding_posts','new_sip_posts','new_repair_posts','new_behavioral_test_runs','new_image_pulls')),'V59_BOUNDARY')
    need(r['by_arm']==EXPECTED['by_arm'] and r['total']==EXPECTED['total'],'LOG_JOIN')
    need(r['model']==MODEL and r['provider']=={'order':[ROUTE],'allow_fallbacks':False} and r['temperature']==0 and r['max_output_tokens']==MAXOUT and r['historical_context_length']==CONTEXT,'V59_CONFIG')
    need([x['ordinal'] for x in r['tasks']]==list(range(1,20)) and all([a['arm'] for a in x['assignments']]==list(v.order(x['ordinal'])) for x in r['tasks']),'REPORT_ORDER')
    need(re.fullmatch('[0-9a-f]{64}',r['candidate_seal_sha256']) is not None,'SEAL_HASH')
def amend(system):
    a='Return only exact SEARCH/REPLACE blocks or NEED_FILE lines.';b='If an additional file is necessary, report NEED_FILE: relative/path.py; do not edit outside the write allowlist.'
    need(system.count(a)==system.count(b)==1,'OLD_SYSTEM_CONTRACT')
    return system.replace(a,'Return only exact SEARCH/REPLACE blocks or @@@ NEED_FILE lines.').replace(b,'If an additional file is necessary, report one line per file in this exact format:\n@@@ NEED_FILE: relative/path.py | one-line reason\nDo not edit outside the write allowlist.')
def amend_request(q,v):
    need(set(q)=={'model','provider','temperature','max_tokens','usage','messages'} and q['model']==MODEL and q['provider']=={'order':[ROUTE],'allow_fallbacks':False} and q['temperature']==0 and q['max_tokens']==MAXOUT and q['usage']=={'include':True},'REQUEST_CONFIG')
    m=q['messages'];need(len(m)==2 and [x['role'] for x in m]==['system','user'] and all(set(x)=={'role','content'} and isinstance(x['content'],str) for x in m) and m[0]['content']==v.SYSTEM,'ORIGINAL_MESSAGES')
    n=copy.deepcopy(q);n['messages'][0]['content']=amend(v.SYSTEM);return n
def aggregate(es):
    return {'requests':len(es),'read_files':sum(e['read_files'] for e in es),'write_files':sum(e['write_files'] for e in es),'read_source_bytes':sum(e['read_source_bytes'] for e in es),'proxy_input_tokens':sum(e['proxy_input_tokens'] for e in es),'max_proxy_screen_prompt_tokens':max(e['context_screen_prompt_tokens'] for e in es),'historical_proxy_input_usd':str(sum((D(e['historical_proxy_input_usd']) for e in es),D(0))),'historical_proxy_plus_max_output_usd':str(sum((D(e['historical_proxy_plus_max_output_usd']) for e in es),D(0))),'historical_byte_guard_usd':str(sum((D(e['historical_byte_guard_usd']) for e in es),D(0))),'context_blocked':sum(not e['context_screen_pass'] for e in es)}
def gate(g,text,allowed):
    # Whole-response denial before any calls to apply_blocks or Git patch construction.
    blocks,needs,stray=g.parse_response(text);denied=[b['path'] for b in blocks if b['path'] not in allowed]
    return {'status':'SCOPE_DENIAL' if denied else ('AUTHORIZED_BLOCKS_ONLY' if blocks else 'NO_EDITS'),'blocks':[] if denied else blocks,'denied':denied,'need_files':needs,'stray':stray}
def parser_tests(g,v):
    edit=lambda f,old='old',new='new':f'@@@ FILE: {f}\n<<<<<<< SEARCH\n{old}\n=======\n{new}\n>>>>>>> REPLACE\n'
    # Regression of the exact V59 defect, with the original parser.
    old=g.parse_response('NEED_FILE: other.py\n');need(old[1]==[] and old[2]==1,'PARSER_OLD_NEED')
    new=g.parse_response('@@@ NEED_FILE: other.py | required\n');need(new==([], [{'path':'other.py','reason':'required'}],0),'PARSER_NEW_NEED')
    need(gate(g,edit('b.py'),{'a.py','b.py'})['status']=='AUTHORIZED_BLOCKS_ONLY','PARSER_SOFT')
    mixed=gate(g,edit('a.py')+edit('b.py'),{'a.py'});need(mixed['status']=='SCOPE_DENIAL' and mixed['blocks']==[] and mixed['denied']==['b.py'],'PARSER_ATOMIC_DENIAL')
    need(gate(g,edit('a.py')+'@@@ NEED_FILE: b.py | needed\n',{'a.py'})['need_files']==[{'path':'b.py','reason':'needed'}],'PARSER_MIXED_NEED')
    for txt in (edit('../bad.py'),edit('a.py').replace('>>>>>>> REPLACE','')):
        try:g.parse_response(txt)
        except g.Stop:pass
        else:raise RuntimeError('STOP_PARSER_INVALID_ACCEPTED')
    with tempfile.TemporaryDirectory(prefix='t11_v60_fixture_') as temp:
        root=P(temp);repo=root/'repo';repo.mkdir();env=v.env()
        def git(*args):
            x=subprocess.run(['git','-C',str(repo),*args],env=env,capture_output=True,timeout=30);need(x.returncode==0,'FIXTURE_GIT');return x.stdout
        git('init');git('config','user.email','fixture@example.invalid');git('config','user.name','Fixture');git('config','core.autocrlf','false')
        for f,txt in [('a.py',b'old\n'),('b.py',b'old\n'),('repeat.py',b'old\nold\n')]:write(repo/f,txt)
        git('add','.');git('commit','-m','synthetic fixture');head=git('rev-parse','HEAD');tracked=g.head_files(str(repo));need(set(tracked)=={'a.py','b.py','repeat.py'},'FIXTURE_TRACKED')
        for allowed,path in [({'a.py','b.py'},'b.py'),({'a.py'},'a.py')]:
            r=gate(g,edit(path),allowed);need(r['status']=='AUTHORIZED_BLOCKS_ONLY','FIXTURE_GATE');changes,denied,_=g.apply_blocks(r['blocks'],allowed,tracked,str(repo),False);need(changes=={path:b'new\n'} and not denied,'FIXTURE_CHANGES')
            with tempfile.TemporaryDirectory(prefix='t11_v60_patch_') as scratch:
                diff,tree=g.build_patch(str(repo),changes,tracked,scratch);need(('diff --git a/'+path+' b/'+path).encode() in diff and re.fullmatch('[0-9a-f]{40}',tree),'FIXTURE_PATCH')
        for f,txt in [('repeat.py',edit('repeat.py')),('a.py',edit('a.py','absent')),('new.py',edit('new.py',''))]:
            try:g.apply_blocks(g.parse_response(txt)[0],{f},tracked,str(repo),False)
            except g.Stop:pass
            else:raise RuntimeError('STOP_FIXTURE_INVALID_EDIT')
        need(git('rev-parse','HEAD')==head and git('status','--porcelain')==b'' and (repo/'a.py').read_bytes()==b'old\n' and (repo/'b.py').read_bytes()==b'old\n','FIXTURE_MUTATION')
    return {'old_need_file_unrecognized':True,'new_need_file_recognized':True,'mixed_edit_and_need':True,'whole_response_denial':True,'invalid_syntax_and_traversal_rejected':True,'exact_search_and_new_file_guard':True,'two_git_patch_roundtrips':True,'fixture_parent_unchanged':True}
def check_old_metrics(e,q):
    n=sum(len(m['content'].encode('utf8')) for m in q['messages']);k=e['proxy_input_tokens'];need(type(k) is int and k>=0 and n==e['prompt_utf8_bytes'] and min(n+1024,2*k+2048)==e['context_screen_prompt_tokens'] and e['context_screen_pass'] is True and e['context_screen_prompt_tokens']+MAXOUT<=CONTEXT,'OLD_ESTIMATE')
    need(D(e['historical_proxy_input_usd'])==D(k)*IN and D(e['historical_proxy_plus_max_output_usd'])==D(k)*IN+D(MAXOUT)*OUT and D(e['historical_byte_guard_usd'])==D(n+1024)*IN+D(MAXOUT)*OUT,'OLD_PRICE')
def reseal(wp,source,out,r,rep,v):
    report_check(r,v);base=wp/'audit_results'/V59/RID;need(read(base/'REPORT.json')==r,'LOCAL_REPORT');sp=base/'PRIVATE_REPAIR_CANDIDATE_SEAL.json';pin(sp,r['candidate_seal_sha256']);seal=read(sp)
    need(all(seal[k]==val for k,val in {'status':OLD_STATUS,'source_v58_sha256':v.PIN58,'scoring_seal_sha256':v.SEAL58,'protocol_sha256':v.PROTOCOL,'roster_sha256':v.ROSTER,'renderer_sha256':RENDER59,'tokenizer_sha256':r['proxy_tokenizer_sha256'],'model':MODEL,'provider':{'order':[ROUTE],'allow_fallbacks':False},'max_tokens':MAXOUT,'temperature':0,'context_screen_only':True,'parser_compatibility_verified':False,'endpoint_verified':False,'dispatch_authorized':False}.items()),'OLD_SEAL')
    entries=seal['entries'];need(len(entries)==95 and [(e['ordinal'],e['arm']) for e in entries]==[(j,a) for j in range(1,20) for a in v.order(j)],'OLD_ORDER')
    need(aggregate(entries)==r['total'] and {a:aggregate([e for e in entries if e['arm']==a]) for a in ARMS}==r['by_arm'],'OLD_AGGREGATE')
    # Rejoin the exact frozen scope and admission seals (not hidden evaluator material).
    b58=wp/'audit_results'/'T11_V58_RQ3_FROZEN_SCORING'/'12b80a22d5ed';f58=b58/'PRIVATE_SCORING_SEAL.json';pin(f58,v.SEAL58);s58=read(f58);need([x['ordinal'] for x in s58['tasks']]==list(range(1,20)) and s58['threshold']=='0.20' and s58['graph_mode']=='OFF' and s58['adaptive_rule']=='3*S>=R' and s58['dispatch_authorized'] is False,'V58_SEAL')
    b52=wp/'audit_results'/'T11_V52_RQ3_PROTOCOL_FREEZE'/v.RID;pin(b52/'ADMISSION.json',v.ADMISSION);pin(b52/'PUBLIC_INPUT_ROSTER_LOCAL.json',v.ROSTER);pin(wp/'kits'/'T11_V52_RQ3_PROTOCOL_FREEZE'/'PROTOCOL.md',v.PROTOCOL);roster=read(b52/'PUBLIC_INPUT_ROSTER_LOCAL.json')['tasks'];need(len(roster)==19,'ROSTER')
    b=wp/'audit_results'/'T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124';pin(b/'TOKENIZER_RECEIPT.json',v.TOK_RECEIPT);tr=read(b/'TOKENIZER_RECEIPT.json');need(tr['sha256']==seal['tokenizer_sha256'],'TOKENIZER_JOIN');pin(b/'tokenizer.json',tr['sha256']);from tokenizers import Tokenizer
    tok=Tokenizer.from_file(str(b/'tokenizer.json'));tok.no_padding();tok.no_truncation();cache={};final=[]
    for j,(row,ss,rr) in enumerate(zip(roster,s58['tasks'],r['tasks'],strict=True),1):
        st=time.perf_counter();cpu=time.process_time();need(ss['instance_id']==row['instance_id'] and ss['parent']==row['parent'],'TASK_LINK');d58=b58/f'{j:02d}';pin(d58/'PRIVATE_SCOPES.json',ss['scopes_sha256']);sc=read(d58/'PRIVATE_SCOPES.json');pol=sc['policies'];need(sc['adaptive_route']==v.route(len(sc['S']),len(sc['R'])) and set(pol)==set(ARMS),'POLICY_ROUTE')
        s,common=sc['S'],sc['R'];want={'NATIVE_LIKE':{'read':common,'write':common,'guidance':[]},'SOFT':{'read':common,'write':common,'guidance':s},'HARD_COMMON':{'read':common,'write':s,'guidance':s},'HARD_COMPACT':{'read':s,'write':s,'guidance':s}};want['ADAPTIVE_COMPACT']=want[sc['adaptive_route']];need(pol==want,'V58_POLICY')
        dest=out/f'{j:02d}';dest.mkdir();group=[]
        for e,public in zip(entries[(j-1)*5:j*5],rr['assignments'],strict=True):
            a=e['arm'];need({k:x for k,x in e.items() if k not in PRIVATE}==public and e['instance_id']==row['instance_id'] and e['parent']==row['parent'],'REPORT_ENTRY');need(e['effective_arm']==(sc['adaptive_route'] if a=='ADAPTIVE_COMPACT' else a),'EFFECTIVE_ARM')
            d=base/f'{j:02d}'/a;f=d/'REQUEST.json';p=d/'POLICY.json';pin(f,e['request_sha256']);pin(p,e['policy_sha256']);old=read(f);policy=read(p);need(f.read_bytes()==enc(old) and f.stat().st_size==e['request_bytes'] and policy==pol[a] and p.read_bytes()==enc(policy),'OLD_BYTES_POLICY')
            need(all(policy[k]==sorted(set(policy[k])) for k in ('read','write','guidance')) and all(v.valid_path(x) for x in policy['read']) and 0<len(policy['write']) and set(policy['write'])<=set(policy['read']) and set(policy['guidance'])<=set(policy['read']) and [e['read_files'],e['write_files'],e['guidance_files']]==[len(policy[k]) for k in ('read','write','guidance')],'POLICY_COUNTS')
            check_old_metrics(e,old);q=amend_request(old,v);need(q['messages'][1]==old['messages'][1] and {k:x for k,x in q.items() if k!='messages'}=={k:x for k,x in old.items() if k!='messages'},'AMEND_ONLY_SYSTEM');raw=enc(q);h=sha(raw);need(h!=e['request_sha256'],'REQUEST_NOT_AMENDED');m=cache.get(h)
            if m is None:m=v.estimate(q,tok);cache[h]=m
            target=dest/a;target.mkdir();write(target/'REQUEST.json',raw);write(target/'POLICY.json',p.read_bytes());need(hf(target/'REQUEST.json')==h and hf(target/'POLICY.json')==e['policy_sha256'],'FINAL_BYTES');new={**e,**m,'request_sha256':h,'request_bytes':len(raw),'previous_request_sha256':e['request_sha256']};final.append(new);group.append(new)
        by={e['arm']:e for e in group};need(by['NATIVE_LIKE']['context_sha256']==by['SOFT']['context_sha256']==by['HARD_COMMON']['context_sha256'] and by['ADAPTIVE_COMPACT']['request_sha256']==by[sc['adaptive_route']]['request_sha256'] and len({by[a]['request_sha256'] for a in ARMS if a!='ADAPTIVE_COMPACT'})==4,'MATCHED_FINAL')
        rep['tasks'].append({'ordinal':j,'assignments':[{k:x for k,x in e.items() if k not in PRIVATE+('previous_request_sha256',)} for e in group],'wall_seconds':time.perf_counter()-st,'client_cpu_seconds':time.process_time()-cpu});print(f'RESEALED={j}/19; REQUESTS={len(final)}/95',flush=True)
    need(len(final)==95,'FINAL_COUNT');rep['by_arm']={a:aggregate([e for e in final if e['arm']==a]) for a in ARMS};rep['total']=aggregate(final);blocked=rep['total']['context_blocked'];rep.update(resealed_requests=95,context_screen_pass=95-blocked,context_screen_blocked=blocked,source_candidate_seal_sha256=r['candidate_seal_sha256'],proxy_tokenizer_sha256=tr['sha256'])
    for k in ('requests','read_files','write_files','read_source_bytes'):need(rep['total'][k]==r['total'][k] and all(rep['by_arm'][a][k]==r['by_arm'][a][k] for a in ARMS),'SCOPE_DRIFT')
    newseal={'status':'V60_CONTEXT_BLOCKED_NO_DISPATCH' if blocked else 'V60_PARSER_COMPATIBLE_REQUESTS_RESEALED_NOT_AUTHORIZED','source_v59_sha256':PIN59,'source_candidate_seal_sha256':r['candidate_seal_sha256'],'scoring_seal_sha256':v.SEAL58,'protocol_sha256':v.PROTOCOL,'roster_sha256':v.ROSTER,'renderer59_sha256':RENDER59,'amendment_code_sha256':hf(P(__file__)),'parser_sha256':PARSER,'tokenizer_sha256':tr['sha256'],'model':MODEL,'provider':{'order':[ROUTE],'allow_fallbacks':False},'max_tokens':MAXOUT,'temperature':0,'context_screen_only':True,'parser_fixture_checks_passed':True,'dispatch_authorized':False,'entries':final};f=out/'PRIVATE_REPAIR_FINAL_SEAL.json';put(f,newseal);rep['final_request_seal_sha256']=hf(f);rep['status']=newseal['status'];return final
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def endpoint_check(data,n):
    need(data['id']==MODEL,'ENDPOINT_MODEL');rows=[x for x in data['endpoints'] if x.get('tag')==ROUTE];need(len(rows)==1,'ENDPOINT_ROUTE');e=rows[0];p=e['pricing'];need(e['status']==0,'ENDPOINT_UNAVAILABLE');need(0<=D(p['prompt'])<=IN and 0<=D(p['completion'])<=OUT and D(p.get('request','0'))==0,'ENDPOINT_RATE');need(type(e['context_length']) is int and n+MAXOUT<=e['context_length'] and type(e['max_completion_tokens']) is int and MAXOUT<=e['max_completion_tokens'] and (e.get('max_prompt_tokens') is None or n<=e['max_prompt_tokens']),'ENDPOINT_CONTEXT');need({'max_tokens','temperature'}<=set(e.get('supported_parameters',[])),'ENDPOINT_PARAMETERS');return {'model':MODEL,'route':ROUTE,'status':0,'prompt_rate':str(p['prompt']),'completion_rate':str(p['completion']),'context_length':e['context_length'],'max_completion_tokens':e['max_completion_tokens'],'max_proxy_prompt':n,'context_screen_only':True,'keyless_observation_not_guarantee':True}
def endpoint(out,n,rep):
    rep['keyless_endpoint_get_attempted']=True;st=time.perf_counter();op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect());req=urllib.request.Request(URL,method='GET',headers={'Accept':'application/json'});need(req.get_method()=='GET' and not req.has_header('Authorization'),'GET_ONLY')
    with op.open(req,timeout=30) as resp:
        need(resp.status==200,'ENDPOINT_HTTP');raw=resp.read(4*1024*1024+1);need(len(raw)<=4*1024*1024,'ENDPOINT_SIZE')
    write(out/'ENDPOINT_RAW_LOCAL.json',raw);rep['endpoint_receipt_sha256']=sha(raw);rep['endpoint']=endpoint_check(json.loads(raw)['data'],n);rep['endpoint_verified']=True;rep['endpoint_get_wall_seconds']=time.perf_counter()-st
    rep['status']='V60_95_PARSER_COMPATIBLE_REQUESTS_ENDPOINT_OBSERVED_NOT_AUTHORIZED'
def no_net(*a,**k):raise RuntimeError('STOP_OFFLINE_NETWORK')
def safe_error(e):return str(e) if re.fullmatch(r'STOP_[A-Za-z0-9_.-]+',str(e)) else type(e).__name__
def main(a):
    st=time.perf_counter();cpu=time.process_time();out=a.wp2/'audit_results'/NAME/uuid.uuid4().hex[:12];out.mkdir(parents=True,exist_ok=False);rep={'status':'STOP_REVIEW','source_v59_sha256':PIN59,'dispatch_authorized':False,'confirmatory':False,'gold_read':False,'new_model_posts':0,'new_repair_posts':0,'new_embedding_posts':0,'new_sip_posts':0,'new_behavioral_test_runs':0,'new_image_pulls':0,'parser_fixture_checks_passed':False,'endpoint_verified':False,'keyless_endpoint_get_attempted':False,'tasks':[]};v=None
    try:
        need(not os.environ.get('OPENROUTER_API_KEY') and not sys.flags.optimize,'KEY_OR_OPTIMIZE');r=load59(a.source);v=v59(a.wp2);report_check(r,v);need(input('Type '+AUTH+' or ENTER to stop: ').strip()==AUTH,'OWNER_NOT_APPROVED');put(out/'AUTHORIZATION.json',{'authorization':AUTH,'source_v59_sha256':PIN59,'new_model_posts':0});g=import_pinned('historical_generate',parser_path(a.wp2),PARSER)
        with patch.object(socket.socket,'connect',no_net),patch.object(socket.socket,'connect_ex',no_net),patch.object(socket,'create_connection',no_net),patch.dict(os.environ,v.env(),clear=True):
            rep['parser_checks']=parser_tests(g,v);rep['parser_fixture_checks_passed']=True;rep['parser_sha256']=PARSER;print('HISTORICAL_PARSER_FIXTURE_GATE=PASS',flush=True);reseal(a.wp2,a.source,out,r,rep,v)
        if rep['context_screen_blocked']==0:
            try:endpoint(out,rep['total']['max_proxy_screen_prompt_tokens'],rep)
            except Exception as e:rep['status']='V60_REQUESTS_RESEALED_ENDPOINT_BLOCKED_NO_DISPATCH';rep['endpoint_stop']=safe_error(e)
    except Exception as e:rep['status']='STOP_REVIEW';rep['stop']=safe_error(e);rep['frames']=[{'file':P(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(e.__traceback__)]
    rep.update(wall_seconds=time.perf_counter()-st,client_cpu_seconds=time.process_time()-cpu,client_process_resources=v.resources() if v else None);put(out/'REPORT.json',rep);z=a.download/(NAME+'_SAFE_RESULT_'+out.name+'.zip')
    with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',json.dumps(rep,indent=2,sort_keys=True,allow_nan=False))
    for k in ('status','stop','parser_fixture_checks_passed','resealed_requests','context_screen_pass','context_screen_blocked','endpoint_verified','endpoint_stop','new_model_posts','by_arm','total'):print(k.upper()+'='+str(rep.get(k,'NONE')))
    print('SAFE_RESULT='+str(z)+' SHA256='+hf(z));return 60 if rep['status']=='STOP_REVIEW' else 0
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--source',type=P,required=True);p.add_argument('--download',type=P,required=True);raise SystemExit(main(p.parse_args()))
