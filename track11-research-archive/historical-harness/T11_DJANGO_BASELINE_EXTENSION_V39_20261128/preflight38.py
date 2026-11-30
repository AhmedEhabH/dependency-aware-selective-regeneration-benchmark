"""V38: immutable nonoracle repair request seal, then evaluator-only selection audit.
No model dispatch, no image acquisition, no behavioral test rerun, no threshold tuning.
"""
import argparse, collections, decimal, hashlib, json, os, pathlib, re, socket, time, uuid, zipfile
from unittest.mock import patch
import run22 as v
import qualify30 as q
import telemetry36 as tm
P=pathlib.Path; H=P(__file__).resolve().parent
NAME='T11_DJANGO_FRESH_REPAIR_PREFLIGHT_V38_20261128'
IDS=q.IDS; ARMS=('BM25','RMCSS'); MODELS=('QWEN','CLAUDE')
DIAGS=('BM25','SIP','RMCSS','DENSE_K5','BM25_MATCHED','DENSE_MATCHED')
PROTOCOL='d3dbf1e41c495ab6196138143032548d92e0e3fdd3c760d68a678ddc1e79f131'
SEAL35='c097b67cb975708aa6fc4e5acb3fee6cb024bece5e03b96547c796bc7afd80c4'
LEDGER37='73b24caaa89136b0a723e854853078ab8cd3a86e1810124522a93235c6ce062f'
CLASSIFIER='7e9f82bc4d0a4acba114e80000a4246cb05e9f9b01a1ca2ce3c7c0a672dc4171'
D=decimal.Decimal
RATES={'QWEN':(D('.3'),D('1')),'CLAUDE':(D('2'),D('10'))}
need=v.need; pin=v.pin; hf=v.hf; read=v.read; put=v.put

def no_net(*a,**k):raise RuntimeError('STOP_HOST_NETWORK_FORBIDDEN')
def zipreport(n):
    p=H/f'V{n}_SAFE.zip';pin(p,PINS[n])
    with zipfile.ZipFile(p) as z:
        need(z.testzip() is None and 'REPORT.json' in z.namelist(),'SOURCE_ZIP');return json.loads(z.read('REPORT.json')),z.read('REPORT.json')
def index(rows):
    need([r['instance_id'] for r in rows]==IDS,'COHORT_ORDER');return {r['instance_id']:r for r in rows}
def chain():
    a={n:zipreport(n)[0] for n in (29,30,33,35,37)}
    p,r,s=a[33],a[35],a[37]
    need(p['status']=='EXPLORATORY_PROTOCOL_FROZEN_EMBEDDING_DISPATCH_NOT_AUTHORIZED' and p['protocol_sha256']==PROTOCOL and p['fixed_candidates']==18 and p['preservation_candidates']==16 and p['owner_local_acceptance']=='ACCEPT_V33_EXPLORATORY_NO_HUMAN_REVIEW_NO_PAID_CALLS','PROTOCOL')
    need(r['status']=='FRESH_OFFLINE_SIGNALS_COMPLETE_SIP_SEALED_EXPLORATORY_ONLY' and r['offline_seal_sha256']==SEAL35 and r['protocol_sha256']==PROTOCOL,'V35')
    need(s['status']=='FRESH_SIP_RMCSS_COMPLETE_EXPLORATORY_ONLY' and s['scored_tasks']==s['http_200_count']==18 and s['all_attempts_cumulative']==19 and s['new_attempt_locks_cumulative']==14 and s['unsent']==[] and s['protocol_sha256']==PROTOCOL and s['v35_seal_sha256']==SEAL35 and s['ledger_sha256']==LEDGER37 and s['frozen_classifier_sha256']==CLASSIFIER and s['graph_mode']=='OFF' and s['threshold']==.2 and s['gold_read'] is False,'V37')
    need(all(x['confirmatory'] is False for x in (p,r,s)) and s['admission']=='EXPLORATORY_ONLY' and s['human_review']=='NOT_PERFORMED' and s['semantic_test_relevance']=='NOT_INDEPENDENTLY_VERIFIED','CLAIM_BOUNDARY')
    need(a[30]['control_qualified_tasks']==18 and a[30]['control_blocked_tasks']==a[30]['control_mismatch_tasks']==0,'CONTROLS')
    for n in (29,30,35,37):index(a[n]['tasks'])
    index(s['selections']);need(all(t['http']==200 and t['price_guard_pass'] is True for t in s['tasks']),'SIP_RECEIPTS')
    need(sum(t['rmcss_files'] for t in s['selections'])==33 and sum(t['sip_files'] for t in s['selections'])==21,'SCOPE_COUNTS')
    return a

def order():
    # Paired within model, reverse both orders at alternating roster positions.
    return [(i,m,a) for pos,i in enumerate(IDS) for m in (MODELS if pos%2==0 else MODELS[::-1]) for a in (ARMS if pos%2==0 else ARMS[::-1])]
def guard(n,model):
    a,b=RATES[model];return (D(n+1024)*a+D(16384)*b)/D(1000000)
def fidelity(s,g):
    x=v.metrics(s,g);tp,fp,fn=(x[k] for k in ('tp','fp','fn'));x['f1']=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None
    if not g:x['recall']=None;x['full_coverage']=None
    return x

def aggregate(rows):
    tp,fp,fn=(sum(x[k] for x in rows) for k in ('tp','fp','fn'))
    observed=[x for x in rows if x['full_coverage'] is not None];n=len(rows)
    return {'tp':tp,'fp':fp,'fn':fn,'selected':tp+fp,'gold':tp+fn,'micro_precision':tp/(tp+fp) if tp+fp else None,'micro_recall':tp/(tp+fn) if tp+fn else None,'micro_f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,'full_coverage_tasks':sum(x['full_coverage'] for x in observed),'coverage_denominator_nonempty_gold':len(observed),'assigned_tasks':n,'macro_precision':tm.describe([x['precision'] for x in rows if x['precision'] is not None],n),'macro_recall':tm.describe([x['recall'] for x in rows if x['recall'] is not None],n),'macro_f1':tm.describe([x['f1'] for x in rows if x['f1'] is not None],n)}
def paired(rows,kind,base,metric):
    w=l=t=u=0
    for r in rows:
        a,b=(r[kind][k][metric] for k in ('RMCSS',base))
        if a is None or b is None:u+=1
        elif a>b:w+=1
        elif a<b:l+=1
        else:t+=1
    return {'wins':w,'losses':l,'ties':t,'unavailable':u,'assigned':len(rows)}
def sets(bm,sip,rm,dense,uni):
    for a in (bm,sip,rm,dense):need(len(a)==len(set(a)) and set(a)<=set(uni),'SCOPE_UNIVERSE')
    need(len(bm)==5 and 0<len(rm)<=5 and len(dense)==len(uni) and len(dense)>=5,'SCOPE_SIZE')
    k=len(rm);return {'BM25':bm,'RMCSS':rm,'SIP':sip,'DENSE_K5':dense[:5],'BM25_MATCHED':bm[:k],'DENSE_MATCHED':dense[:k]}
base_env=q.env
def safe_env():
    e=base_env();e.update(GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='',GIT_OPTIONAL_LOCKS='0');return e
# Reuse original generator and Docker dry-run implementation; strengthen git env.
v.env=safe_env
q.env=safe_env

def paths(wp):
    src=wp/'audit_results'/'T11_DJANGO_FRESH_INPUT_PREP_V29_20261127'/q.ROOT29
    return src,wp/'audit_results'/'T11_DJANGO_FRESH_OFFLINE_SIGNALS_V35_20261128'/'c20af8b521ed',wp/'audit_results'/'T11_DJANGO_FRESH_SIP_RECOVERY_V37_20261128'/SEAL35[:12]

def prepare(wp,out,r,a):
    src,v35,v37=paths(wp);old=a[29];s=a[37];pin(src/'PREP_ROSTER.json',old['prep_roster_sha256']);pin(src/'OWNER_PREP_DECISION.json',old['decision_sha256'])
    need((src/('REPORT_'+q.RUN29+'.json')).read_bytes()==zipreport(29)[1],'LOCAL_V29')
    pr=read(src/'PREP_ROSTER.json');rs=index(pr['tasks']);need(pr['revision']=='c104f840cc67f8b6eec6f759ebc8b2693d585d4a','REVISION')
    p33=wp/'audit_results'/'T11_DJANGO_EXPLORATORY_PROTOCOL_V33_20261128'/'f3b44675b059'/'PROTOCOL_FREEZE.json';pin(p33,PROTOCOL);proto=read(p33);need(proto['cohort_ids']==IDS and proto['phase1']['repair']['max_repair_calls']==72,'FROZEN_REPAIR_PLAN')
    pin(v35/'OFFLINE_SEAL.json',SEAL35);need(read(v35/'OFFLINE_SEAL.json')=={k:x for k,x in a[35].items() if k not in ('offline_seal_sha256','wall_seconds')},'OFFLINE_SEAL_CONTENT')
    pin(v37/'V34_TELEMETRY.json',s['embedding_telemetry_sha256']);need(not (v37/'SESSION.lock').exists(),'ACTIVE_SIP')
    need(json.loads(v.cmd(v.D+['image','inspect',v.LANE]).stdout)[0]['Id']==v.LANE,'LANE_IMAGE')
    a29=index(old['tasks']);a35=index(a[35]['tasks']);a37=index(s['selections']);transport=index(s['tasks']);st={}
    for i in IDS:
        started=time.perf_counter();cpu=time.process_time();print('SEAL_NONORACLE='+i,flush=True)
        t=rs[i];p=a29[i];h=a35[i];sel=a37[i];tr=transport[i];d=src/'parents'/i;repo=d/'repo';parent=t['base_commit'];tree=p['parent']['verified']['tree'];count=p['parent']['verified']['ancestor_count']
        need(parent==h['parent']==p['parent']['parent'] and read(d/'PARENT.json')==p['parent'],'PARENT_LINK');q.verify_parent(repo,parent,tree,count)
        issue=src/'public'/q.RUN29/i/'request.txt';pin(issue,t['issue_sha256']);bmfile=d/'bm25'/q.RUN29/'scope.txt';pin(bmfile,p['scope_sha256']);bm=v.scope([x.strip() for x in bmfile.read_text(encoding='utf-8-sig').splitlines() if x.strip() and not x.startswith('#')]);need(len(bm)==5,'BM25_K5')
        bms=read(d/'BM25_SEAL.json');need(bms['scope_sha256']==p['scope_sha256'] and bms['issue_sha256']==t['issue_sha256'],'BM25_IDENTITY');pin(d/'bm25'/q.RUN29/'ranking.json',bms['ranking_sha256'])
        u=v35/i;selp=v37/i/'RMCSS_SELECTION.json';pin(selp,sel['selection_sha256']);obj=read(selp)
        need(obj['selected_files']==sel['selected_files'] and obj['parent']==parent and obj['instance_id']==i and obj['threshold']==.2 and obj['classifier_sha256']==CLASSIFIER and obj['gold_read'] is False and obj['graph_mode']=='OFF' and obj['request_sha256']==tr['request_sha256'] and obj['response_sha256']==tr['response_sha256'],'SELECTION_LINK')
        for f,key in [('ATTEMPT_STARTED.json','attempt_sha256'),('HTTP_STATUS.json','http_receipt_sha256'),('RAW_RESPONSE.bin','response_sha256')]:pin(v37/i/f,tr[key])
        for f in ('CANDIDATE_UNIVERSE.json','DENSE_RANKS.json','SIP_REQUEST.json'):pin(u/f,h['files_sha256'][f])
        need(h['files_sha256']['SIP_REQUEST.json']==tr['request_sha256'],'SIP_REQUEST_LINK')
        uni={x['path']:x for x in read(u/'CANDIDATE_UNIVERSE.json')};rank=read(u/'DENSE_RANKS.json');need(len(uni)==h['files']==len(rank) and [x['dense_rank'] for x in rank]==list(range(1,len(rank)+1)),'DENSE_RANKS')
        rm=v.scope(obj['selected_files']);sip=v.scope(obj['sparse_files']);need(len(rm)==sel['rmcss_files'] and len(sip)==sel['sip_files'],'SELECTION_COUNTS');scopes=sets(bm,sip,rm,[x['path'] for x in rank],uni)
        # All evaluated diagnostic scopes and request arms are committed before evaluator access.
        target=out/i;target.mkdir();cards={k:v.card(repo,scopes[k],uni) for k in DIAGS};need(sum(x['bytes'] for x in cards['RMCSS'])==sel['selected_bytes'],'SOURCE_BYTES')
        put(target/'SCOPE_CARDS.json',cards);rec={'instance_id':i,'parent':parent,'tree':tree,'issue_sha256':t['issue_sha256'],'scope_cards_sha256':hf(target/'SCOPE_CARDS.json'),'scope_bytes':{k:sum(x['bytes'] for x in c) for k,c in cards.items()},'scope_counts':{k:len(c) for k,c in cards.items()},'requests':{},'dry_timing':{}};r['tasks'].append(rec)
        for arm in ARMS:
            stt=time.perf_counter();cpt=time.process_time();rec['requests'][arm]=v.dry(repo,issue,scopes[arm],target/arm,i,parent);rec['dry_timing'][arm]={'wall_seconds':time.perf_counter()-stt,'host_client_cpu_seconds':time.process_time()-cpt,'docker_peak_ram_bytes':None}
        rec['preparation_wall_seconds']=time.perf_counter()-started;rec['host_client_cpu_seconds']=time.process_time()-cpu;rec['client_process_resources']=tm.process_resources();st[i]=(scopes,uni,rec)
    entries=[]
    for i,m,arm in order():
        rr=st[i][2]['requests'][arm];f=out/i/arm/m/'request.json';pin(f,rr[m]);raw=read(f);need(raw['max_tokens']==16384 and raw['temperature']==0,'REPAIR_OPTIONS');b=rr['prompt_utf8_bytes'];entries.append({'instance_id':i,'model':m,'arm':arm,'request_sha256':rr[m],'scope_sha256':rr['scope_sha256'],'scope_count':rr['scope_count'],'request_bytes':f.stat().st_size,'prompt_bytes':b,'historical_rate_guard_usd':str(guard(b,m)),'provider_context_verified':False})
    need(len(entries)==72 and len({(x['instance_id'],x['model'],x['arm']) for x in entries})==72,'PLAN_COUNT')
    put(out/'NONORACLE_SEAL.json',{'cohort':IDS,'protocol_sha256':PROTOCOL,'sip_ledger_sha256':LEDGER37,'tasks':r['tasks'],'entries':entries});r['nonoracle_seal_sha256']=hf(out/'NONORACLE_SEAL.json');r['planned_repair_requests']=72;r['repair_requests_sealed']=72;r['historical_rate_guard_usd']=str(sum(D(x['historical_rate_guard_usd']) for x in entries));r['guard_note']='UTF-8 prompt bytes + 1024 and max output at historical rates; planning heuristic, not invoice cap or verified provider context. Current provider context and price require separate dispatch gate.'
    r['scope_summary']={k:{'files':sum(x['scope_counts'][k] for x in r['tasks']),'source_bytes':sum(x['scope_bytes'][k] for x in r['tasks'])} for k in DIAGS}
    for arm in ARMS:r['scope_summary'][arm]['prompt_utf8_bytes']=sum(x['requests'][arm]['prompt_utf8_bytes'] for x in r['tasks'])
    return st,entries

def verify_nonoracle(out,sealed):
    need(len(sealed['entries'])==72,'SEAL_COUNT')
    for t in sealed['tasks']:pin(out/t['instance_id']/'SCOPE_CARDS.json',t['scope_cards_sha256'])
    for x in sealed['entries']:
        base=out/x['instance_id']/x['arm'];pin(base/'scope.txt',x['scope_sha256']);pin(base/x['model']/'request.json',x['request_sha256'])

def evaluate(wp,out,priv,r,a,st):
    # No evaluator file opened by prepare(). Verify frozen bytes again before using reference paths.
    pin(out/'NONORACLE_SEAL.json',r['nonoracle_seal_sha256']);sealed=read(out/'NONORACLE_SEAL.json');verify_nonoracle(out,sealed)
    src,ev,pub,ts,ms=q.sealed_inputs(wp,a[29],zipreport(29)[1]);ctl=wp/'T11_DJANGO_V30_EVALUATOR_PRIVATE'/q.RUN29;a30=index(a[30]['tasks']);priv.mkdir(parents=True);r['evaluator_only_gold_read']=True;rows=[]
    for t,p,m in zip(ts,a[29]['tasks'],ms):
        i=t['instance_id'];print('EVALUATOR_ONLY='+i,flush=True);started=time.perf_counter();cpu=time.process_time();repo,e,parent,tree,identity=q.check_case(src,ev,pub,t,p,m);pin(ctl/i/'CHECKPOINT.json',a30[i]['checkpoint_sha256']);cp=q.validate_checkpoint(ctl/i,identity);need(cp['status']=='CONTROL_QUALIFIED' and cp['controls']==a30[i]['controls'],'CONTROL_DRIFT')
        im=cp['controls']['image'];need(q.inspect_image(im['id'],im['tag'])['id']==im['id'],'EVAL_IMAGE_DRIFT')
        g=v.gold_paths((e/'gold.diff').read_bytes());need(bool(g),'EMPTY_NONTEST_REFERENCE');scopes,uni,_=st[i];eligible=sorted(set(g)&set(uni));outside=sorted(set(g)-set(uni));
        # Do not remove outside-universe reference paths from primary recall denominator.
        row={'instance_id':i,'gold_count':len(g),'eligible_gold_count':len(eligible),'gold_outside_universe_count':len(outside),'fidelity_full_non_test':{k:fidelity(scopes[k],g) for k in DIAGS},'fidelity_eligible_universe':{k:fidelity(scopes[k],eligible) for k in DIAGS},'control_checkpoint_sha256':a30[i]['checkpoint_sha256'],'image_id':im['id'],'f2p_total':identity['f2p_total'],'p2p_total':identity['p2p_total'],'preservation_applicable':identity['p2p_total']>0,'evaluator_wall_seconds':time.perf_counter()-started,'host_client_cpu_seconds':time.process_time()-cpu};rows.append(row)
        put(priv/(i+'.json'),{'instance_id':i,'gold_paths':g,'eligible_gold_paths':eligible,'outside_universe':outside,'evaluator_hashes':m['hashes'],'metrics':row})
    need([x['instance_id'] for x in rows]==IDS and sum(x['preservation_applicable'] for x in rows)==16,'EVAL_DENOMINATOR');r['selection_tasks']=rows;r['control_checkpoints_verified']=18
    for kind in ('fidelity_full_non_test','fidelity_eligible_universe'):
        r[kind+'_summary']={k:aggregate([x[kind][k] for x in rows]) for k in DIAGS};r[kind+'_paired']={k:{metric:paired(rows,kind,k,metric) for metric in ('recall','f1','full_coverage')} for k in DIAGS if k!='RMCSS'}
    # Explicit post-evaluation integrity check; no request rewrite.
    verify_nonoracle(out,sealed)
    pin(out/'NONORACLE_SEAL.json',r['nonoracle_seal_sha256']);r['selection_tasks_evaluated']=18

def run(wp,download):
    start=time.perf_counter();cpu=time.process_time();rid=uuid.uuid4().hex[:12];out=wp/'audit_results'/NAME/rid;priv=wp/'T11_DJANGO_V38_EVALUATOR_PRIVATE'/rid;out.mkdir(parents=True)
    r={'status':'STOP_REVIEW','admission':'EXPLORATORY_ONLY','confirmatory':False,'dispatch_authorized':False,'human_review':'NOT_PERFORMED','semantic_test_relevance':'NOT_INDEPENDENTLY_VERIFIED','protocol_sha256':PROTOCOL,'source_v37_sha256':PINS[37],'sip_ledger_sha256':LEDGER37,'new_model_posts':0,'new_embedding_posts':0,'new_sip_posts':0,'new_repair_posts':0,'new_behavioral_test_runs':0,'assigned_tasks':18,'preservation_tasks':16,'repair_requests_sealed':0,'selection_tasks_evaluated':0,'evaluator_only_gold_read':False,'local_artifacts':str(out),'evaluator_private_location':str(priv),'tasks':[],'billing_complete':False,'limitations':['Only exploratory BM25 vs frozen RM-CSS scoped repair, not unrestricted repair or RQ3.','File fidelity is agreement with reference patch paths, not behavioral correctness.','Gold paths kept evaluator-only; no full BM25 MRR/MAP, no inferred ranks.','No independent human semantic review; public benchmark exposure unknown.','Provider context and current rates not independently checked; no dispatch permitted.','Host client RSS excludes Docker and remote GPU; missing measurements null.']}
    try:
        need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT_OFFLINE')
        with patch.object(socket.socket,'connect',no_net),patch.object(socket.socket,'connect_ex',no_net),patch.object(socket,'create_connection',no_net):
            pin(H/'generate.py',v.PINS['generate.py']);pin(H/'provider.json',v.PINS['provider.json']);a=chain();r['prior_selection_resources']={k:a[37][k] for k in ('known_sip_cost_usd','known_sip_plus_query_cost_usd','known_sip_plus_incremental_embedding_cost_usd','known_incremental_embedding_tokens','query_embedding_tokens','resource_summary','all_attempt_transport_summary','stage_receipts','original_unknown_cost_reserve_usd','embedding_telemetry_summary')};st,entries=prepare(wp,out,r,a);evaluate(wp,out,priv,r,a,st)
        r['prior_resource_estimates']=a[33]['resource_estimates'];r['prior_offline_signal_wall_seconds']=a[35]['wall_seconds'];r['prior_offline_signal_task_times']={t['instance_id']:t['wall_seconds'] for t in a[35]['tasks']};r['prior_rmcss_score_times']={t['instance_id']:t['offline_score_seconds'] for t in a[37]['selections']};r['status']='FRESH_SELECTION_EVALUATED_72_REPAIR_REQUESTS_SEALED_EXPLORATORY_ONLY';put(out/'FINAL_SEAL.json',r);r['final_seal_sha256']=hf(out/'FINAL_SEAL.json')
    except Exception as e:r['stop']=v.safe_stop(e)
    r['wall_seconds']=time.perf_counter()-start;r['host_client_cpu_seconds']=time.process_time()-cpu;r['client_process_resources']=tm.process_resources();download.mkdir(parents=True,exist_ok=True);p=download/f'{NAME}_SAFE_RESULT_{rid}.zip'
    with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',v.encode(r))
    print(json.dumps(r,indent=2));print('SAFE_RESULT='+str(p)+' SHA256='+hf(p));return 0 if r['status'].startswith('FRESH_SELECTION_EVALUATED') else 38

PINS={30: 'c8d4d37565cfbbd242bc576e0372082d6f9d1622744cd7fe5b90ff3ede805455', 35: '91247f995977f9c698a5509092deea13c1a8dc086a3ea7040c3a5b288b39ebe9', 29: 'df53ae419356da79d57cadd180b545ac57eeae5bc8fee6eea666832549a934eb', 33: '4bf9ace458effb6f6f6dbed359aca21b5fb50229a0bf70706ad4511611c9006f', 37: '1a1be5e1824b35caf4fec6445309c7dc9b9a8c1df25c3b1fe4890f26c5bddf5c'}
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=P,required=True);ap.add_argument('--download',type=P,required=True);a=ap.parse_args();raise SystemExit(run(a.wp2,a.download))
