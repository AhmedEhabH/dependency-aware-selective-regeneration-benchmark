"""Independent aggregation from immutable per-attempt receipts. All denominators assigned."""
from collections import Counter
from decimal import Decimal as D
from math import comb
from statistics import mean

def pct(a,b):return float(100*(1-D(str(a))/D(str(b)))) if b else None

def compare(rows,sip,emb,query,old):
 def pack(ts):
  u=[x['usage'] for x in ts];c=sum((D(str(x['cost'])) for x in u),D(0));n=sum(t['resolved'] for t in ts)
  return dict(assigned=len(ts),resolved=n,graded=sum('grade' in t for t in ts),status_counts=dict(Counter(t['repair_status'] for t in ts)),input_tokens=sum(x['prompt_tokens'] for x in u),output_tokens=sum(x['completion_tokens'] for x in u),total_tokens=sum(x['total_tokens'] for x in u),reasoning_tokens=sum(x.get('completion_tokens_details',{}).get('reasoning_tokens',0) for x in u),cached_tokens=sum(x.get('prompt_tokens_details',{}).get('cached_tokens',0) for x in u),cost_usd=str(c),cost_per_resolved_usd=str(c/n) if n else None,mean_api_seconds=mean(t['transport']['latency_sec'] for t in ts),api_seconds=sum(t['transport']['latency_sec'] for t in ts),parser_seconds=sum(t.get('parse_timing',{}).get('wall_seconds',0) for t in ts),eval_seconds=sum(t.get('evaluation',{}).get('wall_seconds',0) for t in ts),need_file_attempts=sum(t.get('need_file_count',0)>0 for t in ts))
 out={}
 for m in ('QWEN','CLAUDE'):
  arms={a:[t for t in rows if t['model']==m and t['arm']==a] for a in ('BM25','RMCSS','GOLD')};assert all(len(x)==10 for x in arms.values())
  o={a:pack(x) for a,x in arms.items()};b=o['BM25'];r=o['RMCSS'];bc=D(b['cost_usd']);rc=D(r['cost_usd']);s=D(sip['cost']);e=D(emb['cost']);q=D(query['cost']);h=D(old['cost']);bt=b['total_tokens'];rt=r['total_tokens'];pairs=[];identical=[]
  for x,y,z in zip(*(sorted(arms[a],key=lambda x:x['instance_id']) for a in ('BM25','RMCSS','GOLD'))):
   assert x['instance_id']==y['instance_id']==z['instance_id'];pairs.append('WIN' if y['resolved'] and not x['resolved'] else 'LOSS' if x['resolved'] and not y['resolved'] else 'TIE')
   if y['request_sha256']==z['request_sha256']:identical.append({'instance_id':y['instance_id'],'rmcss_resolved':y['resolved'],'gold_resolved':z['resolved'],'same_patch':bool(y.get('patch_sha256')) and y.get('patch_sha256')==z.get('patch_sha256')})
  w,l,t=(pairs.count(x) for x in ('WIN','LOSS','TIE'));n=w+l;p=min(1,2*sum(comb(n,i) for i in range(min(w,l)+1))/2**n) if n else 1
  scenarios={}
  for label,cost,tokens in [('repair_only',D(0),0),('warm_query_plus_sip',q+s,query['tokens']+sip['tokens']),('incremental_new_index_plus_sip',e+s,emb['tokens']+sip['tokens']),('historical_acquisition_plus_incremental',h+e+s,old['tokens']+emb['tokens']+sip['tokens'])]:
   scenarios[label]={'selection_known_cost_usd':str(cost),'total_known_cost_usd':str(rc+cost),'cost_saving_pct':pct(rc+cost,bc),'total_known_tokens':rt+tokens,'token_saving_pct':pct(rt+tokens,bt),'cost_per_resolved_usd':str((rc+cost)/r['resolved']) if r['resolved'] else None}
  o['comparison']=dict(wins=w,losses=l,ties=t,paired_exact_two_sided_p=p,identical_gold_requests=identical,scenarios=scenarios,break_even_selection_cost_usd=str(bc-rc));out[m]=o
 return out
