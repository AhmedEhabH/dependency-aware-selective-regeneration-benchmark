"""V62: route-only amendment of V60; preserve zero-attempt V61 and dispatch Venice only."""
import argparse, collections, contextlib, getpass, hashlib, importlib.util, json, os, re, sys, time, urllib.request, urllib.error, uuid, zipfile, warnings
from pathlib import Path as P
from decimal import Decimal as D
H=P(__file__).resolve().parent
NAME='T11_V62_RQ3_VENICE_REPAIR_DISPATCH'; V60='T11_V60_RQ3_PARSER_COMPATIBILITY'; RID='30c07c1823db'
PIN='57e8dd779a050c92e9ad179361d42f38d3d73b82a70e040d13a0b00e299a1fa1'; SEAL='e02d9724f330e99674c21c5520c0815c1b7917d6b35e97010db14ad82362d83a'
MAN60='7cc9ebe39204abbafb5dae64f198881d2658a1f8a8997d403b325c4e829a7606'; CODE60='881ec3d4e7825f944a421bd5c833efffa695e7e702b5465b8464c76e95dfa37f'
MODEL='qwen/qwen3-coder'; ROUTE='venice/fp8'; PROVIDER={'order':[ROUTE],'allow_fallbacks':False}; MAXOUT=16384; IN=D('0.00000035'); OUT=D('0.0000015'); CAP=D('10.00'); COOLDOWN=20; MAXBODY=16*1024*1024
AUTH='AUTHORIZE_V62_95_VENICE_REPAIRS_USD_10_NO_RETRY'; STATUS='V60_95_PARSER_COMPATIBLE_REQUESTS_ENDPOINT_OBSERVED_NOT_AUTHORIZED'
ARMS=('NATIVE_LIKE','SOFT','HARD_COMMON','HARD_COMPACT','ADAPTIVE_COMPACT'); POST='https://openrouter.ai/api/v1/chat/completions'; ENDPOINT='https://openrouter.ai/api/v1/models/qwen/qwen3-coder/endpoints'
PRIVATE=('instance_id','parent','request_sha256','policy_sha256','context_sha256','previous_request_sha256')
def need(ok,tag):
    if not ok:raise RuntimeError('STOP_'+tag)
def enc(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')
def sha(b):return hashlib.sha256(b).hexdigest()
def hf(p):return sha(p.read_bytes())
def pin(p,h):need(p.is_file() and not p.is_symlink() and hf(p)==h,'PIN_'+p.name)
def read(p):return json.loads(p.read_bytes())
def write(p,b):
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def put(p,x):write(p,enc(x))
def ensure(p,x):
    if not p.exists():put(p,x)
    need(p.read_bytes()==enc(x),'DRIFT_'+p.name)
def error(e):return str(e) if re.fullmatch(r'STOP_[A-Za-z0-9_.-]+',str(e)) else type(e).__name__
def load_report():
    p=H/'V60_SAFE.zip';pin(p,PIN)
    with zipfile.ZipFile(p) as z:
        need(z.namelist()==['REPORT.json'] and z.testzip() is None,'V60_ZIP');r=json.loads(z.read('REPORT.json'))
    need(r['status']==STATUS and r['final_request_seal_sha256']==SEAL and r['resealed_requests']==r['context_screen_pass']==95 and r['context_screen_blocked']==0,'V60_STATUS')
    need(all(r[k] is False for k in ('dispatch_authorized','confirmatory','gold_read')) and all(r[k]==0 for k in ('new_model_posts','new_sip_posts','new_embedding_posts','new_repair_posts','new_behavioral_test_runs','new_image_pulls')) and r['parser_fixture_checks_passed'] is True and all(r['parser_checks'].values()) and r['endpoint_verified'] is True,'V60_BOUNDARY')
    need(D(r['total']['historical_byte_guard_usd'])==D('7.8259334')<CAP,'GUARD');return r
def order(j):
    n=(j-1)%5;a=ARMS[n:]+ARMS[:n];return a[::-1] if j%2 else a
def request_path(base,e):return base/f"{e['ordinal']:02d}"/e['arm']/'REQUEST.json'
OLD='T11_V61_RQ3_QWEN_REPAIR_DISPATCH'
OLD_MAN='8af20eb252825a46e6c2e1da01282238f3cc390c3f44d0434059f9742112f9e0'
OLD_CODE='d9907a241ff72c167caa58d52621e36e21f2073259a94c18596ed09e41b687d3'
OLD_RESULTS={
 '8b3577651bd2':'23f395d87ccf9a22783a8f113aacabd2f72ff781fb4e55dbcfa22f877e48d001',
 'a0a998e4fa32':'ae0842af59a1aae76d72ddb9a9d0a9ab763eb2906ae70f93daa3cd0dce78a65e'}
def old_report(path,h):
    pin(path,h)
    with zipfile.ZipFile(path) as z:
        need(z.namelist()==['REPORT.json'] and z.testzip() is None,'OLD_ZIP');x=json.loads(z.read('REPORT.json'))
    need(x['status']=='STOP_REVIEW' and x['stop']=='STOP_ENDPOINT_UNAVAILABLE' and x['source_v60_sha256']==PIN and x['final_request_seal_sha256']==SEAL,'OLD_STOP')
    need(all(x[k]==0 for k in ('accepted_requests','unresolved','cumulative_attempt_slots','session_new_model_posts_started')) and x['unsent']==95 and D(x['known_cost_usd'])==D(x['unknown_reserve_usd'])==0,'OLD_ATTEMPTS')
    need(len(x['assignments'])==95 and all(a['state']=='UNSENT' and a['receipt'] is None for a in x['assignments']),'OLD_ASSIGNMENTS')
    return x

def amend(q):
    need(q['model']==MODEL and q['provider']=={'order':['deepinfra/turbo'],'allow_fallbacks':False} and q['max_tokens']==MAXOUT and q['temperature']==0,'OLD_ROUTE')
    return {**q,'provider':PROVIDER.copy()}

def reseal(base,es,dest):
    out=[]
    for e in es:
        f=request_path(base,e);pin(f,e['request_sha256']);q=read(f);new=amend(q);raw=enc(new)
        need({k:v for k,v in new.items() if k!='provider'}=={k:v for k,v in q.items() if k!='provider'},'BODY_DRIFT')
        need(e['context_screen_prompt_tokens']+MAXOUT<=256000 and e['context_screen_pass'] is True,'VENICE_CONTEXT')
        ne=dict(e,source_deepinfra_request_sha256=e['request_sha256'],request_sha256=sha(raw),request_bytes=len(raw),venice_byte_guard_usd=str(D(e['prompt_utf8_bytes']+1024)*IN+D(MAXOUT)*OUT),venice_proxy_input_usd=str(D(e['proxy_input_tokens'])*IN),venice_proxy_plus_max_output_usd=str(D(e['proxy_input_tokens'])*IN+D(MAXOUT)*OUT))
        p=request_path(dest,ne);p.parent.mkdir(parents=True,exist_ok=True)
        if not p.exists():write(p,raw)
        pin(p,ne['request_sha256']);pol=f.with_name('POLICY.json');pin(pol,e['policy_sha256']);p2=p.with_name('POLICY.json')
        if not p2.exists():write(p2,pol.read_bytes())
        pin(p2,e['policy_sha256']);out.append(ne)
    need(len(out)==95 and sum(guard(e) for e in out)==D('9.64908230')<CAP,'NEW_GUARD')
    need(sum(D(e['venice_proxy_plus_max_output_usd']) for e in out)==D('3.82052040'),'NEW_ESTIMATE')
    for j in range(1,20):
        g={e['arm']:e for e in out if e['ordinal']==j};need(g['ADAPTIVE_COMPACT']['request_sha256']==g[g['ADAPTIVE_COMPACT']['effective_arm']]['request_sha256'],'ADAPTIVE_BODY')
    return out

def preflight(wp,download,r):
    kit=wp/'kits'/OLD;pin(kit/'SHA256SUMS.txt',OLD_MAN);pin(kit/'dispatch61.py',OLD_CODE);pin(H/'dispatch61_frozen.py',OLD_CODE)
    import dispatch61_frozen as old
    base,es,m,v=old.preflight(wp,download,r)
    oldroot=wp/'audit_results'/OLD/RID
    need(read(oldroot/'DISPATCH_PLAN.json')=={'seal':SEAL,'cap_usd':'8.00','assignments':es},'OLD_PLAN')
    rows,blocked=old.scan(oldroot,es);need(not blocked and all(x['state']=='UNSENT' for x in rows),'OLD_NOT_EMPTY')
    for rid,h in OLD_RESULTS.items():old_report(download/(OLD+'_SAFE_RESULT_'+rid+'.zip'),h)
    obs=[]
    for f in sorted((oldroot/'sessions').glob('*/ENDPOINT_RAW.json')):
        data=read(f)['data'];route=[e for e in data['endpoints'] if e['tag']=='deepinfra/turbo'];need(data['id']==MODEL and len(route)==1,'OLD_ENDPOINT');obs.append({'sha256':hf(f),'status':route[0]['status']})
    need(sum(x['status']==-2 for x in obs)>=2,'OLD_ENDPOINT_EVIDENCE')
    dest=wp/'audit_results'/NAME/RID/'sealed';dest.mkdir(parents=True,exist_ok=True)
    new=reseal(base,es,dest)
    seal={'source_v60_seal_sha256':SEAL,'old_v61_reports':OLD_RESULTS,'old_v61_endpoint_observations':obs,'old_v61_attempts':0,'model':MODEL,'provider':PROVIDER,'quantization':'fp8','cap_usd':str(CAP),'assignments':new,'dispatch_authorized':False}
    ensure(dest/'PRIVATE_VENICE_SEAL.json',seal);print('OLD_V61_ATTEMPTS=0; RESEALED_VENICE=95; GUARD_USD=9.64908230; PROXY_MAX_OUTPUT_USD=3.82052040',flush=True)
    return dest,new,m,v

def endpoint_check(data,n):
    need(data['id']==MODEL,'ENDPOINT_MODEL');rows=[x for x in data['endpoints'] if x.get('tag')==ROUTE];need(len(rows)==1,'ENDPOINT_ROUTE');e=rows[0];p=e['pricing']
    need(e['status']==0,'ENDPOINT_UNAVAILABLE');need(e.get('provider_name')=='Venice' and e.get('quantization')=='fp8','ENDPOINT_IDENTITY')
    need(0<=D(p['prompt'])<=IN and 0<=D(p['completion'])<=OUT and D(p.get('request','0'))==0,'ENDPOINT_RATE')
    for k,x in p.items():
        if k in ('prompt','completion','discount'):continue
        if k=='input_cache_read':need(0<=D(str(x))<=IN,'CACHE_RATE')
        else:need(D(str(x))==0,'UNEXPECTED_CHARGE')
    need(type(e['context_length']) is int and n+MAXOUT<=e['context_length'] and type(e['max_completion_tokens']) is int and MAXOUT<=e['max_completion_tokens'] and (e.get('max_prompt_tokens') is None or n<=e['max_prompt_tokens']),'ENDPOINT_CONTEXT')
    need({'max_tokens','temperature'}<=set(e.get('supported_parameters',[])),'ENDPOINT_PARAMETERS')
    return {'model':MODEL,'route':ROUTE,'quantization':'fp8','status':0,'prompt_rate':str(p['prompt']),'completion_rate':str(p['completion']),'cache_read_rate':p.get('input_cache_read'),'context_length':e['context_length'],'max_completion_tokens':e['max_completion_tokens'],'max_proxy_prompt':n,'context_screen_only':True}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k):return None
def opener():return urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
def get_endpoint(m,key,maxprompt,session):
    q=urllib.request.Request(ENDPOINT,method='GET',headers={'Authorization':'Bearer '+key,'Accept':'application/json'});st=time.perf_counter()
    with opener().open(q,timeout=30) as res:
        need(res.status==200,'ENDPOINT_HTTP');raw=res.read(4*1024*1024+1);need(len(raw)<=4*1024*1024,'ENDPOINT_SIZE')
    write(session/'ENDPOINT_RAW.json',raw);e=endpoint_check(json.loads(raw)['data'],maxprompt);put(session/'ENDPOINT_RECEIPT.json',{'sha256':sha(raw),'observation':e,'wall_seconds':time.perf_counter()-st});return e
@contextlib.contextmanager
def lock(root):
    root.mkdir(parents=True,exist_ok=True)
    with (root/'PROCESS.guard').open('a+b') as f:
        f.seek(0,2)
        if not f.tell():f.write(b'0');f.flush()
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:raise RuntimeError('STOP_CONCURRENT_PROCESS') from None
            try:yield
            finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            try:fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError:raise RuntimeError('STOP_CONCURRENT_PROCESS') from None
            try:yield
            finally:fcntl.flock(f.fileno(),fcntl.LOCK_UN)
def slot(root,e):return root/'attempts'/f"{e['ordinal']:02d}"/e['arm']
def guard(e):return D(e['venice_byte_guard_usd'])
def nonneg_int(x):return type(x) is int and x>=0
def optional_count(o,k):
    x=o.get(k) if isinstance(o,dict) else None;need(x is None or nonneg_int(x),'USAGE_DETAIL');return x
def receipt(raw,t,e):
    need(t['http']==200 and t['body_complete'] is True and t['raw_sha256']==sha(raw),'TRANSPORT');x=json.loads(raw);need(isinstance(x,dict) and 'error' not in x and x.get('model')==MODEL and x.get('provider')=='Venice' and isinstance(x.get('id'),str) and bool(x['id']),'RESPONSE_ROUTE');c=x['choices'];need(isinstance(c,list) and len(c)==1 and isinstance(c[0],dict),'CHOICE');c=c[0];fr=c.get('finish_reason');need(fr in ('stop','length','content_filter'),'FINISH');msg=c.get('message');need(isinstance(msg,dict) and (isinstance(msg.get('content'),str) or (fr!='stop' and msg.get('content') is None)),'CONTENT');u=x['usage'];need(isinstance(u,dict),'USAGE');i,o,n=(u.get(k) for k in ('prompt_tokens','completion_tokens','total_tokens'));need(all(nonneg_int(k) for k in (i,o,n)) and i+o==n and o<=MAXOUT,'TOKEN_COUNTS');cost=D(str(u['cost']));need(cost.is_finite() and cost>=0,'COST');pt=u.get('prompt_tokens_details');ct=u.get('completion_tokens_details');cached=optional_count(pt,'cached_tokens');reason=optional_count(ct,'reasoning_tokens');cw=optional_count(pt,'cache_write_tokens');need((cached is None or cached<=i) and (reason is None or reason<=o),'TOKEN_DETAILS')
    return {'ordinal':e['ordinal'],'arm':e['arm'],'effective_arm':e['effective_arm'],'request_sha256':e['request_sha256'],'raw_sha256':sha(raw),'transport_sha256':sha(enc(t)),'response_id':x['id'],'finish_reason':fr,'provider':x['provider'],'model':x['model'],'input_tokens':i,'output_tokens':o,'total_tokens':n,'cached_input_tokens':cached,'cache_write_tokens':cw,'reasoning_tokens':reason,'cost_usd':str(cost),'cost_above_guard':cost>guard(e),'response_wall_seconds':t['wall_seconds'],'http_header_seconds':t['header_seconds'],'body_read_seconds':t['body_seconds'],'provider_ttft_seconds':None,'provider_prefill_seconds':None,'provider_decode_tokens_per_second':None,'provider_peak_ram_bytes':None,'provider_peak_vram_bytes':None}
def send(root,base,e,key,session):
    f=request_path(base,e);pin(f,e['request_sha256']);raw=f.read_bytes();d=slot(root,e);d.mkdir(parents=True,exist_ok=False);put(d/'ATTEMPT_STARTED.json',{'ordinal':e['ordinal'],'arm':e['arm'],'request_sha256':e['request_sha256'],'session':session,'guard_usd':str(guard(e)),'utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())});q=urllib.request.Request(POST,data=raw,method='POST',headers={'Authorization':'Bearer '+key,'Content-Type':'application/json','Accept':'application/json'});need(q.data==raw,'WIRE_BYTES');st=time.perf_counter();t={'http':None,'header_seconds':None,'body_seconds':None,'body_complete':False,'raw_sha256':None,'error_type':None};b=None
    try:
        try:res=opener().open(q,timeout=600)
        except urllib.error.HTTPError as ex:res=ex
        with res:
            t['http']=res.status;t['header_seconds']=time.perf_counter()-st;bt=time.perf_counter();b=res.read(MAXBODY+1);t['body_seconds']=time.perf_counter()-bt;t['body_complete']=len(b)<=MAXBODY
            # Only allowlisted operational headers; never Authorization or raw request headers.
            t['retry_after']=res.headers.get('Retry-After');t['rate_limit_remaining']=res.headers.get('X-RateLimit-Remaining')
    except Exception as ex:t['error_type']=type(ex).__name__
    t['wall_seconds']=time.perf_counter()-st
    if b is not None:write(d/'RAW_RESPONSE.bin',b);t['raw_sha256']=sha(b)
    put(d/'TRANSPORT.json',t);need(b is not None,'UNRESOLVED_TRANSPORT');a=receipt(b,t,e);put(d/'ACCEPTED.json',a);return a
def scan(root,es):
    rows=[];seen=set();blocked=False;gap=False
    for e in es:
        d=slot(root,e);a=None;state='UNSENT';why=None
        if not d.exists():gap=True
        else:
            try:
                need(not gap,'NONPREFIX');l=read(d/'ATTEMPT_STARTED.json');need(l['ordinal']==e['ordinal'] and l['arm']==e['arm'] and l['request_sha256']==e['request_sha256'] and D(l['guard_usd'])==guard(e),'START_JOIN');need(set(p.name for p in d.iterdir())=={'ATTEMPT_STARTED.json','RAW_RESPONSE.bin','TRANSPORT.json','ACCEPTED.json'},'INCOMPLETE_ATTEMPT');a=receipt((d/'RAW_RESPONSE.bin').read_bytes(),read(d/'TRANSPORT.json'),e);need(read(d/'ACCEPTED.json')==a and a['response_id'] not in seen,'RECEIPT_DRIFT_OR_DUPLICATE');seen.add(a['response_id']);state='ACCEPTED'
            except Exception as ex:state='UNRESOLVED';why=error(ex);a=None;blocked=True;gap=True
        rows.append({'ordinal':e['ordinal'],'arm':e['arm'],'effective_arm':e['effective_arm'],'state':state,'guard_usd':str(guard(e)),'receipt':a,'stop':why})
    # Any unexpected attempt path prevents resume.
    actual={p.relative_to(root/'attempts').as_posix() for p in (root/'attempts').glob('*/*')} if (root/'attempts').exists() else set();expected={slot(root,e).relative_to(root/'attempts').as_posix() for e in es};need(actual<=expected,'UNEXPECTED_SLOT')
    return rows,blocked
def totals(rows):
    accepted=[r['receipt'] for r in rows if r['state']=='ACCEPTED'];known=sum((D(a['cost_usd']) for a in accepted),D(0));reserve=sum((D(r['guard_usd']) for r in rows if r['state']=='UNRESOLVED'),D(0));return known,reserve,accepted
def budget_ok(known,reserve,e):return known+reserve+guard(e)<=CAP
def report_rows(rows):
    return [{**r,'receipt':({k:v for k,v in r['receipt'].items() if k not in ('response_id','request_sha256')} if r['receipt'] else None)} for r in rows]
def summary(accepted):
    out={}
    for arm in (*ARMS,'ALL'):
        a=[x for x in accepted if arm=='ALL' or x['arm']==arm];out[arm]={'accepted':len(a),'input_tokens':sum(x['input_tokens'] for x in a),'output_tokens':sum(x['output_tokens'] for x in a),'total_tokens':sum(x['total_tokens'] for x in a),'cost_usd':str(sum((D(x['cost_usd']) for x in a),D(0))),'response_wall_seconds':sum(x['response_wall_seconds'] for x in a),'finish_reasons':dict(collections.Counter(x['finish_reason'] for x in a))}
        for k in ('cached_input_tokens','cache_write_tokens','reasoning_tokens'):
            out[arm][k+'_reported_count']=sum(x[k] is not None for x in a);out[arm][k+'_reported_sum']=sum(x[k] for x in a if x[k] is not None) if any(x[k] is not None for x in a) else None
    return out
def run(wp,download):
    st=time.perf_counter();cpu=time.process_time();r=load_report();base,es,m,v=preflight(wp,download,r);root=wp/'audit_results'/NAME/RID;rep={'status':'STOP_REVIEW','source_v60_sha256':PIN,'source_v60_final_request_seal_sha256':SEAL,'final_request_seal_sha256':hf(base/'PRIVATE_VENICE_SEAL.json'),'provider_route':ROUTE,'quantization':'fp8','planning_cap_usd':str(CAP),'billing_complete':False,'confirmatory':False,'gold_read':False,'new_behavioral_test_runs':0,'new_embedding_posts':0,'new_sip_posts':0,'new_image_pulls':0,'automatic_retry':False,'fallback':False,'cooldown_seconds':COOLDOWN,'session_new_model_posts_started':0,'session_cooldown_wall_seconds':0.0};key=None
    with lock(root):
        ensure(root/'DISPATCH_PLAN.json',{'seal':hf(base/'PRIVATE_VENICE_SEAL.json'),'cap_usd':str(CAP),'assignments':es});rows,blocked=scan(root,es);known,reserve,accepted=totals(rows)
        print(f'PREFLIGHT_PASS=95; ACCEPTED={len(accepted)}; KNOWN_COST_USD={known}; UNKNOWN_RESERVE_USD={reserve}; BUDGET_USD={CAP}',flush=True)
        try:
            need(not blocked,'UNRESOLVED_PRIOR_ATTEMPT');need(not any(a['cost_above_guard'] for a in accepted) and known<=CAP,'PRIOR_COST_ANOMALY')
            if len(accepted)==95:rep['status']='V62_95_RESPONSES_COMPLETE_EXPLORATORY_BILLING_PENDING'
            elif input('Type '+AUTH+' or ENTER to stop: ').strip()!=AUTH:rep['status']='V62_NOT_AUTHORIZED_NO_POST'
            else:
                session=root/'sessions'/uuid.uuid4().hex[:12];session.mkdir(parents=True);put(session/'AUTHORIZATION.json',{'authorization':AUTH,'cap_usd':str(CAP),'source_seal':hf(base/'PRIVATE_VENICE_SEAL.json'),'prior_accepted':len(accepted)})
                with warnings.catch_warnings():
                    warnings.simplefilter('error',getpass.GetPassWarning);key=getpass.getpass('OpenRouter API key (hidden, not saved): ').strip()
                need(bool(key) and not any(c.isspace() for c in key),'KEY_INVALID');rep['endpoint']=get_endpoint(m,key,r['total']['max_proxy_screen_prompt_tokens'],session)
                seen={a['response_id'] for a in accepted};start=len(accepted)
                for e in es[start:]:
                    if not budget_ok(known,reserve,e):rep['status']='V62_BUDGET_PAUSED_NO_POST';break
                    if start>0 or rep['session_new_model_posts_started']>0:
                        ct=time.perf_counter();time.sleep(COOLDOWN);rep['session_cooldown_wall_seconds']+=time.perf_counter()-ct
                    print(f"POST_ORDINAL={e['ordinal']}; ARM={e['arm']}; NEXT_GUARD_USD={guard(e)}",flush=True)
                    rep['session_new_model_posts_started']+=1;a=send(root,base,e,key,session.name);need(a['response_id'] not in seen,'DUPLICATE_RESPONSE_ID');seen.add(a['response_id']);known+=D(a['cost_usd']);accepted.append(a);print(f'ACCEPTED={len(accepted)}/95; COST_USD={known}; FINISH={a["finish_reason"]}',flush=True);need(not a['cost_above_guard'] and known<=CAP,'COST_ANOMALY')
                else:rep['status']='V62_95_RESPONSES_COMPLETE_EXPLORATORY_BILLING_PENDING'
        except (Exception,KeyboardInterrupt) as ex:rep['status']='STOP_REVIEW';rep['stop']=error(ex)
        finally:
            key=None;rows,blocked=scan(root,es);known,reserve,accepted=totals(rows);rep.update(accepted_requests=len(accepted),unsent=sum(x['state']=='UNSENT' for x in rows),unresolved=sum(x['state']=='UNRESOLVED' for x in rows),cumulative_attempt_slots=sum(x['state']!='UNSENT' for x in rows),known_cost_usd=str(known),unknown_reserve_usd=str(reserve),by_arm=summary(accepted),assignments=report_rows(rows),wall_seconds=time.perf_counter()-st,client_cpu_seconds=time.process_time()-cpu,client_process_resources=v.resources())
            if blocked:rep['status']='STOP_REVIEW'
            z=download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
            with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',json.dumps(rep,indent=2,sort_keys=True,allow_nan=False))
            for k in ('status','stop','accepted_requests','unsent','unresolved','cumulative_attempt_slots','session_new_model_posts_started','known_cost_usd','unknown_reserve_usd','by_arm'):print(k.upper()+'='+str(rep.get(k,'NONE')))
            print('SAFE_RESULT='+str(z)+' SHA256='+hf(z))
    return 0 if rep['status']=='V62_95_RESPONSES_COMPLETE_EXPLORATORY_BILLING_PENDING' else 62
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);a=p.parse_args();need(not os.environ.get('OPENROUTER_API_KEY') and not sys.flags.optimize,'KEY_OR_OPTIMIZE');
    need((a.wp2/'audit_results'/OLD/RID/'DISPATCH_PLAN.json').is_file(),'OLD_PLAN_MISSING')
    with lock(a.wp2/'audit_results'/OLD/RID):
        raise SystemExit(run(a.wp2,a.download))
