"""V39: preserve 72 V38 bodies; add 72 sealed SIP/dense bodies. No model traffic."""
import argparse, collections, decimal, json, os, pathlib, socket, time, uuid, zipfile
from unittest.mock import patch
import preflight38 as b
import run22 as v
import qualify30 as q
import telemetry36 as tm
P=pathlib.Path; H=P(__file__).resolve().parent
NAME='T11_DJANGO_BASELINE_EXTENSION_V39_20261128'
PIN38='38bac325fb0b6308911ef66a58b84d07d7231a9bf62498ab475a50bfa5b1a026'
RID38='099b52f6f5f8'; ARMS=('BM25','RMCSS','SIP','DENSE_K5'); NEW=('SIP','DENSE_K5'); MODELS=b.MODELS; IDS=b.IDS
need=v.need; pin=v.pin; read=v.read; put=v.put; hf=v.hf
ACCEPT='ACCEPT_V39_EXPLORATORY_BASELINE_EXTENSION_NO_PAID_CALLS'

def source():
    pin(H/'V38_SAFE.zip',PIN38)
    with zipfile.ZipFile(H/'V38_SAFE.zip') as z:
        need(z.testzip() is None and z.namelist()==['REPORT.json'],'V38_ZIP'); r=json.loads(z.read('REPORT.json'))
    need(r['status']=='FRESH_SELECTION_EVALUATED_72_REPAIR_REQUESTS_SEALED_EXPLORATORY_ONLY' and r['protocol_sha256']==b.PROTOCOL and r['sip_ledger_sha256']==b.LEDGER37 and r['repair_requests_sealed']==72 and r['selection_tasks_evaluated']==18 and r['dispatch_authorized'] is False and r['confirmatory'] is False and r['new_repair_posts']==0,'V38_STATUS')
    b.index(r['tasks']);b.index(r['selection_tasks']);return r

def coverage_class(x):
    g,t=x['gold'],x['tp'];need(0<=t<=g and x['fn']==g-t and x['fp']==x['selected']-t and x['fp']>=0,'COVERAGE_COUNTS')
    return 'UNDEFINED' if g==0 else 'FULL' if t==g else 'ZERO' if t==0 else 'PARTIAL'

def coverage(r):
    rows=[]
    for t in r['selection_tasks']:
        for arm in b.DIAGS:
            f=t['fidelity_full_non_test'][arm];e=t['fidelity_eligible_universe'][arm]
            need(f['gold']==t['gold_count'] and e['gold']==t['eligible_gold_count'] and f['gold']-e['gold']==t['gold_outside_universe_count'] and f['tp']==e['tp'],'GOLD_DENOMINATOR')
            for x in (f,e):
                cls=coverage_class(x);need(x['recall']==(x['tp']/x['gold'] if x['gold'] else None) and x['full_coverage']==(None if not x['gold'] else cls=='FULL'),'COVERAGE_RECONCILE')
            rows.append({'instance_id':t['instance_id'],'arm':arm,'full_reference':f,'eligible_reference':e,'coverage_class':coverage_class(f),'eligible_coverage_class':coverage_class(e),'outside_universe_count':t['gold_outside_universe_count'],'f2p_total':t['f2p_total'],'p2p_total':t['p2p_total'],'preservation_applicable':t['preservation_applicable']})
    totals={a:{k:sum(x['coverage_class']==k for x in rows if x['arm']==a) for k in ('ZERO','PARTIAL','FULL','UNDEFINED')} for a in b.DIAGS}
    need(all(sum(x.values())==18 for x in totals.values()),'COVERAGE_COHORT')
    return {'rows':rows,'counts':totals,'outside_universe_total':sum(t['gold_outside_universe_count'] for t in r['selection_tasks']),'outside_universe_tasks':sum(t['gold_outside_universe_count']>0 for t in r['selection_tasks']),'source_v38_sha256':PIN38,'behavioral_outcomes':'NOT_RUN','gold_use':'EVALUATION_ONLY_NEVER_POLICY_FEATURE'}

def order():
    # cyclic rotation and alternating direction; fixed before any repair response. Old bodies unchanged; V38 order superseded.
    return [(i,m,a) for j,i in enumerate(IDS) for m in (MODELS if j%2==0 else MODELS[::-1]) for a in ((ARMS[j%4:]+ARMS[:j%4]) if j%2==0 else (ARMS[j%4:]+ARMS[:j%4])[::-1])]

def request_contract(p,model,expected):
    pin(p,expected);r=read(p);need(r['max_tokens']==16384 and r['temperature']==0 and r['usage']=={'include':True},'REQUEST_OPTIONS')
    if model=='QWEN':v.convert(r)
    else:
        from contract import validate
        validate(r)
    return r

def checked_copy(src,dst,h):
    pin(src,h);dst.parent.mkdir(parents=True,exist_ok=True)
    with dst.open('xb') as f:f.write(src.read_bytes())
    pin(dst,h)

def build(wp,out,r,old,a):
    src,_,_=b.paths(wp);prior=wp/'audit_results'/'T11_DJANGO_FRESH_REPAIR_PREFLIGHT_V38_20261128'/RID38
    pin(prior/'NONORACLE_SEAL.json',old['nonoracle_seal_sha256']);pin(prior/'FINAL_SEAL.json',old['final_seal_sha256']);oldseal=read(prior/'NONORACLE_SEAL.json');need(read(prior/'FINAL_SEAL.json')=={k:x for k,x in old.items() if k not in ('final_seal_sha256','wall_seconds','host_client_cpu_seconds','client_process_resources')},'FINAL38_CONTENT')
    need(oldseal['tasks']==old['tasks'] and oldseal['cohort']==IDS and oldseal['protocol_sha256']==b.PROTOCOL,'NONORACLE38_CONTENT');b.verify_nonoracle(prior,oldseal)
    pin(src/'PREP_ROSTER.json',a[29]['prep_roster_sha256']);rs=b.index(read(src/'PREP_ROSTER.json')['tasks']);a29=b.index(a[29]['tasks']);a35=b.index(a[35]['tasks']);_,v35,_=b.paths(wp)
    need(json.loads(v.cmd(v.D+['image','inspect',v.LANE]).stdout)[0]['Id']==v.LANE,'LANE_IMAGE')
    oldentries={(x['instance_id'],x['model'],x['arm']):x for x in oldseal['entries']};need(len(oldentries)==72,'OLD_ENTRIES')
    records={};r['tasks']=[]
    for t in old['tasks']:
        i=t['instance_id'];start=time.perf_counter();cpu=time.process_time();print('EXTEND='+i,flush=True)
        p=a29[i];parent=t['parent'];tree=t['tree'];d=src/'parents'/i;repo=d/'repo';issue=src/'public'/q.RUN29/i/'request.txt';need(parent==rs[i]['base_commit']==p['parent']['parent'] and tree==p['parent']['verified']['tree'],'PARENT_LINK');q.verify_parent(repo,parent,tree,p['parent']['verified']['ancestor_count']);pin(issue,t['issue_sha256']);need(t['issue_sha256']==rs[i]['issue_sha256'],'ISSUE_LINK')
        target=out/i;target.mkdir();cardsfile=prior/i/'SCOPE_CARDS.json';pin(cardsfile,t['scope_cards_sha256']);cards=read(cardsfile);need(set(cards)==set(b.DIAGS),'CARD_ARMS');u=v35/i/'CANDIDATE_UNIVERSE.json';pin(u,a35[i]['files_sha256'][u.name]);uni={x['path']:x for x in read(u)}
        for arm in ARMS:
            s=v.scope([x['path'] for x in cards[arm]]);need(v.card(repo,s,uni)==cards[arm] and len(s)==t['scope_counts'][arm] and sum(x['bytes'] for x in cards[arm])==t['scope_bytes'][arm],'CARD_DRIFT')
        checked_copy(cardsfile,target/'SCOPE_CARDS.json',t['scope_cards_sha256']);rec={'instance_id':i,'parent':parent,'tree':tree,'issue_sha256':t['issue_sha256'],'scope_cards_sha256':t['scope_cards_sha256'],'requests':{},'new_dry_timing':{}};r['tasks'].append(rec)
        for arm in b.ARMS:
            rr=t['requests'][arm];base=prior/i/arm;dest=target/arm;checked_copy(base/'scope.txt',dest/'scope.txt',rr['scope_sha256']);need((dest/'scope.txt').read_bytes()==('\n'.join(x['path'] for x in cards[arm])+'\n').encode(),'OLD_SCOPE_CARD')
            for m in MODELS:
                e=oldentries[(i,m,arm)];need(e['request_sha256']==rr[m] and e['scope_sha256']==rr['scope_sha256'],'OLD_ENTRY_DRIFT');f=base/m/'request.json';request_contract(f,m,rr[m]);checked_copy(f,dest/m/'request.json',rr[m])
            rec['requests'][arm]=dict(rr,source='V38_BYTE_IDENTICAL')
        for arm in NEW:
            st=time.perf_counter();ct=time.process_time();rr=v.dry(repo,issue,[x['path'] for x in cards[arm]],target/arm,i,parent);rec['requests'][arm]=dict(rr,source='V39_NEW_DRY');rec['new_dry_timing'][arm]={'wall_seconds':time.perf_counter()-st,'host_client_cpu_seconds':time.process_time()-ct,'docker_peak_ram_bytes':None}
        rec['wall_seconds']=time.perf_counter()-start;rec['host_client_cpu_seconds']=time.process_time()-cpu;rec['client_process_resources']=tm.process_resources();records[i]=rec
    entries=[]
    for i,m,a in order():
        rr=records[i]['requests'][a];f=out/i/a/m/'request.json';req=request_contract(f,m,rr[m]);need(sum(len(x['content'].encode()) for x in req['messages'])==rr['prompt_utf8_bytes'],'PROMPT_BYTES');pin(out/i/a/'scope.txt',rr['scope_sha256']);entries.append({'instance_id':i,'model':m,'arm':a,'request_sha256':rr[m],'scope_sha256':rr['scope_sha256'],'request_bytes':f.stat().st_size,'prompt_bytes':rr['prompt_utf8_bytes'],'scope_count':rr['scope_count'],'source':rr['source'],'historical_rate_guard_usd':str(b.guard(rr['prompt_utf8_bytes'],m)),'provider_context_verified':False})
    need(len(entries)==len({(x['instance_id'],x['model'],x['arm']) for x in entries})==144,'ENTRY_COUNT');need(sum(x['source']=='V38_BYTE_IDENTICAL' for x in entries)==72,'REUSE_COUNT');b.verify_nonoracle(prior,oldseal)
    return entries

def run(wp,download,accept):
    t=time.perf_counter();c=time.process_time();rid=uuid.uuid4().hex[:12];out=wp/'audit_results'/NAME/rid;out.mkdir(parents=True);r={'status':'STOP_REVIEW','admission':'EXPLORATORY_ONLY','confirmatory':False,'dispatch_authorized':False,'human_review':'NOT_PERFORMED','new_model_posts':0,'new_embedding_posts':0,'new_sip_posts':0,'new_repair_posts':0,'new_behavioral_test_runs':0,'source_v38_sha256':PIN38,'local_artifacts':str(out),'repair_requests_sealed':0}
    try:
        need(accept==ACCEPT and not os.environ.get('OPENROUTER_API_KEY'),'AUTH_OR_KEY');old=source();pin(H/'generate.py',v.PINS['generate.py']);pin(H/'provider.json',v.PINS['provider.json'])
        with patch.object(socket.socket,'connect',b.no_net),patch.object(socket.socket,'connect_ex',b.no_net),patch.object(socket,'create_connection',b.no_net):
            a=b.chain();amend=read(H/'PROTOCOL_AMENDMENT.json');put(out/'PROTOCOL_AMENDMENT.json',amend);r['amendment_sha256']=hf(out/'PROTOCOL_AMENDMENT.json');entries=build(wp,out,r,old,a)
        # Only numeric existing V38 metrics, no gold paths; separated from generator seal.
        put(out/'NONORACLE_SEAL.json',{'protocol_sha256':b.PROTOCOL,'amendment_sha256':r['amendment_sha256'],'cohort':IDS,'policy':'HARD_SCOPED_CONTEXT_AND_WRITE','tasks':r['tasks'],'entries':entries});r['nonoracle_seal_sha256']=hf(out/'NONORACLE_SEAL.json');r['repair_requests_sealed']=144
        cv=coverage(old);put(out/'EVALUATION_ONLY_COVERAGE.json',cv);r['coverage_sha256']=hf(out/'EVALUATION_ONLY_COVERAGE.json');r['coverage_counts']=cv['counts'];r['outside_universe_total']=cv['outside_universe_total'];r['outside_universe_tasks']=cv['outside_universe_tasks'];r['new_sealed_requests']=72;r['reused_sealed_requests']=72
        r['guard_by_arm_model']={arm:{m:str(sum(decimal.Decimal(e['historical_rate_guard_usd']) for e in entries if e['arm']==arm and e['model']==m)) for m in MODELS} for arm in ARMS};r['historical_rate_guard_usd']=str(sum(decimal.Decimal(x['historical_rate_guard_usd']) for x in entries));r['guard_note']='Historical byte-based guard only, current provider context and rates unverified. No dispatch.';r['owner_acceptance']=accept;r['status']='V39_144_HARD_REPAIR_REQUESTS_SEALED_EXPLORATORY_ONLY_NOT_AUTHORIZED';put(out/'FINAL_SEAL.json',r);r['final_seal_sha256']=hf(out/'FINAL_SEAL.json')
    except Exception as e:r['stop']=v.safe_stop(e)
    r['wall_seconds']=time.perf_counter()-t;r['host_client_cpu_seconds']=time.process_time()-c;r['client_process_resources']=tm.process_resources();download.mkdir(parents=True,exist_ok=True);p=download/f'{NAME}_SAFE_RESULT_{rid}.zip'
    with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',v.encode(r))
    print(json.dumps(r,indent=2));print('SAFE_RESULT='+str(p)+' SHA256='+hf(p));return 0 if r['status'].startswith('V39_144') else 39
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=P,required=True);ap.add_argument('--download',type=P,required=True);ap.add_argument('--accept',required=True);a=ap.parse_args();raise SystemExit(run(a.wp2,a.download,a.accept))
