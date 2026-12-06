"""V61: send exact V60 sealed bodies only after explicit local authorization. No evaluator."""
import argparse, collections, contextlib, getpass, hashlib, importlib.util, json, os, re, sys, time, urllib.request, urllib.error, uuid, zipfile, warnings
from pathlib import Path as P
from decimal import Decimal as D
H=P(__file__).resolve().parent
NAME='T11_V61_RQ3_QWEN_REPAIR_DISPATCH'; V60='T11_V60_RQ3_PARSER_COMPATIBILITY'; RID='30c07c1823db'
PIN='57e8dd779a050c92e9ad179361d42f38d3d73b82a70e040d13a0b00e299a1fa1'; SEAL='e02d9724f330e99674c21c5520c0815c1b7917d6b35e97010db14ad82362d83a'
MAN60='7cc9ebe39204abbafb5dae64f198881d2658a1f8a8997d403b325c4e829a7606'; CODE60='881ec3d4e7825f944a421bd5c833efffa695e7e702b5465b8464c76e95dfa37f'
MODEL='qwen/qwen3-coder'; ROUTE='deepinfra/turbo'; PROVIDER={'order':[ROUTE],'allow_fallbacks':False}; MAXOUT=16384; IN=D('0.0000003'); OUT=D('0.000001'); CAP=D('8.00'); COOLDOWN=20; MAXBODY=16*1024*1024
AUTH='AUTHORIZE_V61_95_QWEN_REPAIRS_USD_8_NO_RETRY'; STATUS='V60_95_PARSER_COMPATIBLE_REQUESTS_ENDPOINT_OBSERVED_NOT_AUTHORIZED'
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
def preflight(wp,download,r):
    kit=wp/'kits'/V60;pin(kit/'SHA256SUMS.txt',MAN60);pin(kit/'preflight60.py',CODE60)
    spec=importlib.util.spec_from_file_location('v60_pinned',kit/'preflight60.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    v=m.v59(wp);need('preflight60.py' in v.manifest(kit,MAN60),'V60_MANIFEST');m.parser_path(wp)
    r59=m.load59(download/f'{m.V59}_SAFE_RESULT_{m.RID}.zip');m.report_check(r59,v)
    base=wp/'audit_results'/V60/RID;need(read(base/'REPORT.json')==r,'LOCAL_V60_REPORT');pin(base/'ENDPOINT_RAW_LOCAL.json',r['endpoint_receipt_sha256']);need(m.endpoint_check(read(base/'ENDPOINT_RAW_LOCAL.json')['data'],r['total']['max_proxy_screen_prompt_tokens'])==r['endpoint'],'ENDPOINT_JOIN')
    pin(base/'PRIVATE_REPAIR_FINAL_SEAL.json',SEAL);s=read(base/'PRIVATE_REPAIR_FINAL_SEAL.json')
    want={'status':'V60_PARSER_COMPATIBLE_REQUESTS_RESEALED_NOT_AUTHORIZED','source_v59_sha256':m.PIN59,'source_candidate_seal_sha256':r['source_candidate_seal_sha256'],'scoring_seal_sha256':v.SEAL58,'protocol_sha256':v.PROTOCOL,'roster_sha256':v.ROSTER,'renderer59_sha256':m.RENDER59,'amendment_code_sha256':CODE60,'parser_sha256':m.PARSER,'tokenizer_sha256':r['proxy_tokenizer_sha256'],'model':MODEL,'provider':PROVIDER,'max_tokens':MAXOUT,'temperature':0,'context_screen_only':True,'parser_fixture_checks_passed':True,'dispatch_authorized':False}
    need(all(s[k]==x for k,x in want.items()),'V60_SEAL');oldbase=wp/'audit_results'/m.V59/m.RID;pin(oldbase/'PRIVATE_REPAIR_CANDIDATE_SEAL.json',r['source_candidate_seal_sha256']);old=read(oldbase/'PRIVATE_REPAIR_CANDIDATE_SEAL.json')['entries']
    b58=wp/'audit_results'/'T11_V58_RQ3_FROZEN_SCORING'/'12b80a22d5ed';pin(b58/'PRIVATE_SCORING_SEAL.json',v.SEAL58);s58=read(b58/'PRIVATE_SCORING_SEAL.json')
    b52=wp/'audit_results'/'T11_V52_RQ3_PROTOCOL_FREEZE'/v.RID;pin(b52/'ADMISSION.json',v.ADMISSION);pin(b52/'PUBLIC_INPUT_ROSTER_LOCAL.json',v.ROSTER);pin(wp/'kits'/'T11_V52_RQ3_PROTOCOL_FREEZE'/'PROTOCOL.md',v.PROTOCOL);roster=read(b52/'PUBLIC_INPUT_ROSTER_LOCAL.json')['tasks']
    es=s['entries'];need(len(es)==len(old)==95 and len(roster)==len(s58['tasks'])==19 and [(e['ordinal'],e['arm']) for e in es]==[(j,a) for j in range(1,20) for a in order(j)],'ORDER')
    public=[a for t in r['tasks'] for a in t['assignments']];need(len(public)==95,'REPORT_COUNT')
    for j in range(1,20):
        rr=roster[j-1];ss=s58['tasks'][j-1];sf=b58/f'{j:02d}'/'PRIVATE_SCOPES.json';pin(sf,ss['scopes_sha256']);sc=read(sf);p=sc['policies'];need(sc['adaptive_route']==v.route(len(sc['S']),len(sc['R'])),'ROUTE')
        g={e['arm']:e for e in es[(j-1)*5:j*5]};need(g['NATIVE_LIKE']['context_sha256']==g['SOFT']['context_sha256']==g['HARD_COMMON']['context_sha256'] and g['ADAPTIVE_COMPACT']['request_sha256']==g[sc['adaptive_route']]['request_sha256'],'MATCHED')
        for e,o,t in zip(es[(j-1)*5:j*5],old[(j-1)*5:j*5],public[(j-1)*5:j*5],strict=True):
            a=e['arm'];need({k:x for k,x in e.items() if k not in PRIVATE}==t and e['instance_id']==rr['instance_id']==ss['instance_id'] and e['parent']==rr['parent']==ss['parent'],'TASK_JOIN');need(e['previous_request_sha256']==o['request_sha256'] and all(e[k]==o[k] for k in ('ordinal','arm','instance_id','parent','policy_sha256','context_sha256','effective_arm','read_files','write_files','guidance_files','read_source_bytes')),'OLD_JOIN')
            f=request_path(base,e);f0=request_path(oldbase,o);pin(f,e['request_sha256']);pin(f0,o['request_sha256']);q=read(f);need(f.read_bytes()==enc(m.amend_request(read(f0),v)) and len(f.read_bytes())==e['request_bytes'],'EXACT_AMENDMENT');m.check_old_metrics(e,q)
            pol=f.with_name('POLICY.json');pin(pol,e['policy_sha256']);pin(f0.with_name('POLICY.json'),e['policy_sha256']);need(read(pol)==p[a] and e['effective_arm']==(sc['adaptive_route'] if a=='ADAPTIVE_COMPACT' else a),'POLICY')
    need(m.aggregate(es)==r['total'] and {a:m.aggregate([e for e in es if e['arm']==a]) for a in ARMS}==r['by_arm'],'AGGREGATE')
    return base,es,m,v
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k):return None
def opener():return urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
def get_endpoint(m,key,maxprompt,session):
    q=urllib.request.Request(ENDPOINT,method='GET',headers={'Authorization':'Bearer '+key,'Accept':'application/json'});st=time.perf_counter()
    with opener().open(q,timeout=30) as res:
        need(res.status==200,'ENDPOINT_HTTP');raw=res.read(4*1024*1024+1);need(len(raw)<=4*1024*1024,'ENDPOINT_SIZE')
    write(session/'ENDPOINT_RAW.json',raw);e=m.endpoint_check(json.loads(raw)['data'],maxprompt);put(session/'ENDPOINT_RECEIPT.json',{'sha256':sha(raw),'observation':e,'wall_seconds':time.perf_counter()-st});return e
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
def guard(e):return D(e['historical_byte_guard_usd'])
def nonneg_int(x):return type(x) is int and x>=0
def optional_count(o,k):
    x=o.get(k) if isinstance(o,dict) else None;need(x is None or nonneg_int(x),'USAGE_DETAIL');return x
def receipt(raw,t,e):
    need(t['http']==200 and t['body_complete'] is True and t['raw_sha256']==sha(raw),'TRANSPORT');x=json.loads(raw);need(isinstance(x,dict) and 'error' not in x and x.get('model')==MODEL and x.get('provider')=='DeepInfra' and isinstance(x.get('id'),str) and bool(x['id']),'RESPONSE_ROUTE');c=x['choices'];need(isinstance(c,list) and len(c)==1 and isinstance(c[0],dict),'CHOICE');c=c[0];fr=c.get('finish_reason');need(fr in ('stop','length','content_filter'),'FINISH');msg=c.get('message');need(isinstance(msg,dict) and (isinstance(msg.get('content'),str) or (fr!='stop' and msg.get('content') is None)),'CONTENT');u=x['usage'];need(isinstance(u,dict),'USAGE');i,o,n=(u.get(k) for k in ('prompt_tokens','completion_tokens','total_tokens'));need(all(nonneg_int(k) for k in (i,o,n)) and i+o==n and o<=MAXOUT,'TOKEN_COUNTS');cost=D(str(u['cost']));need(cost.is_finite() and cost>=0,'COST');pt=u.get('prompt_tokens_details');ct=u.get('completion_tokens_details');cached=optional_count(pt,'cached_tokens');reason=optional_count(ct,'reasoning_tokens');cw=optional_count(pt,'cache_write_tokens');need((cached is None or cached<=i) and (reason is None or reason<=o),'TOKEN_DETAILS')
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
    st=time.perf_counter();cpu=time.process_time();r=load_report();base,es,m,v=preflight(wp,download,r);root=wp/'audit_results'/NAME/RID;rep={'status':'STOP_REVIEW','source_v60_sha256':PIN,'final_request_seal_sha256':SEAL,'planning_cap_usd':str(CAP),'billing_complete':False,'confirmatory':False,'gold_read':False,'new_behavioral_test_runs':0,'new_embedding_posts':0,'new_sip_posts':0,'new_image_pulls':0,'automatic_retry':False,'fallback':False,'cooldown_seconds':COOLDOWN,'session_new_model_posts_started':0,'session_cooldown_wall_seconds':0.0};key=None
    with lock(root):
        ensure(root/'DISPATCH_PLAN.json',{'seal':SEAL,'cap_usd':str(CAP),'assignments':es});rows,blocked=scan(root,es);known,reserve,accepted=totals(rows)
        print(f'PREFLIGHT_PASS=95; ACCEPTED={len(accepted)}; KNOWN_COST_USD={known}; UNKNOWN_RESERVE_USD={reserve}; BUDGET_USD={CAP}',flush=True)
        try:
            need(not blocked,'UNRESOLVED_PRIOR_ATTEMPT');need(not any(a['cost_above_guard'] for a in accepted) and known<=CAP,'PRIOR_COST_ANOMALY')
            if len(accepted)==95:rep['status']='V61_95_RESPONSES_COMPLETE_EXPLORATORY_BILLING_PENDING'
            elif input('Type '+AUTH+' or ENTER to stop: ').strip()!=AUTH:rep['status']='V61_NOT_AUTHORIZED_NO_POST'
            else:
                session=root/'sessions'/uuid.uuid4().hex[:12];session.mkdir(parents=True);put(session/'AUTHORIZATION.json',{'authorization':AUTH,'cap_usd':str(CAP),'source_seal':SEAL,'prior_accepted':len(accepted)})
                with warnings.catch_warnings():
                    warnings.simplefilter('error',getpass.GetPassWarning);key=getpass.getpass('OpenRouter API key (hidden, not saved): ').strip()
                need(bool(key) and not any(c.isspace() for c in key),'KEY_INVALID');rep['endpoint']=get_endpoint(m,key,r['total']['max_proxy_screen_prompt_tokens'],session)
                seen={a['response_id'] for a in accepted};start=len(accepted)
                for e in es[start:]:
                    if not budget_ok(known,reserve,e):rep['status']='V61_BUDGET_PAUSED_NO_POST';break
                    if start>0 or rep['session_new_model_posts_started']>0:
                        ct=time.perf_counter();time.sleep(COOLDOWN);rep['session_cooldown_wall_seconds']+=time.perf_counter()-ct
                    print(f"POST_ORDINAL={e['ordinal']}; ARM={e['arm']}; NEXT_GUARD_USD={guard(e)}",flush=True)
                    rep['session_new_model_posts_started']+=1;a=send(root,base,e,key,session.name);need(a['response_id'] not in seen,'DUPLICATE_RESPONSE_ID');seen.add(a['response_id']);known+=D(a['cost_usd']);accepted.append(a);print(f'ACCEPTED={len(accepted)}/95; COST_USD={known}; FINISH={a["finish_reason"]}',flush=True);need(not a['cost_above_guard'] and known<=CAP,'COST_ANOMALY')
                else:rep['status']='V61_95_RESPONSES_COMPLETE_EXPLORATORY_BILLING_PENDING'
        except (Exception,KeyboardInterrupt) as ex:rep['status']='STOP_REVIEW';rep['stop']=error(ex)
        finally:
            key=None;rows,blocked=scan(root,es);known,reserve,accepted=totals(rows);rep.update(accepted_requests=len(accepted),unsent=sum(x['state']=='UNSENT' for x in rows),unresolved=sum(x['state']=='UNRESOLVED' for x in rows),cumulative_attempt_slots=sum(x['state']!='UNSENT' for x in rows),known_cost_usd=str(known),unknown_reserve_usd=str(reserve),by_arm=summary(accepted),assignments=report_rows(rows),wall_seconds=time.perf_counter()-st,client_cpu_seconds=time.process_time()-cpu,client_process_resources=v.resources())
            if blocked:rep['status']='STOP_REVIEW'
            z=download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
            with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',json.dumps(rep,indent=2,sort_keys=True,allow_nan=False))
            for k in ('status','stop','accepted_requests','unsent','unresolved','cumulative_attempt_slots','session_new_model_posts_started','known_cost_usd','unknown_reserve_usd','by_arm'):print(k.upper()+'='+str(rep.get(k,'NONE')))
            print('SAFE_RESULT='+str(z)+' SHA256='+hf(z))
    return 0 if rep['status']=='V61_95_RESPONSES_COMPLETE_EXPLORATORY_BILLING_PENDING' else 61
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);a=p.parse_args();need(not os.environ.get('OPENROUTER_API_KEY') and not sys.flags.optimize,'KEY_OR_OPTIMIZE');raise SystemExit(run(a.wp2,a.download))
