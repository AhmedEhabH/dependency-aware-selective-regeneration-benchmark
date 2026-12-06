"""Offline exploratory analysis of pinned safe reports. Standard library only.
Public outputs aggregate; task ordinals remain in the private output.
"""
import argparse,csv,hashlib,itertools,json,math,random,statistics as st,zipfile
from pathlib import Path
from decimal import Decimal
PINS={56:'0c2a78a992682758ba0df4aaf3f57bfe0a4a56f2d3b3906ba665bed001e81418',58:'969a9a7412eaf810da7c1fa6f00301c19bfd28833a395e35d968c954cf14ee76',63:'7e5fc20003801e1e20d1dcfc2b4bf4e07a74a915c545a4138a5aec108a312b92',64:'5b9c434fe4017c9fc647b6ea94029945ceef3fdb352bab86f35206072662ce8e',65:'ab4d0429bd14493572c7162576af4089193f90b841bc30bc8047b9e326d604e6',66:'c6d988510d49ff2e11f2c0847a32c6b45d9b76570ab1e6b1b927bc74bfda260e'}
ARMS=['NATIVE_LIKE','SOFT','HARD_COMMON','HARD_COMPACT','ADAPTIVE_COMPACT']; BASE=ARMS[0]; CORE=[ARMS[i] for i in (0,1,2,4)]; N=19; B=20000; SEED=671206
NM='NOT_MEASURED'
def need(b,msg):
 if not b: raise ValueError(msg)
def load(src,n):
 matches=[p for p in src.glob(f'T11_V{n}_*SAFE_RESULT*.zip') if hashlib.sha256(p.read_bytes()).hexdigest()==PINS[n]]
 need(bool(matches),f'Missing pinned V{n}');p=matches[0]
 with zipfile.ZipFile(p) as z:
  need(z.namelist()==['REPORT.json'] and z.testzip() is None,'zip');return json.loads(z.read('REPORT.json'))
def dump(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf8')
def csvout(p,rows):
 if not rows:return
 with p.open('w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
def desc(v):
 if not v:return {'n':0,'status':NM}
 v=sorted(v);n=len(v);return {'n':n,'sum':sum(v),'mean':st.mean(v),'median':st.median(v),'sample_sd':st.stdev(v) if n>1 else None,'min':v[0],'max':v[-1],'p95_nearest_rank':v[math.ceil(.95*n)-1],'q1_inclusive':st.quantiles(v,n=4,method='inclusive')[0] if n>1 else v[0],'q3_inclusive':st.quantiles(v,n=4,method='inclusive')[2] if n>1 else v[0]}
def wilson(k,n):
 z=1.95996398454;p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d;return [c-h,c+h]
def signp(w,l):
 n=w+l;return min(1,2*sum(math.comb(n,k) for k in range(min(w,l)+1))/2**n) if n else 1.
def holm(rows):
 ix=sorted(range(len(rows)),key=lambda i:rows[i]['p']);m=len(ix);last=0
 for j,i in enumerate(ix):last=max(last,min(1,(m-j)*rows[i]['p']));rows[i]['holm_p']=last
 return rows
def quant(v,p):
 v=sorted(v);i=(len(v)-1)*p;a=int(i);return v[a]+(v[min(a+1,len(v)-1)]-v[a])*(i-a)
def savings(a,b):return 100*(b-a)/b if b else None
def front(vals,keys):
 def dominates(a,b):return all(vals[a][k]>=vals[b][k] if k=='correctness' else vals[a][k]<=vals[b][k] for k in keys) and any(vals[a][k]>vals[b][k] if k=='correctness' else vals[a][k]<vals[b][k] for k in keys)
 ds={b:[a for a in vals if a!=b and dominates(a,b)] for b in vals};return {'frontier':[a for a in vals if not ds[a]],'dominated_by':{a:x for a,x in ds.items() if x}}
def main(src,pub,priv):
 r={n:load(src,n) for n in PINS};pub.mkdir(parents=True,exist_ok=True);priv.mkdir(parents=True,exist_ok=True)
 need(r[63]['accepted_requests']==95 and r[63]['unresolved']==0 and r[64]['raw_receipts_verified']==95 and r[65]['by_arm']['ALL']['unknown_or_pending']==0 and r[66]['tasks']==19,'incomplete')
 need(r[64]['source_v63_zip_sha256']==PINS[63] and r[65]['source_v64_zip_sha256']==PINS[64] and r[65]['source_patch_ledger_sha256']==r[64]['patch_ledger_sha256'],'chain mismatch')
 for n in [63,64,65,66]:need(r[n]['confirmatory'] is False,'cohort')
 def idx(n):
  out={(x['ordinal'],x['arm']):x for x in r[n]['assignments']};need(len(out)==len(r[n]['assignments'])==95 and set(out)==set(itertools.product(range(1,20),ARMS)),f'V{n} keys');return out
 a,b,c=map(idx,[63,64,65]);sip={x['ordinal']:x['normalized_telemetry'] for x in r[56]['attempt_receipts']};sel={x['ordinal']:x for x in r[58]['tasks']};need(set(sip)==set(sel)==set(range(1,20)),'selection keys')
 rows=[]
 for i in range(1,20):
  for arm in ARMS:
   x,y,z=a[i,arm]['receipt'],b[i,arm],c[i,arm];need(z['state'] in ('RESOLVED','NOT_RESOLVED','MODEL_NO_VALID_PATCH','MODEL_PATCH_APPLICATION_FAILED') and z['patch_state']==y['state'],'status join');need(x['total_tokens']==x['input_tokens']+x['output_tokens'] and x['finish_reason']==y['finish_reason'],'token join');need(x['provider']=='Venice' and x['model']=='qwen/qwen3-coder','route');need(0<=x['cached_input_tokens']<=x['input_tokens'] and 0<=x['reasoning_tokens']<=x['output_tokens'],'subset')
   g=z['grade'];t=z.get('timings') or {};ready=y['state']=='PATCH_READY';need(ready==bool(t)==bool(g),'grade coverage');need(not ready or all(t[m]['exit']==0 for m in ('CANDIDATE','GRADE')),'infra');need(not ready or (g['resolved']==(g['f2p_pass']==g['f2p_total'] and g['p2p_pass']==g['p2p_total'])==(z['state']=='RESOLVED')),'grade check')
   sec=x['response_wall_seconds'];evaltime=sum(v['wall_seconds'] for v in t.values());s=sip[i];route=sel[i]
   row={'ordinal':i,'arm':arm,'effective_arm':y['effective_arm'],'resolved':int(z['state']=='RESOLVED'),'state':z['state'],'patch_state':y['state'],'finish_reason':x['finish_reason'],'input_tokens':x['input_tokens'],'output_tokens':x['output_tokens'],'total_tokens':x['total_tokens'],'cached_input_tokens':x['cached_input_tokens'],'uncached_input_tokens':x['input_tokens']-x['cached_input_tokens'],'cache_write_tokens':x['cache_write_tokens'],'reasoning_tokens':x['reasoning_tokens'],'cost_usd':float(Decimal(x['cost_usd'])),'response_seconds':sec,'headers_seconds':x['http_header_seconds'],'body_seconds':x['body_read_seconds'],'effective_output_tokens_per_response_second':x['output_tokens']/sec,'candidate_seconds':t['CANDIDATE']['wall_seconds'] if ready else None,'grader_seconds':t['GRADE']['wall_seconds'] if ready else None,'evaluation_seconds':evaltime,'measured_cumulative_seconds':sec+evaltime,'developer_e2e_seconds':None,'candidate_cpu_seconds':t.get('CANDIDATE',{}).get('docker_cpu_seconds'),'grader_cpu_seconds':t.get('GRADE',{}).get('docker_cpu_seconds'),'candidate_peak_ram_bytes':t.get('CANDIDATE',{}).get('docker_peak_ram_bytes'),'grader_peak_ram_bytes':t.get('GRADE',{}).get('docker_peak_ram_bytes'),'read_files':y['read_files'],'write_files':y['write_files'],'applied_files':y['applied_file_count'],'patch_bytes':y['patch_bytes'],'denied_blocks':y['denied_blocks'],'need_file_count':y['need_file_count'],'stray_lines':y['stray_lines'],'f2p_pass':g['f2p_pass'] if g else None,'f2p_total':g['f2p_total'] if g else None,'p2p_pass':g['p2p_pass'] if g else None,'p2p_total':g['p2p_total'] if g else None,'shared_sip_tokens':s['total_tokens'],'shared_sip_cost_usd':s['cost_usd'],'shared_sip_response_seconds':s['response_wall_seconds'],'shared_scoring_seconds':route['wall_seconds'],'R_files':route['R_files'],'S_files':route['S_files'],'R_bytes':route['R_source_bytes'],'S_bytes':route['S_source_bytes']}
   rows.append(row)
 need(sum(x['resolved'] for x in rows)==43,'resolved total');need(sum(x['total_tokens'] for x in rows)==4314069,'token total');need(abs(sum(x['cost_usd'] for x in rows)-float(r[63]['known_cost_usd']))<1e-10,'cost total')
 for arm in ARMS:
  rr=[x for x in rows if x['arm']==arm];ref=r[63]['by_arm'][arm];need(sum(x['resolved'] for x in rr)==r[65]['by_arm'][arm]['resolved'] and sum(x['total_tokens'] for x in rr)==ref['total_tokens'] and abs(sum(x['cost_usd'] for x in rr)-float(ref['cost_usd']))<1e-10,'arm totals')
 groups={arm:[x for x in rows if x['arm']==arm] for arm in ARMS};metrics=['input_tokens','output_tokens','total_tokens','cached_input_tokens','uncached_input_tokens','cache_write_tokens','reasoning_tokens','cost_usd','response_seconds','headers_seconds','body_seconds','effective_output_tokens_per_response_second','candidate_seconds','grader_seconds','evaluation_seconds','measured_cumulative_seconds','candidate_cpu_seconds','grader_cpu_seconds','candidate_peak_ram_bytes','grader_peak_ram_bytes','read_files','write_files','applied_files','patch_bytes','denied_blocks','need_file_count','stray_lines']; summaries={};tot=[]
 for arm,g in groups.items():
  k=sum(x['resolved'] for x in g); d={m:desc([x[m] for x in g if x[m] is not None]) for m in metrics};summaries[arm]={'resolved':k,'assigned':N,'success_rate':k/N,'wilson95':wilson(k,N),'descriptive':d,'outcome_counts':{s:sum(x['state']==s for x in g) for s in sorted({x['state'] for x in g})},'patch_counts':{s:sum(x['patch_state']==s for x in g) for s in sorted({x['patch_state'] for x in g})},'graded_test_totals':{m:sum(x[m] for x in g if x[m] is not None) for m in ['f2p_pass','f2p_total','p2p_pass','p2p_total']},'p2p_regression_cases':sum(x['p2p_pass'] is not None and x['p2p_pass']<x['p2p_total'] for x in g),'per_resolved':{m:d[m]['sum']/k if k else None for m in ['total_tokens','cost_usd','response_seconds','measured_cumulative_seconds']},'resource_consumed_by_failures':{m:sum(x[m] for x in g if not x['resolved']) for m in ['total_tokens','cost_usd','response_seconds','measured_cumulative_seconds']}}
  tot.append({'arm':arm,'resolved':k,'success_pct':100*k/N,**{m:d[m]['sum'] for m in ['input_tokens','output_tokens','total_tokens','cached_input_tokens','uncached_input_tokens','reasoning_tokens','cost_usd','response_seconds','evaluation_seconds','measured_cumulative_seconds']},**{m+'_per_resolved':v for m,v in summaries[arm]['per_resolved'].items()},'mean_response_seconds':d['response_seconds']['mean'],'median_response_seconds':d['response_seconds']['median'],'p95_response_seconds':d['response_seconds']['p95_nearest_rank'],'cache_fraction':d['cached_input_tokens']['sum']/d['input_tokens']['sum']})
 rng=random.Random(SEED);samples=[[rng.randrange(N) for _ in range(N)] for _ in range(B)]; comparisons=[]; metric_pairs=['resolved','total_tokens','response_seconds','cost_usd','measured_cumulative_seconds','input_tokens','output_tokens','evaluation_seconds']; by_metric={m:[] for m in metric_pairs}
 for ref,arm in itertools.combinations(ARMS,2):
  aa,bb=groups[arm],groups[ref];core=ref in CORE and arm in CORE
  for m in metric_pairs:
   av=[x[m] for x in aa];bv=[x[m] for x in bb];dv=[a-b for a,b in zip(av,bv)];w=sum(x>0 for x in dv);l=sum(x<0 for x in dv);boot=[sum(dv[i] for i in s)/N for s in samples];row={'policy':arm,'reference':ref,'core_four':core,'metric':m,'mean_difference_policy_minus_reference':st.mean(dv),'median_difference':st.median(dv),'bootstrap95_low':quant(boot,.025),'bootstrap95_high':quant(boot,.975),'positive_differences':w,'negative_differences':l,'ties':N-w-l,'paired_sign_effect':(w-l)/(w+l) if w+l else 0,'p':signp(w,l),'test':'exact McNemar' if m=='resolved' else 'exact paired sign test'}
   if m=='resolved':row.update(both_success=sum(a==b==1 for a,b in zip(av,bv)),both_fail=sum(a==b==0 for a,b in zip(av,bv)))
   else:
    ratios=[savings(sum(av[i] for i in s),sum(bv[i] for i in s)) for s in samples if sum(bv[i] for i in s)>0];row.update(savings_pct=savings(sum(av),sum(bv)),savings_bootstrap95_low=quant(ratios,.025) if ratios else None,savings_bootstrap95_high=quant(ratios,.975) if ratios else None)
   by_metric[m].append(row);comparisons.append(row)
 for m,rs in by_metric.items():holm(rs)
 # separate correction for six core comparisons; all-ten remains the full exploratory family
 for m,rs in by_metric.items():
  cs=[dict(x) for x in rs if x['core_four']];holm(cs);lookup={(x['reference'],x['policy']):x['holm_p'] for x in cs}
  for x in rs:x['holm_core_six_p']=lookup.get((x['reference'],x['policy']))
 # 6 objective pairs + four-dimensional frontier, core and all arms, each measured boundary.
 sc={'repair_only':{},'repair_plus_independent_evaluation':{},'partial_shared_selection_repair':{}}
 for arm,g in groups.items():
  k=sum(x['resolved'] for x in g);tok=sum(x['total_tokens'] for x in g);cost=sum(x['cost_usd'] for x in g);tm=sum(x['response_seconds'] for x in g)
  sc['repair_only'][arm]={'correctness':k/N,'tokens':tok,'latency':tm,'cost':cost};sc['repair_plus_independent_evaluation'][arm]={'correctness':k/N,'tokens':tok,'latency':sum(x['measured_cumulative_seconds'] for x in g),'cost':cost};sc['partial_shared_selection_repair'][arm]={'correctness':k/N,'tokens':tok+sum(x['shared_sip_tokens'] for x in g),'latency':tm+sum(x['shared_sip_response_seconds']+x['shared_scoring_seconds'] for x in g),'cost':cost+sum(x['shared_sip_cost_usd'] for x in g)}
 keys=['correctness','tokens','latency','cost'];fronts=[];weights={'accuracy_first':[.7,.1,.1,.1],'token_first':[.1,.7,.1,.1],'latency_first':[.1,.1,.7,.1],'cost_first':[.1,.1,.1,.7],'balanced':[.25]*4};pref=[];trade=[];constraints=[]
 for boundary,vals in sc.items():
  for cohort,arms in [('core_four',CORE),('all_five',ARMS)]:
   vv={a:vals[a] for a in arms}
   for ks in list(itertools.combinations(keys,2))+[tuple(keys)]:
    f=front(vv,ks);fronts.append({'boundary':boundary,'cohort':cohort,'objectives':list(ks),**f})
    if len(ks)==2:
     for arm in arms:trade.append({'boundary':boundary,'cohort':cohort,'objective_x':ks[0],'objective_y':ks[1],'arm':arm,'x':vv[arm][ks[0]],'y':vv[arm][ks[1]],'pareto':arm in f['frontier'],'x_relative_to_native':vv[arm][ks[0]]-vv[BASE][ks[0]] if ks[0]=='correctness' else savings(vv[arm][ks[0]],vv[BASE][ks[0]]),'y_relative_to_native':vv[arm][ks[1]]-vv[BASE][ks[1]] if ks[1]=='correctness' else savings(vv[arm][ks[1]],vv[BASE][ks[1]])})
   norm={a:{} for a in arms}
   for k in keys:
    low=min(v[k] for v in vv.values());high=max(v[k] for v in vv.values())
    for a in arms:
     norm[a][k]=((vv[a][k]-low if k=='correctness' else high-vv[a][k])/(high-low)) if high>low else 1.0
   for name,ws in weights.items():
    scores={a:sum(w*norm[a][k] for k,w in zip(keys,ws)) for a in arms};pref.append({'boundary':boundary,'cohort':cohort,'scenario':name,'weights':dict(zip(keys,ws)),'scores':scores,'top_observed':[a for a in arms if abs(scores[a]-max(scores.values()))<1e-12]})
   for ref in [BASE,'SOFT','HARD_COMMON']:
    for a in arms:
     if a==ref:continue
     dv=[x['resolved']-y['resolved'] for x,y in zip(groups[a],groups[ref])];lo=quant([sum(dv[i] for i in s)/N for s in samples],.025);rd=st.mean(dv)
     for margin in [0,.05,.10]:constraints.append({'boundary':boundary,'cohort':cohort,'policy':a,'reference':ref,'margin_pp':100*margin,'observed_rd_pp':100*rd,'observed_pass':rd>=-margin,'bootstrap_lower_pp':100*lo,'descriptive_lower_above_margin':lo>-margin,'formal_NI':'NOT_ESTABLISHED','token_savings_pct':savings(vv[a]['tokens'],vv[ref]['tokens']),'latency_savings_pct':savings(vv[a]['latency'],vv[ref]['latency']),'cost_savings_pct':savings(vv[a]['cost'],vv[ref]['cost'])})
 # exploratory retrospective oracle, not a router; full task records kept separately.
 oracle={}
 for label,arms in [('common_read_fixed',CORE[:3]),('native_adaptive',[BASE,ARMS[-1]]),('all_five',ARMS)]:
  best=max(sum(x['resolved'] for x in groups[a]) for a in arms);u=sum(any(groups[a][i]['resolved'] for a in arms) for i in range(N));oracle[label]={'best_fixed_observed':best,'union_resolved':u,'headroom_tasks':u-best,'headroom_pp':100*(u-best)/N}
 ni=[{'discordance':d,'margin_pp':m,'power':power,'approx_n':math.ceil((1.95996398454+z)**2*d/(m/100)**2)} for d in [.05,2/19,.15,.2,.3,.4] for m in [3,5,7.5,10] for power,z in [(0.8,.84162123357),(.9,1.28155156554)]]
 stages={str(n):{k:r[n].get(k,NM) for k in ['wall_seconds','client_cpu_seconds','client_process_resources','session_cooldown_wall_seconds','known_cost_usd']} for n in PINS};stages['V56_shared_sip']={'tokens':sum(s['total_tokens'] for s in sip.values()),'cost_usd':sum(s['cost_usd'] for s in sip.values()),'response_seconds':sum(s['response_wall_seconds'] for s in sip.values())};stages['V58_scoring_task_sum_seconds']=sum(s['wall_seconds'] for s in sel.values());stages['V62_auth_rejection']={'reported_cost':'0','billing_reserve_usd':'0.16126010','wall_seconds':r[63]['historical_auth_rejection']['old_wall_seconds'],'not_accepted_generation':True};stages['V54_embedding']={'verified_in_prior_stage_not_in_source_pack':'reported historical cost 0.01286304; no task-level attribution here'}
 data={'status':'V67_OFFLINE_EXPLORATORY_MULTI_OBJECTIVE_ANALYSIS_COMPLETE','source_zip_sha256':PINS,'cohort':'19 qualified Django tasks; historical bounded Native-like, Soft, Hard-common, Hard-compact, heuristic Adaptive-compact; no registered unrestricted Native or calibrated Adaptive','new_model_posts':0,'new_docker_runs':0,'confirmatory':False,'billing_reconciled':False,'method':{'bootstrap_replicates':B,'seed':SEED,'confidence':'paired percentile bootstrap descriptive, small-sample limitations; Wilson for individual correctness; no formal NI','multiplicity':'Holm per metric across 10 comparisons; additional six-core family; not cross-metric confirmatory control','core_four':CORE,'time':'sum of measured response and evaluator/grade components, not developer E2E; ungraded cases have no evaluator run (structural zero), no fabricated tests','shared_selection':'V56 SIP plus V58 scoring added once per task per stand-alone counterfactual policy; not actual repeated acquisition; incomplete, excludes embeddings, BM25/history and prep not attributable; same common overhead for all arms','preference':'min-max normalized benefit on cohort; 0.7 priority, 0.1 others or equal 0.25; hypothetical only','margins':'0,5,10 pp exploratory sensitivity; not new preregistration'},'summary':summaries,'boundary_totals':sc,'comparisons':comparisons,'pareto':fronts,'preference':pref,'correctness_constraints':constraints,'oracle':oracle,'sample_size_scenarios':ni,'stage_ledger':stages,'coverage':{k:r[66][k] for k in ['selector_aggregate','arm_aggregate','need_file_signals']},'not_measured':['complete developer-facing end-to-end latency','task-level prompt construction/patch preparation time','complete task-level lexical/history/dependency/embedding selection overhead','visible validation time separate from hidden evaluator','provider TTFT/prefill/decode rate/peak RAM/VRAM','energy','invoice-reconciled cost','recovery overhead (not executed in primary)','unrestricted Native and calibrated Adaptive outcomes']}
 boundary_rows=[]
 for boundary,vals in sc.items():
  for arm,v in vals.items():
   k=summaries[arm]['resolved'];base=vals[BASE];boundary_rows.append({'boundary':boundary,'arm':arm,'resolved':k,'success_pct':100*v['correctness'],'correctness_difference_pp':100*(v['correctness']-base['correctness']),'total_tokens':v['tokens'],'cumulative_seconds':v['latency'],'cost_usd':v['cost'],'token_savings_pct':savings(v['tokens'],base['tokens']),'time_savings_pct':savings(v['latency'],base['latency']),'cost_savings_pct':savings(v['cost'],base['cost']),'tokens_per_resolved':v['tokens']/k if k else None,'seconds_per_resolved':v['latency']/k if k else None,'cost_per_resolved':v['cost']/k if k else None})
 data['boundary_efficiency']=boundary_rows
 csvout(pub/'BOUNDARY_EFFICIENCY.csv',boundary_rows)
 csvout(pub/'PARETO_FRONTIERS.csv',[{**f,'objectives':'+'.join(f['objectives']),'frontier':';'.join(f['frontier']),'dominated_by':json.dumps(f['dominated_by'],sort_keys=True)} for f in fronts])
 csvout(pub/'PREFERENCE_SENSITIVITY.csv',[{**p,'weights':json.dumps(p['weights'],sort_keys=True),'scores':json.dumps(p['scores'],sort_keys=True),'top_observed':';'.join(p['top_observed'])} for p in pref])
 dump(pub/'ANALYSIS.json',data);csvout(pub/'POLICY_SUMMARY.csv',tot);csvout(pub/'PAIRED_COMPARISONS.csv',comparisons);csvout(pub/'OBJECTIVE_TRADEOFFS.csv',trade);csvout(pub/'CORRECTNESS_CONSTRAINTS.csv',constraints);csvout(pub/'SAMPLE_SIZE.csv',ni);csvout(priv/'TASK_METRICS_PRIVATE.csv',rows)
 print('VERIFIED_REPORTS=6; ASSIGNMENTS=95; RESOLVED=43; PAIRWISE_ROWS='+str(len(comparisons))+'; TRADEOFF_ROWS='+str(len(trade))+'; NEW_MODEL_POSTS=0')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--public',type=Path,required=True);p.add_argument('--private',type=Path,required=True);a=p.parse_args();main(a.source,a.public,a.private)
