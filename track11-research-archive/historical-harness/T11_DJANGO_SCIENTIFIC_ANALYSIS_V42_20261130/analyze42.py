"""Offline report-level audit and analysis. No model/API/Docker operations."""
import csv, hashlib, json, math, statistics, zipfile
from pathlib import Path
from decimal import Decimal as D
from collections import Counter
H=Path(__file__).resolve().parent
def need(ok, tag):
    if not ok: raise RuntimeError('STOP_'+tag)
def enc(x): return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()
def sha(b): return hashlib.sha256(b).hexdigest()
PINS={'V34_SAFE.zip': '4ee5db209b3bfe24b5ac1676288bb619bd25c9a3fc6fcf5a83a1b56eda95bcc1', 'V35_SAFE.zip': '91247f995977f9c698a5509092deea13c1a8dc086a3ea7040c3a5b288b39ebe9', 'V37_SAFE.zip': '1a1be5e1824b35caf4fec6445309c7dc9b9a8c1df25c3b1fe4890f26c5bddf5c', 'V38_SAFE.zip': '38bac325fb0b6308911ef66a58b84d07d7231a9bf62498ab475a50bfa5b1a026', 'V39_SAFE.zip': '021147e0d53ca54bad4c47d8c5e37688f1382838f22306f0bc1eb027d0d737dc', 'V402_SAFE.zip': '14ef8da1dae3e7b8c2d686ee8900a7fe2486844e8cc9e70aa41b7c650dbc1d9b', 'V41_SAFE.zip': 'a9dea3c4ac592e59a70d2489f39c9cda3c9abe68578fec0ab7239839cce76682'}
def load():
    out={}
    need(json.loads((H/'SOURCE_PINS.json').read_text())==PINS,'PIN_MANIFEST')
    for f,h in PINS.items():
        p=H/f; need(sha(p.read_bytes())==h,'PIN_'+f)
        with zipfile.ZipFile(p) as z:
            need(z.testzip() is None and 'REPORT.json' in z.namelist(),'ZIP_'+f)
            out[f.split('_')[0]]=json.loads(z.read('REPORT.json'))
    return out
ARMS=('BM25','DENSE_K5','SIP','RMCSS')
MODELS=('QWEN','CLAUDE')
def describe(vals,assigned):
    v=[x for x in vals if x is not None]
    return dict(assigned=assigned,observed=len(v),sum=sum(v) if v else None,mean=statistics.mean(v) if v else None,median=statistics.median(v) if v else None,min=min(v) if v else None,max=max(v) if v else None,p95=sorted(v)[math.ceil(.95*len(v))-1] if v else None,sample_sd=statistics.stdev(v) if len(v)>1 else None)
def exact(w,l):
    n=w+l
    return min(1,2*sum(math.comb(n,k) for k in range(min(w,l)+1))/2**n) if n else 1.0
def succ(x): return x['resolved'] is True
def cost(x): return D(str(x['repair_telemetry']['cost_usd']))
def trigger(x): return x['patch_status']!='PATCH_READY' or x['need_file_outside_scope_count']>0
def cov(x): return x['coverage']['coverage_class']
def f2p(x):return x['grade']
def group(xs):
    n=len(xs);ok=sum(map(succ,xs));g=[x['grade'] for x in xs if x['grade'] is not None]
    p=[a for a in g if a['p2p_total']>0]
    out=dict(assigned=n,resolved=ok,rate=ok/n if n else None,graded=len(g),statuses=dict(Counter(x['repair_status'] for x in xs)),cost_usd=str(sum(map(cost,xs),D(0))),cost_per_resolved_usd=str(sum(map(cost,xs),D(0))/ok) if ok else None,
       f2p_pass=sum(a['f2p_pass'] for a in g),f2p_total=sum(a['f2p_total'] for a in g),p2p_pass=sum(a['p2p_pass'] for a in g),p2p_total=sum(a['p2p_total'] for a in g),
       preservation_assigned=sum(x['coverage']['preservation_applicable'] for x in xs),preservation_graded=len(p),preservation_all_pass=sum(a['p2p_pass']==a['p2p_total'] for a in p),regression_attempts=sum(a['p2p_pass']<a['p2p_total'] for a in p),need_file_attempts=sum(x['need_file_count']>0 for x in xs),need_file_outside_scope_attempts=sum(x['need_file_outside_scope_count']>0 for x in xs),need_file_reference_hit_attempts=sum(x['need_file_reference_hit_count']>0 for x in xs),observable_recovery_trigger_attempts=sum(map(trigger,xs)))
    keys=('input_tokens','cached_input_tokens','uncached_input_tokens','cache_write_tokens','output_tokens','reasoning_tokens','total_tokens','response_wall_seconds','http_headers_seconds','body_read_seconds','client_cpu_seconds')
    out['repair_metrics']={k:describe([x['repair_telemetry'].get(k) for x in xs],n) for k in keys}
    out['repair_metrics']['effective_output_throughput_tokens_per_second']=out['repair_metrics']['output_tokens']['sum']/out['repair_metrics']['response_wall_seconds']['sum'] if n else None
    out['local_metrics']={k:{m:describe([(x[k] or {}).get(m) for x in xs],n) for m in ('wall_seconds','docker_cpu_seconds','docker_peak_ram_bytes','host_client_cpu_seconds')} for k in ('parse_timing','evaluation_timing','grading_timing')}
    out['patch_bytes']=describe([x['patch_bytes'] for x in xs],n)
    out['edited_files']=describe([x['edited_files_count'] for x in xs],n)
    return out
def run():
    src=load();v=src['V41'];d=src['V402'];s=src['V37'];b=src['V38'];e=src['V34'];u=src['V35'];f=src['V39']
    need(v['status']=='V41_144_REPAIR_OUTCOMES_EVALUATED_EXPLORATORY_ONLY' and v['preflight_verified'] and not v['confirmatory'],'STATUS')
    need(d['status']=='V40_2_144_REPAIR_RESPONSES_COMPLETE_EXPLORATORY_ONLY' and d['accepted_count']==144,'DISPATCH')
    need(v['source_v402_sha256']==PINS['V402_SAFE.zip'] and d['source_v39_sha256']==PINS['V39_SAFE.zip'] and f['source_v38_sha256']==PINS['V38_SAFE.zip'] and b['source_v37_sha256']==PINS['V37_SAFE.zip'] and u['source_v34_sha256']==PINS['V34_SAFE.zip'],'CHAIN')
    need(v['source_ledger_sha256']==d['ledger_sha256']==sha(enc(d['tasks'])) and v['source_plan_sha256']==d['plan_sha256'],'LEDGER')
    rows=v['tasks'];need(len(rows)==len(d['tasks'])==v['assigned']==v['terminal_count']==144,'COUNT')
    idx={}
    for x,y in zip(rows,d['tasks']):
        key=(x['instance_id'],x['model'],x['arm'])
        need(key==(y['instance_id'],y['model'],y['arm']) and key not in idx,'IDENTITY')
        need(x['request_sha256']==y['request_sha256'] and x['response_sha256']==y['transport']['response_sha256'] and x['repair_telemetry']==y['normalized_telemetry'],'RECEIPT_JOIN')
        need(y['transport']['http']==200 and all(y[k] for k in ('route_verified','price_guard_pass','response_contract_ok')),'ACCEPTED')
        g=x['grade'];need(x['resolved']==(g['f2p_pass']==g['f2p_total'] and g['p2p_pass']==g['p2p_total']) if g is not None else not x['resolved'],'GRADE')
        c=x['coverage']['full_reference'];need(c['tp']+c['fn']==c['gold'] and c['tp']+c['fp']==c['selected']==x['scope_count'] and c['recall']==c['tp']/c['gold'],'COVERAGE')
        idx[key]=x
    ids=list(dict.fromkeys(x['instance_id'] for x in rows))
    need(len(ids)==18 and set(idx)=={(i,m,a) for i in ids for m in MODELS for a in ARMS},'FACTORIAL')
    need(sum(x['grade'] is not None for x in rows)==v['graded_count'] and sum(map(cost,rows),D(0))==D(v['source_cost_usd']),'TOTALS')
    for m in MODELS:
        for a in ARMS:
            xs=[idx[i,m,a] for i in ids]
            ss=v['summary'][m][a];need(sum(map(succ,xs))==ss['resolved'] and sum(x['grade'] is not None for x in xs)==ss['graded'],'SUMMARY')
            for c in ('FULL','PARTIAL','ZERO'):
                cs=[x for x in xs if cov(x)==c];need(len(cs)==f['coverage_counts'][a][c] and sum(map(succ,cs))==ss['coverage_association'][c]['resolved'],'COVERAGE_JOIN')
    sip=D(s['known_sip_cost_usd']);query=D(u['query_embedding_cost_usd']);emb=D(e['known_total_embedding_cost_usd'])-query
    st=s['resource_summary']['total_tokens']['sum_observed'];qt=u['query_embedding_tokens'];et=e['known_accepted_total_tokens']-qt
    need(type(st) is int and st>0 and et>=0,'SELECTION_USAGE')
    selection={
      'BM25':(D(0),0,D(0),0),
      'DENSE_K5':(query,qt,query+emb,qt+et),
      'SIP':(sip,st,sip,st),
      'RMCSS':(query+sip,qt+st,query+sip+emb,qt+st+et)}
    report={'status':'V42_REPORT_LEVEL_ANALYSIS_COMPLETE_EXPLORATORY_ONLY','source_pins':PINS,'ledger_sha256':d['ledger_sha256'],'new_api_calls':0,'new_docker_runs':0,'confirmatory':False,'human_review':'NOT_PERFORMED','billing_complete':False,'groups':{},'coverage':{},'paired':[],'selection_fidelity':b['fidelity_full_non_test_summary'],'selection_fidelity_paired':b['fidelity_full_non_test_paired'],'selection_fidelity_eligible':b['fidelity_eligible_universe_summary'],'all':group(rows),'recovery':{},'duplicate_request_pairs':[]}
    for m in MODELS:
        report['groups'][m]={}
        for a in ARMS:
            xs=[idx[i,m,a] for i in ids];g=group(xs);w,wt,ic,it=selection[a];c=D(g['cost_usd']);t=g['repair_metrics']['total_tokens']['sum'];n=g['resolved']
            g['selection_inclusive']={k:dict(cost_usd=str(c+sc),tokens=t+tt,cost_per_resolved_usd=str((c+sc)/n) if n else None,selection_cost_usd=str(sc),selection_tokens=tt) for k,sc,tt in [('warm',w,wt),('incremental',ic,it)]}
            g['coverage']={cl:group([x for x in xs if cov(x)==cl]) for cl in ('FULL','PARTIAL','ZERO')}
            report['groups'][m][a]=g
        for a in ARMS:
            if a=='RMCSS':continue
            w=sum(succ(idx[i,m,'RMCSS']) and not succ(idx[i,m,a]) for i in ids);l=sum(succ(idx[i,m,a]) and not succ(idx[i,m,'RMCSS']) for i in ids)
            report['paired'].append(dict(model=m,challenger='RMCSS',baseline=a,wins=w,losses=l,ties=18-w-l,exact_mcnemar_p_unadjusted=exact(w,l)))
    report['pooled_descriptive']={a:group([x for x in rows if x['arm']==a]) for a in ARMS}
    report['coverage']={cl:group([x for x in rows if cov(x)==cl]) for cl in ('FULL','PARTIAL','ZERO')}
    report['recovery']={'all_assigned':group(rows),'not_resolved':group([x for x in rows if not succ(x)]),'observable_trigger':group([x for x in rows if trigger(x)]),'trigger_rule':'No applicable patch OR explicit NEED_FILE outside scope; retrospective diagnostic, not dispatched; never use gold or hidden outcomes as inputs.'}
    for i in ids:
        for m in MODELS:
            a=idx[i,m,'SIP'];b2=idx[i,m,'RMCSS']
            if a['request_sha256']==b2['request_sha256']:
                report['duplicate_request_pairs'].append(dict(instance_id=i,model=m,sip_status=a['repair_status'],rmcss_status=b2['repair_status'],same_nonempty_patch_hash=a['patch_sha256'] is not None and a['patch_sha256']==b2['patch_sha256']))
    report['cost_accounting']={'actual_shared_selection_reported_usd':str(sip+query+emb),'actual_fresh_repair_plus_selection_known_usd':str(D(v['source_cost_usd'])+sip+query+emb),'repair_429_reserve_estimate_usd':v['original_429_reserve_usd'],'sip_429_reserve_estimate_usd':s['original_unknown_cost_reserve_usd'],'scenario_note':'Counterfactual full cohort cost per arm and repair model, not additive invoice. SIP standalone has no embedding requirement (source offline20.sip). Dense needs query; RM-CSS needs query and SIP; code embedding acquisition added only for Dense and RM-CSS in incremental scenario. Warm assumes existing index. Excludes historical acquisition, infrastructure, and unknown charges. BM25 no paid selection, not zero compute.'}
    report['timing_boundary']={'v41_stage_wall_seconds':v['stage_wall_seconds'],'v41_client_cpu_seconds':v['stage_client_cpu_seconds'],'v41_container_starts':v['container_start_receipts_new'],'v41_client_process_resources':v['client_process_resources'],'v40_all_attempt_transport':d['all_attempt_transport_summary'],'v35_joint_signal_wall_seconds':u['wall_seconds'],'v37_sip_transport':s['all_attempt_transport_summary'],'v37_embedding_transport':s['embedding_telemetry_summary'],'v38_offline_score_times':src['V38']['prior_rmcss_score_times'],'note':'Joint selection timings cannot be assigned exactly to each isolated arm. No causal latency comparison or complete batch wall across interrupted session. Docker memory is per-container observed peak, not provider memory.'}
    report['limitations']=['Report-level validation only; raw response, parser, test log, and checkpoint bytes not available in this V42 bundle; no independent regrade.','18 tasks, correlated arms/models, exploratory post-selection extension, no independent human semantic review, public benchmark exposure unknown.','Hard context+write only; Native/Soft/Hard causal comparison and adaptive policy not evaluated.','Full reference coverage is evaluator-only and not an oracle for generation. Recovery trigger counts are diagnostic, no recovery outcomes.','Billing incomplete; remote TTFT, prefill, decode, RAM/VRAM unavailable; no zero imputation.']
    (H/'ANALYSIS.json').write_bytes(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False).encode()+b'\n')
    cols=['instance_id','model','arm','repair_status','resolved','coverage_class','eligible_coverage_class','reference_files','selected_files','reference_tp','reference_fn','reference_fp','reference_recall','edited_files_count','patch_bytes','need_file_count','need_file_outside_scope_count','need_file_reference_hit_count','observable_recovery_trigger','f2p_pass','f2p_total','p2p_pass','p2p_total','input_tokens','cached_input_tokens','output_tokens','reasoning_tokens','total_tokens','cost_usd','response_wall_seconds','parse_wall_seconds','evaluation_wall_seconds','grading_wall_seconds','evaluation_docker_peak_ram_bytes','evaluation_docker_cpu_seconds','request_sha256','response_sha256','checkpoint_sha256']
    with (H/'ATTEMPTS.csv').open('w',newline='',encoding='utf-8') as fp:
        w=csv.DictWriter(fp,fieldnames=cols);w.writeheader()
        for x in rows:
            c=x['coverage']['full_reference'];g=x['grade'] or {};t=x['repair_telemetry'];row={k:x.get(k) for k in cols};row.update({k:t.get(k) for k in cols if k in t});row.update({k:g.get(k) for k in ('f2p_pass','f2p_total','p2p_pass','p2p_total')});row.update(coverage_class=cov(x),eligible_coverage_class=x['coverage']['eligible_coverage_class'],reference_files=c['gold'],selected_files=c['selected'],reference_tp=c['tp'],reference_fn=c['fn'],reference_fp=c['fp'],reference_recall=c['recall'],observable_recovery_trigger=trigger(x),parse_wall_seconds=(x['parse_timing'] or {}).get('wall_seconds'),evaluation_wall_seconds=(x['evaluation_timing'] or {}).get('wall_seconds'),grading_wall_seconds=(x['grading_timing'] or {}).get('wall_seconds'),evaluation_docker_peak_ram_bytes=(x['evaluation_timing'] or {}).get('docker_peak_ram_bytes'),evaluation_docker_cpu_seconds=(x['evaluation_timing'] or {}).get('docker_cpu_seconds'));w.writerow(row)
    print(report['status']);print('144_RECEIPT_JOINS_PASS');print('ZERO_NEW_API_CALLS_ZERO_DOCKER_RUNS')
if __name__=='__main__':run()
