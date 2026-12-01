"""Deterministic report-level analysis; no model calls, Docker, gold patches, or network."""
import argparse, collections, csv, hashlib, itertools, json, math, pathlib, statistics, zipfile
from decimal import Decimal
P=pathlib.Path
PINS={
'v45':'63ad66a04f4bacd5a15b8fd84f8a19745275304f6f243f3b76fb769ec56bc06a',
'v441':'a85f30ccf5133ed71a86ff1b954e0ddecea202989a03f0c7cd97facfc20ce8a6',
'v43':'57c905c3d1382bd4060e311d68ffee5f85d1298ab0e73355f631291e8499c7c5',
'v42':'ef095ad0511134f347ce12297024332ad48d69899305b541b5081671f3cec437'}
POL=('NATIVE_LIKE','SOFT','HARD')
LEDGER='ad495c3e1fff4e808619c13d3fe66c03d776b9834c1be5cd3b9cae4f1c2a2258'
def need(c,msg):
    if not c: raise ValueError('STOP_'+msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()
def load(p,k):
    need(sha(p.read_bytes())==PINS[k],k+'_HASH')
    with zipfile.ZipFile(p) as z:
        need(z.testzip() is None,k+'_CRC')
        n='T11_DJANGO_SCIENTIFIC_ANALYSIS_V42_20261130/ANALYSIS.json' if k=='v42' else 'REPORT.json'
        return json.loads(z.read(n))
def stat(xs):
    y=sorted(x for x in xs if x is not None);n=len(y)
    return dict(n_assigned=len(xs),n_observed=n,sum_observed=sum(y) if n else None,mean=statistics.mean(y) if n else None,median=statistics.median(y) if n else None,p95_nearest_rank=y[math.ceil(.95*n)-1] if n else None,min=y[0] if n else None,max=y[-1] if n else None,stdev_sample=statistics.stdev(y) if n>1 else None)
def covcat(c):
    return 'UNAVAILABLE' if c is None or c['recall'] is None else 'FULL' if c['recall']==1 else 'ZERO' if c['recall']==0 else 'PARTIAL'
def coverage(rows,key):
    cs=[x[key] for x in rows if x[key] is not None];d={k:{'assigned':0,'resolved':0} for k in ('FULL','PARTIAL','ZERO','UNAVAILABLE')}
    for x in rows:
        a=d[covcat(x[key])];a['assigned']+=1;a['resolved']+=int(x['resolved'])
    tp=sum(x['tp'] for x in cs);fp=sum(x['fp'] for x in cs);fn=sum(x['fn'] for x in cs)
    return dict(strata=d,observed_scope_count=len(cs),gold=sum(x['gold'] for x in cs),tp=tp,fp=fp,fn=fn,micro_recall=tp/(tp+fn) if tp+fn else None,micro_precision=tp/(tp+fp) if tp+fp else None,macro_recall=stat([x[key]['recall'] if x[key] else None for x in rows]))
def summarize(rows):
    n=len(rows);res=sum(x['resolved'] for x in rows);g=[x['grade'] for x in rows if x['grade'] is not None]
    usd=sum((Decimal(str(x['repair_telemetry']['cost_usd'])) for x in rows),Decimal(0))
    timing={}
    for stage in ('parse_timing','evaluation_timing','grading_timing'):
        timing[stage]={k:stat([x[stage].get(k) if x[stage] else None for x in rows]) for k in ('wall_seconds','docker_cpu_seconds','docker_peak_ram_bytes','host_client_cpu_seconds')}
    telemetry={k:stat([x['repair_telemetry'].get(k) for x in rows]) for k in ('input_tokens','uncached_input_tokens','cached_input_tokens','cache_write_tokens','output_tokens','reasoning_tokens','total_tokens','response_wall_seconds','http_headers_seconds','body_read_seconds','client_cpu_seconds','effective_output_tokens_per_response_second','provider_ttft_seconds','provider_prefill_seconds','provider_queue_seconds','provider_decode_tokens_per_second','visible_output_tokens')}
    pipeline=[x['repair_telemetry']['response_wall_seconds']+sum(x[k]['wall_seconds'] for k in ('parse_timing','evaluation_timing','grading_timing') if x[k]) for x in rows]
    return dict(assigned=n,resolved=res,success_rate=res/n,graded=len(g),statuses=dict(collections.Counter(x['repair_status'] for x in rows)),cost_usd=str(usd),cost_per_success_usd=str(usd/res) if res else None,telemetry=telemetry,stage_timings=timing,observed_pipeline_seconds=stat(pipeline),read_files=sum(x['read_files'] for x in rows),write_files=sum(x['write_files'] for x in rows),coverage={k:coverage(rows,k) for k in ('read_coverage','write_coverage','edit_coverage','guidance_coverage','eligible_write_coverage')},diagnostics={k:stat([x[k] for x in rows]) for k in ('denied_count','need_file_count','need_file_outside_read_count','need_file_outside_write_count','need_file_reference_hit_count','edited_files_count')},recovery_trigger_assignments=sum(x['edit_coverage'] is None or (x['need_file_outside_write_count'] or 0)>0 for x in rows),f2p_pass=sum(x['f2p_pass'] for x in g),f2p_total_graded=sum(x['f2p_total'] for x in g),p2p_pass=sum(x['p2p_pass'] for x in g),p2p_total_graded=sum(x['p2p_total'] for x in g),preservation_graded=sum(x['p2p_total']>0 for x in g),preservation_all_pass=sum(x['p2p_total']>0 and x['p2p_pass']==x['p2p_total'] for x in g))
def main(a):
    v,s,p,h=[load(getattr(a,k),k) for k in PINS]
    rows=v['tasks'];accepted=s['tasks'][:54]
    need(v['status']=='V45_CLAUDE_54_EVALUATED_EXPLORATORY_ONLY' and v['preflight_verified'] and len(rows)==v['terminal_count']==v['assigned']==54 and v['graded_count']==43 and not v['confirmatory'],'V45_STATE')
    need(v['source_sha256']==PINS['v441'] and v['source_ledger_sha256']==s['ledger_sha256']==LEDGER==sha(enc(s['tasks'])),'LEDGER')
    need(s['source_plan_sha256']==p['plan_sha256'] and s['source_seal_sha256']==p['seal_sha256'] and s['protocol_sha256']==p['protocol_sha256'],'V43_BINDING')
    need(len(s['tasks'])==108 and s['accepted_count']==s['http_200_count']==s['cumulative_attempt_locks']==54 and s['http_429_count']==0 and all(x['model']=='QWEN' and x['state']=='UNSENT' for x in s['tasks'][54:]),'DISPATCH_STATE')
    key=lambda x:(x['instance_id'],x['model'],x['policy'])
    plan={key(x):x for t in p['tasks'] for x in t['requests']}
    sent={key(x):x for x in accepted}
    need(len(plan)==108 and len(sent)==54 and len({key(x) for x in rows})==54 and set(sent)=={key(x) for x in rows},'FACTORIAL')
    need(len({x['normalized_telemetry']['response_id'] for x in accepted})==54,'RESPONSE_ID')
    for x in rows:
        b=sent[key(x)];c=plan[key(x)]
        need(x['model']=='CLAUDE' and x['request_sha256']==b['request_sha256']==c['request_sha256'] and x['response_sha256']==b['transport']['response_sha256'] and x['repair_telemetry']==b['normalized_telemetry'] and x['write_files']==c['write_files'],'RECEIPT_JOIN')
        need(x['resolved']==(x['repair_status']=='RESOLVED') and (x['grade'] is None or x['grade']['resolved']==x['resolved']),'OUTCOME')
        for name in ('read_coverage','write_coverage','edit_coverage','guidance_coverage','eligible_write_coverage'):
            z=x[name]
            if z is not None:need(z['tp']+z['fn']==z['gold'] and z['tp']+z['fp']==z['selected'],'COVERAGE_COUNTS')
    ids=sorted({x['instance_id'] for x in rows});idx={(x['instance_id'],x['policy']):x for x in rows}
    need(len(ids)==18 and set(idx)==set(itertools.product(ids,POL)),'PAIRING')
    for i in ids:
        n,o,k=[idx[i,z] for z in POL]
        need(n['read_coverage']==o['read_coverage']==k['read_coverage'] and n['read_files']==o['read_files']==k['read_files'] and n['write_coverage']==o['write_coverage']==n['read_coverage'],'COMMON_READ')
    groups={z:summarize([x for x in rows if x['policy']==z]) for z in POL};allr=summarize(rows)
    for z,g in groups.items():
        for k in ('assigned','resolved','graded','statuses','f2p_pass','f2p_total_graded','p2p_pass','p2p_total_graded','preservation_graded','preservation_all_pass'):
            need(g[k]==v['summary'][z][k],'SUMMARY_'+k)
    need(Decimal(allr['cost_usd'])==Decimal(s['known_cost_usd']),'COST_SUM')
    paired={}
    for x,y in [('SOFT','NATIVE_LIKE'),('HARD','NATIVE_LIKE'),('HARD','SOFT')]:
        pairs=[(idx[i,x],idx[i,y]) for i in ids];w=sum(a['resolved'] and not b['resolved'] for a,b in pairs);l=sum(b['resolved'] and not a['resolved'] for a,b in pairs);n=w+l
        paired[x+'_vs_'+y]={'wins':w,'losses':l,'ties':18-n,'both_resolved':sum(a['resolved'] and b['resolved'] for a,b in pairs),'both_failed':sum(not a['resolved'] and not b['resolved'] for a,b in pairs),'mcnemar_exact_two_sided_unadjusted':min(1,2*sum(math.comb(n,k) for k in range(min(w,l)+1))/2**n),'equal_nonnull_patch_hashes':sum(a['patch_sha256'] is not None and a['patch_sha256']==b['patch_sha256'] for a,b in pairs),'risk_difference_pp':100*(w-l)/18}
    losses=[idx[i,'HARD'] for i in ids if idx[i,'NATIVE_LIKE']['resolved'] and not idx[i,'HARD']['resolved']]
    report=dict(status='V46_REPORT_LEVEL_EXPLORATORY_ANALYSIS_COMPLETE',source_pins=PINS,source_ledger_sha256=LEDGER,new_paid_calls=0,new_docker_runs=0,groups=groups,all_assignments_descriptive=allr,paired=paired,hard_losses_vs_native={'count':len(losses),'write_coverage_categories':dict(collections.Counter(covcat(x['write_coverage']) for x in losses)),'statuses':dict(collections.Counter(x['repair_status'] for x in losses))},accounting={'reported_dispatch_cost_usd':s['known_cost_usd'],'remaining_planning_budget_usd':s['remaining_after_reserve_usd'],'qwen_unsent_guard_estimate_usd':s['unsent_guard_estimate_usd'],'billing_complete':s['billing_complete'],'historical_shared_selection_acquisition_usd':h['cost_accounting']['actual_shared_selection_reported_usd'],'historical_selection_cost_not_recharged':True,'warm_common_read_construction_v43_seconds':p['wall_seconds'],'dispatch_wall_seconds':s['stage_wall_seconds'],'dispatch_cooldown_seconds':s['measured_cooldown_seconds'],'evaluation_wall_seconds':v['stage_wall_seconds'],'evaluation_client_peak_rss_bytes':v['client_process_resources']['peak_rss_bytes'],'dispatch_process_resources':s['process_resources'],'evaluation_client_process_resources':v['client_process_resources']},limitations=['18 exposed development tasks; no independent human semantic review.','Native-like is not an unrestricted native agent; common read context is fixed.','Paired exact tests are unadjusted exploratory; no equivalence/noninferiority or superiority claim.','Coverage is retrospective; reference files are not policy inputs; repeated assignments are not independent.','Observed pipeline seconds sum API+parse+executed evaluation+grading, not full end-to-end including shared selection, cooldown, infrastructure or idle time. Missing stage observations are excluded, not imputed.','Edit coverage unavailable without an applicable patch; denominator for observed edit micro recall is only observed patches.','Recovery trigger is diagnostic only: no applicable patch or outside-write NEED_FILE; no recovery executed.','No provider-side memory, native TTFT/prefill or decode throughput verified; billing incomplete.','Report-level joins and counts verified; raw local response, patch, container logs and gold bytes not independently regraded.','Qwen remains frozen and unexecuted. No adaptation from these results to pending requests.'])
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/'ANALYSIS.json').write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf-8')
    local=[]
    for x in rows:
        y={k:x[k] for k in ('instance_id','policy','repair_status','resolved','read_files','write_files','request_sha256','response_sha256','checkpoint_sha256','patch_sha256','need_file_count','need_file_outside_write_count','need_file_outside_read_count','need_file_reference_hit_count','denied_count','edited_files_count')}
        for k in ('read_coverage','write_coverage','edit_coverage','guidance_coverage','eligible_write_coverage'):
            y[k+'_category']=covcat(x[k]);y[k+'_recall']=x[k]['recall'] if x[k] else None
        for k in ('input_tokens','output_tokens','total_tokens','reasoning_tokens','cached_input_tokens','cache_write_tokens','cost_usd','response_wall_seconds'):y[k]=x['repair_telemetry'][k]
        for k in ('parse_timing','evaluation_timing','grading_timing'):
            for m in ('wall_seconds','docker_cpu_seconds','docker_peak_ram_bytes'):y[k+'_'+m]=x[k][m] if x[k] else None
        for k in ('f2p_pass','f2p_total','p2p_pass','p2p_total'):y[k]=x['grade'][k] if x['grade'] else None
        local.append(y)
    with (a.out/'ATTEMPTS_LOCAL.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(local[0]));w.writeheader();w.writerows(local)
    print('V46_PASS_54_JOINED_108_SEALED_18_PAIRED')
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for k in PINS:ap.add_argument('--'+k,type=P,required=True)
    ap.add_argument('--out',type=P,required=True);main(ap.parse_args())
