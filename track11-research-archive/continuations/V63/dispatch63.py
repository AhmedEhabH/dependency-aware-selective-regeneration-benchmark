"""Single explicit resubmission after observed HTTP 401; immutable V62 evidence."""
import argparse, json, os, re, sys, time, uuid, zipfile, urllib.request, urllib.error
from pathlib import Path as P
from decimal import Decimal as D
import dispatch62 as d
H=P(__file__).resolve().parent
NAME='T11_V63_RQ3_AUTHENTICATED_VENICE_CONTINUATION'
AUTH='AUTHORIZE_V63_401_RESUBMIT_AND_95_VENICE_USD_10'
OLD_REPORT='f85c26420487a7b751ad543e77cdea19cc4a01578341d6e92f86d85695bfaf4c'
OLD_SEAL='adf056c65b2fbf16fc16edaeb010964e3a75bfd9c4b50000de9eff355c5ca895'
OLD_RAW='6faf1b143addca514302d08060df34ba407457f06d73add7ca78af04a158c8f9'
OLD_MAN='dbedea76f1df7fbba6195fe61c5699db9062c1186c67e380cb36daaf800c3fe4'
OLD_CODE='196a18435ffde99dca57180f6150ad967fbbcc0b4d4823c56b654ef89112dc5c'
RESERVE=D('0.16126010'); KEY_URL='https://openrouter.ai/api/v1/key'
need=d.need

def previous_report():
    p=H/'V62_SAFE.zip';d.pin(p,OLD_REPORT)
    with zipfile.ZipFile(p) as z:
        need(z.namelist()==['REPORT.json'] and z.testzip() is None,'V62_ZIP');r=json.loads(z.read('REPORT.json'))
    need(r['status']=='STOP_REVIEW' and r['stop']=='STOP_UNRESOLVED_PRIOR_ATTEMPT' and r['final_request_seal_sha256']==OLD_SEAL and r['provider_route']==d.ROUTE,'V62_STATUS')
    need(r['accepted_requests']==r['session_new_model_posts_started']==0 and r['unsent']==94 and r['unresolved']==r['cumulative_attempt_slots']==1 and D(r['known_cost_usd'])==0 and D(r['unknown_reserve_usd'])==RESERVE,'V62_COUNTS')
    return r

def check_prior(root,base,es,r):
    need(len(es)==95 and (es[0]['ordinal'],es[0]['arm'])==(1,'ADAPTIVE_COMPACT') and d.guard(es[0])==RESERVE,'V62_FIRST_SLOT')
    d.pin(base/'PRIVATE_VENICE_SEAL.json',OLD_SEAL)
    need(d.read(root/'DISPATCH_PLAN.json')=={'seal':OLD_SEAL,'cap_usd':'10.00','assignments':es},'V62_PLAN')
    rows,blocked=d.scan(root,es)
    need(blocked and d.report_rows(rows)==r['assignments'] and rows[0]['state']=='UNRESOLVED' and all(x['state']=='UNSENT' for x in rows[1:]),'V62_SCAN')
    p=d.slot(root,es[0]);need({x.name for x in p.iterdir()}=={'ATTEMPT_STARTED.json','TRANSPORT.json','RAW_RESPONSE.bin'},'V62_FILES')
    start=d.read(p/'ATTEMPT_STARTED.json');need(start['ordinal']==1 and start['arm']==es[0]['arm'] and start['request_sha256']==es[0]['request_sha256'] and D(start['guard_usd'])==RESERVE,'V62_JOIN')
    d.pin(p/'RAW_RESPONSE.bin',OLD_RAW); raw=d.read(p/'RAW_RESPONSE.bin');t=d.read(p/'TRANSPORT.json')
    need(raw=={'error':{'code':401,'message':'User not found.'}} and t['http']==401 and t['body_complete'] is True and t['error_type'] is None and t['raw_sha256']==OLD_RAW,'V62_NOT_EXACT_AUTH_REJECTION')
    need(t['wall_seconds']==4.325703499998781 and t['header_seconds']==4.320116099988809 and t['body_seconds']==0.00554639998881612,'V62_TIMING')
    s=root/'sessions'/start['session'];need(re.fullmatch('[0-9a-f]{12}',start['session']) is not None,'V62_SESSION_ID')
    a=d.read(s/'AUTHORIZATION.json');need(a=={'authorization':d.AUTH,'cap_usd':'10.00','source_seal':OLD_SEAL,'prior_accepted':0},'V62_AUTH_JOIN')
    ep=d.read(s/'ENDPOINT_RECEIPT.json');d.pin(s/'ENDPOINT_RAW.json',ep['sha256']);need(ep['observation']['route']==d.ROUTE and ep['observation']['status']==0,'V62_ENDPOINT_JOIN')
    return {'classification':'HTTP_401_AUTH_REJECTION_NO_ACCEPTED_GENERATION_BILLING_UNVERIFIED','old_report_sha256':OLD_REPORT,'old_seal_sha256':OLD_SEAL,'old_raw_sha256':OLD_RAW,'old_transport_sha256':d.hf(p/'TRANSPORT.json'),'old_start_sha256':d.hf(p/'ATTEMPT_STARTED.json'),'old_http_posts_started':1,'old_cost_reserve_usd':str(RESERVE),'old_reported_cost_usd':'0','old_wall_seconds':t['wall_seconds'],'resubmission_requires_explicit_authorization':True}

def key_format(k):
    return bool(re.fullmatch(r'sk-or-[A-Za-z0-9_-]{10,240}',k)) and k.count('sk-or-')==1

def auth_check(key,session,required):
    need(key_format(key),'KEY_FORMAT_OR_MULTIPLE_PASTE')
    q=urllib.request.Request(KEY_URL,method='GET',headers={'Authorization':'Bearer '+key,'Accept':'application/json'})
    t=time.perf_counter()
    try:
        with d.opener().open(q,timeout=30) as res:
            need(res.status==200,'KEY_HTTP');raw=res.read(1024*1024+1);need(len(raw)<=1024*1024,'KEY_RESPONSE_SIZE')
    except urllib.error.HTTPError as ex:
        d.put(session/'KEY_VALIDATION.json',{'http':ex.code,'wall_seconds':time.perf_counter()-t,'valid':False});raise RuntimeError('STOP_KEY_HTTP_'+str(ex.code)) from None
    obj=json.loads(raw)['data'];need(isinstance(obj,dict) and 'limit_remaining' in obj,'KEY_RESPONSE_SHAPE')
    rem=obj['limit_remaining'];valid=rem is None or (type(rem) in (int,float) and D(str(rem)).is_finite() and D(str(rem))>=required)
    # Do not retain raw key metadata, label, identity, or secret.
    d.put(session/'KEY_VALIDATION.json',{'http':200,'valid':True,'limit_remaining_usd':str(rem) if rem is not None else None,'required_remaining_guard_usd':str(required),'limit_guard_pass':valid,'wall_seconds':time.perf_counter()-t})
    need(valid,'KEY_LIMIT_INSUFFICIENT');print('KEY_HTTP_STATUS=200; API_KEY_VALID=YES',flush=True)

def run(wp,download,root,base,es,m,v,r,old):
    st=time.perf_counter();cpu=time.process_time();key=None
    rep={'status':'STOP_REVIEW','source_v62_seal_sha256':OLD_SEAL,'source_v62_report_sha256':OLD_REPORT,'provider_route':d.ROUTE,'quantization':'fp8','historical_auth_rejection':old,'prior_401_billing_reserve_usd':str(RESERVE),'planning_cap_usd':str(d.CAP),'billing_complete':False,'confirmatory':False,'gold_read':False,'automatic_retry':False,'fallback':False,'new_embedding_posts':0,'new_sip_posts':0,'new_behavioral_test_runs':0,'new_image_pulls':0,'session_new_model_posts_started':0,'session_cooldown_wall_seconds':0.0}
    d.ensure(root/'DISPATCH_PLAN.json',{'seal':OLD_SEAL,'cap_usd':'10.00','assignments':es,'prior_401':old})
    rows,blocked=d.scan(root,es);known,reserve,accepted=d.totals(rows)
    try:
        need(not blocked,'UNRESOLVED_V63_ATTEMPT');need(known+RESERVE<=d.CAP and not any(a['cost_above_guard'] for a in accepted),'PRIOR_COST_ANOMALY')
        print(f'PREFLIGHT_PASS=95; PRIOR_HTTP_401=1; ACCEPTED={len(accepted)}; KNOWN_COST_USD={known}; HISTORICAL_RESERVE_USD={RESERVE}',flush=True)
        if len(accepted)==95:rep['status']='V63_95_RESPONSES_COMPLETE_EXPLORATORY_BILLING_PENDING'
        elif sys.stdin.readline().rstrip('\r\n')!=AUTH:rep['status']='V63_NOT_AUTHORIZED_NO_POST'
        else:
            key=sys.stdin.readline(512).rstrip('\r\n');need(key_format(key),'KEY_FORMAT_OR_MULTIPLE_PASTE');need(sys.stdin.read(1)=='','UNEXPECTED_STDIN')
            session=root/'sessions'/uuid.uuid4().hex[:12];session.mkdir(parents=True);d.put(session/'AUTHORIZATION.json',{'authorization':AUTH,'cap_usd':'10.00','source_seal':OLD_SEAL,'prior_accepted':len(accepted),'historical_401_reserve_usd':str(RESERVE)})
            required=sum((d.guard(e) for e in es[len(accepted):]),D(0));need(known+RESERVE+required<=d.CAP,'FULL_REMAINING_GUARD')
            auth_check(key,session,required+RESERVE);rep['endpoint']=d.get_endpoint(m,key,r['total']['max_proxy_screen_prompt_tokens'],session);print('VENICE_ENDPOINT_PASS=YES',flush=True)
            seen={a['response_id'] for a in accepted};start=len(accepted)
            for e in es[start:]:
                if not d.budget_ok(known,RESERVE,e):rep['status']='V63_BUDGET_PAUSED_NO_POST';break
                if start>0 or rep['session_new_model_posts_started']>0:
                    t=time.perf_counter();time.sleep(d.COOLDOWN);rep['session_cooldown_wall_seconds']+=time.perf_counter()-t
                print(f"POST_ORDINAL={e['ordinal']}; ARM={e['arm']}; NEXT_GUARD_USD={d.guard(e)}",flush=True)
                rep['session_new_model_posts_started']+=1;a=d.send(root,base,e,key,session.name);need(a['response_id'] not in seen,'DUPLICATE_RESPONSE_ID');seen.add(a['response_id']);known+=D(a['cost_usd']);accepted.append(a);print(f'ACCEPTED={len(accepted)}/95; COST_USD={known}; FINISH={a["finish_reason"]}',flush=True);need(not a['cost_above_guard'] and known+RESERVE<=d.CAP,'COST_ANOMALY')
            else:rep['status']='V63_95_RESPONSES_COMPLETE_EXPLORATORY_BILLING_PENDING'
    except (Exception,KeyboardInterrupt) as ex:rep['stop']=d.error(ex);rep['status']='STOP_REVIEW'
    finally:
        key=None;rows,blocked=d.scan(root,es);known,reserve,accepted=d.totals(rows);rep.update(accepted_requests=len(accepted),unsent=sum(x['state']=='UNSENT' for x in rows),unresolved=sum(x['state']=='UNRESOLVED' for x in rows),v63_attempt_slots=sum(x['state']!='UNSENT' for x in rows),cumulative_attempt_slots_including_v62=1+sum(x['state']!='UNSENT' for x in rows),known_cost_usd=str(known),new_unknown_reserve_usd=str(reserve),unknown_reserve_usd=str(reserve+RESERVE),by_arm=d.summary(accepted),assignments=d.report_rows(rows),wall_seconds=time.perf_counter()-st,client_cpu_seconds=time.process_time()-cpu,client_process_resources=v.resources())
        if blocked:rep['status']='STOP_REVIEW'
        z=download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
        with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',json.dumps(rep,indent=2,sort_keys=True,allow_nan=False))
        for k in ('status','stop','accepted_requests','unsent','unresolved','v63_attempt_slots','cumulative_attempt_slots_including_v62','session_new_model_posts_started','known_cost_usd','unknown_reserve_usd','by_arm'):print(k.upper()+'='+str(rep.get(k,'NONE')),flush=True)
        print('SAFE_RESULT='+str(z)+' SHA256='+d.hf(z),flush=True)
    return 0 if rep['status']=='V63_95_RESPONSES_COMPLETE_EXPLORATORY_BILLING_PENDING' else 63

def main(wp,download):
    need(not os.environ.get('OPENROUTER_API_KEY') and not sys.flags.optimize,'KEY_OR_OPTIMIZE')
    kit=wp/'kits'/d.NAME;d.pin(kit/'SHA256SUMS.txt',OLD_MAN);d.pin(kit/'dispatch62.py',OLD_CODE);d.pin(H/'dispatch62.py',OLD_CODE)
    oldroot=wp/'audit_results'/d.NAME/d.RID;old61=wp/'audit_results'/d.OLD/d.RID;root=wp/'audit_results'/NAME/d.RID
    need((oldroot/'DISPATCH_PLAN.json').is_file() and (old61/'DISPATCH_PLAN.json').is_file(),'PRIOR_PLAN_MISSING');d.pin(oldroot/'sealed'/'PRIVATE_VENICE_SEAL.json',OLD_SEAL)
    with d.lock(old61),d.lock(oldroot),d.lock(root):
        r=d.load_report();base,es,m,v=d.preflight(wp,download,r);old=check_prior(oldroot,base,es,previous_report());need(sum(d.guard(e) for e in es)+RESERVE==D('9.81034240')<d.CAP,'TOTAL_GUARD');return run(wp,download,root,base,es,m,v,r,old)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);a=p.parse_args()
    try:raise SystemExit(main(a.wp2,a.download))
    except Exception as ex:print(d.error(ex),flush=True);raise SystemExit(63) from None
