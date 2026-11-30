"""Read-only, zero-network audit of previously recorded embedding attempts. No raw response/vector/source reads."""
import argparse, hashlib, json, math, pathlib, csv, zipfile, uuid
from decimal import Decimal
HERE=pathlib.Path(__file__).resolve().parent
NAMES=('SAFE_RECEIPT.json','VECTOR_VALIDATION.json','RESPONSE_METADATA.json')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def valid(v):return type(v) in (int,float) and math.isfinite(v) and v>=0
def usage(records,key):
    vals=[]
    for x in records:
        u=x.get('usage',{})
        if isinstance(u,dict):
            v=u.get(key)
            if valid(v):vals.append(v)
    if not vals:return None
    if len(set(vals))!=1:raise ValueError('USAGE_CONFLICT')
    return vals[0]
def audit(root,pins):
    rows=[]
    for rel,files in sorted(pins.items()):
        d=root/rel;errors=[];data={}
        for n,h in files.items():
            p=d/n
            if not p.is_file() or sha(p)!=h:errors.append(n+':PIN_MISSING_OR_DRIFT')
        for n in ('ATTEMPT_STARTED.json','HTTP_STATUS.json',*NAMES,'OUTCOME.json'):
            p=d/n
            if p.is_file():
                try:data[n]=read(p)
                except Exception:errors.append(n+':UNREADABLE')
        if 'ATTEMPT_STARTED.json' not in data:errors.append('ATTEMPT_MARKER_MISSING')
        if rel.endswith('T11_DJ13658_QWEN_EMBED_BATCH001_V1_20261123'):
            if data.get('ATTEMPT_STARTED.json',{}).get('batch_sha_list_sha256')!='1032c875e71da83a709b5d6026a19eca708f196e22b7dae1e73e16f7c99a43d3':errors.append('BATCH001_IDENTITY_DRIFT')
        status=data.get('HTTP_STATUS.json',{}).get('status_code')
        try:
            sources=[data[n] for n in NAMES if n in data]; cost=usage(sources,'reported_cost_usd'); tokens=usage(sources,'total_tokens')
        except ValueError:cost=tokens=None;errors.append('USAGE_CONFLICT')
        kind='QUERY' if '/ISSUE_QUERY' in rel else 'PROBE' if 'DIAGNOSTIC' in rel else 'CODE'
        accepted='SAFE_RECEIPT.json' in data and not errors and status==200
        rows.append(dict(attempt=rel,http_status=status,kind=kind,accepted=accepted,cost_usd=None if errors else cost,total_tokens=None if errors else tokens,receipt_hash_verified=bool(files) and not errors,issues=';'.join(errors)))
    return rows
def summarize(rows):
    known=sum((Decimal(str(x['cost_usd'])) for x in rows if x['cost_usd'] is not None),Decimal(0));query=sum((Decimal(str(x['cost_usd'])) for x in rows if x['kind']=='QUERY' and x['cost_usd'] is not None),Decimal(0))
    unknown=[x['attempt'] for x in rows if x['cost_usd'] is None]; errors=[x['attempt'] for x in rows if x['issues']];sip=Decimal('.0040762');rep=Decimal('.02969');base=Decimal('.055204');cold=rep+sip+known;warm=rep+sip+query
    return dict(status='PINNED_RECEIPTS_AUDITED' if not errors else 'AUDIT_REVIEW_REQUIRED',known_embedding_cost_usd=str(known),known_query_cost_usd=str(query),unknown_cost_attempts=unknown,integrity_issues=errors,pinned_attempt_count=len(rows),accepted_receipt_count=sum(x['accepted'] for x in rows),known_embedding_tokens=sum(x['total_tokens'] for x in rows if x['total_tokens'] is not None),unknown_token_attempt_count=sum(x['total_tokens'] is None for x in rows),claude_cold_known_cost_lower_bound=str(cold),claude_cold_saving_upper_bound_pct=str(100*(1-cold/base)),claude_warm_known_cost_lower_bound=str(warm),claude_warm_saving_upper_bound_pct=str(100*(1-warm/base)),remaining_cold_budget_before_unknown_costs=str(base-cold),full_billing_verified=False,new_model_posts=0,notes='Pinned attempt audit, not account invoice reconciliation. Missing usage is unknown, never zero. Warm excludes reusable repository code indexing and probes; includes known issue-query embedding. Cold includes known historical code, query, and probe API spend. Local compute, time and memory excluded. No costs outside the enumerated pinned lineage included.')
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=pathlib.Path,required=True);ap.add_argument('--download',type=pathlib.Path,required=True);a=ap.parse_args();rows=audit(a.root,read(HERE/'ATTEMPT_PINS.json'));s=summarize(rows);import io
    o=io.StringIO();w=csv.DictWriter(o,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    dest=a.download/f'T11_DJ13658_V15_COST_AUDIT_SAFE_RESULT_{uuid.uuid4().hex[:12]}.zip'
    with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',json.dumps(s,indent=2));z.writestr('ATTEMPT_LEDGER.csv',o.getvalue())
    print(json.dumps(s,indent=2));print('SAFE_RESULT='+str(dest)+' SHA256='+sha(dest))
if __name__=='__main__':main()
