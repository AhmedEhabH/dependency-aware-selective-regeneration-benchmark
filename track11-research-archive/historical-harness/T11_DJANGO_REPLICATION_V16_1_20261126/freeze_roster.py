"""Independent-of-current-case roster selection; no model, repository or evaluator calls."""
import hashlib,json,pathlib,re,sys
DATASET='princeton-nlp/SWE-bench_Verified'
REVISION='c104f840cc67f8b6eec6f759ebc8b2693d585d4a'
SEED='20261124-T11-DJANGO-REPLICATION-V16'
N=10
EXCLUDED=('django__django-11119','django__django-11951','django__django-13658','django__django-16950','matplotlib__matplotlib-14623','matplotlib__matplotlib-20859','matplotlib__matplotlib-26208','pydata__xarray-3151','sphinx-doc__sphinx-7462','sympy__sympy-20428','sphinx-doc__sphinx-7757')
COLS=('instance_id','repo','base_commit','problem_statement')
def sha(b):return hashlib.sha256(b).hexdigest()
def encode(o):return (json.dumps(o,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode('utf-8')
def need(v,msg):
    if not v:raise ValueError(msg)
def rank(i):return sha((SEED+'\n'+i).encode())
def choose(rows, population=500):
    need(len(rows)==population,'POPULATION_MISMATCH')
    ids=[r['instance_id'] for r in rows];need(len(set(ids))==population,'DUPLICATE_ID')
    need(set(EXCLUDED[:10])<=set(ids),'HISTORICAL_ROSTER_NOT_IN_SNAPSHOT')
    eligible=[]
    for r in rows:
        i=r['instance_id']
        if not i.startswith('django__django-'):continue
        need(r['repo']=='django/django' and re.fullmatch(r'django__django-\d+',i) is not None,'DJANGO_IDENTITY')
        if i in EXCLUDED:continue
        need(re.fullmatch(r'[0-9a-f]{40}',r['base_commit']) is not None and isinstance(r['problem_statement'],str) and r['problem_statement'].strip(),'INVALID_INPUT')
        eligible.append(r)
    eligible.sort(key=lambda r:(rank(r['instance_id']),r['instance_id']));need(len(eligible)>=N,'INSUFFICIENT_ELIGIBLE')
    selected=eligible[:N]
    def record(r):return dict(instance_id=r['instance_id'],repo=r['repo'],base_commit=r['base_commit'],issue_sha256=sha(r['problem_statement'].encode('utf8')),selection_rank_key=rank(r['instance_id']))
    return dict(dataset=DATASET,revision=REVISION,split='test',population=population,eligible_count=len(eligible),excluded_ids=list(EXCLUDED),selection_rule='ascending SHA256(UTF8(seed + LF + instance_id)), first 10; ties by ID',seed=SEED,eligible=[record(r) for r in eligible],tasks=[dict(position=i+1,**record(r)) for i,r in enumerate(selected)],new_model_posts=0,scope_selection='NOT_RUN',repair_e2e='NOT_RUN',gold_fields_accessed_by_roster_code=False,confirmatory_claim=False),selected

def verify_anchor(rows):
    matches=[r for r in rows if r['instance_id']=='django__django-13658']
    need(len(matches)==1,'HISTORICAL_ANCHOR_MISSING')
    r=matches[0]
    need(r['repo']=='django/django' and r['base_commit']=='0773837e15bb632afffb6848a58c59a791008fa1','HISTORICAL_ANCHOR_PARENT_DRIFT')
    need(sha(r['problem_statement'].encode('utf8'))=='764f9340434a4ec85588c26979702eceac011b8e753ca0165b78bbdefae98bb5','HISTORICAL_ANCHOR_ISSUE_DRIFT')

def main():
    from datasets import load_dataset
    from huggingface_hub import HfApi
    out=pathlib.Path('/output');need(not any(out.iterdir()),'NONEMPTY_OUTPUT')
    info=HfApi().dataset_info(DATASET,revision=REVISION,token=False)
    need(info.sha==REVISION,'REMOTE_REVISION_MISMATCH')
    ds=load_dataset(DATASET,revision=REVISION,split='test',token=False)
    # Project immediately; no reference patch, test labels, hints, difficulty, or outcomes are accessed by this code.
    rows=list(ds.select_columns(list(COLS)))
    verify_anchor(rows)
    roster,selected=choose(rows)
    roster['historical_anchor_verified']=True
    roster['remote_revision_verified']=True
    for r in selected:
        d=out/'inputs'/r['instance_id'];d.mkdir(parents=True)
        (d/'request.txt').write_bytes(r['problem_statement'].encode('utf8'))
    (out/'ROSTER.json').write_bytes(encode(roster))
    print('ROSTER_SHA256='+sha((out/'ROSTER.json').read_bytes()))
if __name__=='__main__':main()
