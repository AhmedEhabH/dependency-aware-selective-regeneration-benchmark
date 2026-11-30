"""Fresh exploratory offline selection inputs; no dispatch or evaluator access."""
import argparse,collections,csv,importlib,json,os,re,socket,sys,time,uuid,zipfile
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
import run19 as r
import run34 as v34
import plan31 as p31
import qualify30 as q
import offline20 as o
import run_v6 as v6
H=Path(__file__).resolve().parent
PIN34='4ee5db209b3bfe24b5ac1676288bb619bd25c9a3fc6fcf5a83a1b56eda95bcc1'
need=r.need

def final_report():
    need(r.hf(H/'V34_SAFE.zip')==PIN34,'V34_PIN')
    with zipfile.ZipFile(H/'V34_SAFE.zip') as z:
        need(z.testzip() is None and z.namelist()==['REPORT.json'],'V34_ZIP');a=json.loads(z.read('REPORT.json'))
    need(a['status']=='FRESH_EMBEDDINGS_COMPLETE_EXPLORATORY_ONLY_BILLING_PENDING' and a['protocol_sha256']==v34.PROTOCOL and a['sealed_plan_sha256']==v34.SEAL and a['admission']=='EXPLORATORY_ONLY' and a['confirmatory'] is False and a['billing_complete'] is False,'V34_STATUS')
    need(a['new_embedding_posts']==a['verified_requests']==a['accepted_groups']==204 and a['accepted_new_code_units']==1708 and a['accepted_query_vectors']==18 and a['verified_cached_code_units']==18274 and a['remaining_unsent_groups']==0 and not a['unresolved_or_invalid_groups'],'V34_COUNTS')
    need(all(a[x]==0 for x in ('new_model_posts','new_sip_posts','new_repair_posts','new_behavioral_test_runs')),'V34_UNEXPECTED_CALLS')
    u=a['accepted_usage_receipts'];need([x['id'] for x in u]==[f'C{i:04d}' for i in range(1,187)]+[f'Q{i:02d}' for i in range(1,19)],'V34_RECEIPT_ORDER')
    need(sum(x['usage']['prompt_tokens'] for x in u)==a['known_accepted_prompt_tokens']==2399738 and sum(x['usage']['total_tokens'] for x in u)==a['known_accepted_total_tokens']==2399738 and sum(Decimal(x['usage']['cost_usd']) for x in u)==Decimal(a['known_total_embedding_cost_usd'])==Decimal('0.02399738'),'V34_USAGE')
    return a

def matrix(plan,base,specs,expected):
    import numpy as np
    cached=plan['cached_unit_sources'];missing=plan['missing_unit_utf8_lengths'];keys=sorted(set(cached)|set(missing));idx={k:i for i,k in enumerate(keys)};need(len(keys)==len(cached)+len(missing),'DUPLICATE_PLAN_KEYS');mat=np.empty((len(keys),4096),np.float32);seen=set();queries={}
    def add(k,v,n):
        need(k in idx and k not in seen,'MATRIX_DUPLICATE_OR_UNKNOWN');mat[idx[k]]=(v.astype(np.float64)/n).astype(np.float32);seen.add(k)
    by=collections.defaultdict(list)
    for k,e in cached.items():by[e['vector_file']].append((k,e))
    for file,entries in by.items():
        f=Path(file);h=r.hf(f);need(all(e['vector_sha256']==h for _,e in entries),'CACHE_HASH');ks,vs,ns=o.checked_array(r.load(f))
        for k,e in entries:
            j=e['row'];need(type(j)is int and 0<=j<len(ks) and ks[j]==k,'CACHE_ROW');add(k,vs[j],ns[j])
    need([s['id'] for s in specs]==[a['id'] for a in expected],'RECEIPT_ORDER')
    need({x.name for x in (base/'groups').iterdir()}=={s['id'] for s in specs},'GROUP_SET')
    for s,ex in zip(specs,expected):
        a=v34.receipt(base,s);need(a is not None and {k:a[k] for k in ex}==ex,'V34_RECEIPT_MISMATCH')
        f=base/'groups'/s['id']/'PRIVATE_UNIT_VECTORS.json';ks,vs,ns=o.checked_array(r.load(f));need(ks==s['keys'] and r.hf(f)==a['vectors_file_sha256'],'NEW_VECTOR_KEYS')
        if s['kind']=='QUERY':
            need(len(ks)==1 and ks[0] not in queries,'QUERY_DUPLICATE');queries[ks[0]]=vs[0]
        else:
            for k,v,n in zip(ks,vs,ns):add(k,v,n)
    need(seen==set(keys) and set(queries)==set(plan['maps']),'MATRIX_COVERAGE');return mat,idx,queries

def verify_inventory(root,t,prev,inv):
    i=t['instance_id'];f=root/'inventories'/(i+'.json');need(r.hf(f)==prev['inventory_sha256'],'INVENTORY_PIN');x=r.load(f);need(x['inventory']==inv and len(inv['files'])==prev['candidate_files'] and len({k for a in inv['files'].values() for k in a['units']})==prev['unique_code_units'],'INVENTORY_COVERAGE')

def main(wp,download):
    start=time.monotonic();out=wp/'audit_results'/H.name/uuid.uuid4().hex[:12];out.mkdir(parents=True);report={'status':'STOP_REVIEW','admission':'EXPLORATORY_ONLY','confirmatory':False,'dispatch_authorized':False,'human_review':'NOT_PERFORMED','semantic_test_relevance':'NOT_INDEPENDENTLY_VERIFIED','new_embedding_posts':0,'new_model_posts':0,'new_sip_posts':0,'new_repair_posts':0,'new_behavioral_test_runs':0,'billing_complete':False,'gold_read':False,'graph_mode':'OFF','cochange_sparse':'PENDING_SIP','local_artifacts':str(out),'tasks':[]}
    try:
        need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT_OFFLINE');r.sanitize_git();os.environ.update(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_ALLOW_PROTOCOL='file')
        with patch.object(socket.socket,'connect',o.no_net),patch.object(socket.socket,'connect_ex',o.no_net),patch.object(socket,'create_connection',o.no_net):
            a=final_report();root,seal,plan=v34.preflight(wp);v29,raw29,v30,raw30=p31.receipts();src,pub,ts=p31.public_inputs(wp,v29,raw29,v30,raw30);v31,_=v34.g.receipt(31);_,_,_,protocol=v34.chain();base=wp/'audit_results'/'T11_DJANGO_FRESH_EMBEDDING_EXECUTION_V34_20261128'/'sealed_222c18638cc8';need(not (base/'SESSION.lock').exists(),'V34_ACTIVE')
            source=wp/'active'/'d7-r4-integration'/'src';need(all(r.hf(wp/n)==h for n,h in protocol['source_pins'].items() if n.startswith('active/d7-r4-integration/src/')),'FROZEN_SOURCE_DRIFT');mods=v6.source_modules(source);extra={}
            for n,h in o.EXTRA.items():
                f=source/(n.replace('.','/')+'.py');need(r.hf(f)==h,'DENSE_SOURCE_DRIFT');m=importlib.import_module(n);need(Path(m.__file__).resolve()==f.resolve(),'DENSE_IMPORT_DRIFT');extra[n]=m
            need(r.hf(H/'deployment_artifact.json')==protocol['phase1']['selection']['classifier_sha256'],'CLASSIFIER_PIN');v6.load_model(H/'deployment_artifact.json')
            need(r.hf(H/'ANCHOR_UNIVERSE.csv')==v6.UNIVERSE_SHA and r.hf(H/'FROZEN_REQUEST.txt')==v6.REQ_SHA,'ANCHOR_PINS');uni=list(csv.DictReader((H/'ANCHOR_UNIVERSE.csv').open(encoding='utf8')));req,_=v6.make_request(mods['p1_evaluation'],sorted(x['path'] for x in uni),uni);need(r.sha(v6.dump(req))=='7c314fe7a0bdb6cc9bf91f6b4f7c08b4795ccda37c6c2902f89f1e4d675e76df','ANCHOR_SIP_DRIFT')
            mat,idx,queries=matrix(plan,base,seal['requests'],a['accepted_usage_receipts']);need(len(idx)==19982 and len(queries)==18 and not (base/'SESSION.lock').exists(),'FINAL_MATRIX');print('VERIFIED_MATRIX=19982 CODE + 18 QUERY',flush=True)
            for t,prev,iv in zip(ts,v29['tasks'],v31['tasks'],strict=True):
                i=t['instance_id'];need(i==prev['instance_id']==iv['instance_id'],'TASK_ORDER');d=src/'parents'/i;repo=d/'repo';need(t['base_commit']==prev['parent']['parent'] and q.read(d/'PARENT.json')==prev['parent'],'PARENT_RECEIPT');q.verify_parent(repo,t['base_commit'],prev['parent']['verified']['tree'],prev['parent']['verified']['ancestor_count']);b=pub/i/'request.txt';q.pin(b,t['issue_sha256']);inv=plan['maps'][i];verify_inventory(root,t,iv,inv);need(r.sha(b.read_bytes())==inv['query']['sha256'],'ISSUE_PLAN_DRIFT');print('OFFLINE_SIGNALS='+i,flush=True)
                rec=o.task_signals(t,repo,inv,b.read_bytes().decode('utf8'),queries[i],mat,idx,mods,extra['benchmark.issue_grounded.dense'],extra['benchmark.signal.swrank_adapter'],prev['parent']['verified']['ancestor_count'],out/i);report['tasks'].append(rec);print('TASK_READY='+i,flush=True)
            need(len(report['tasks'])==18,'TASK_COUNT');report.update(status='FRESH_OFFLINE_SIGNALS_COMPLETE_SIP_SEALED_EXPLORATORY_ONLY',source_v34_sha256=PIN34,protocol_sha256=v34.PROTOCOL,sealed_embedding_plan_sha256=v34.SEAL,sip_requests_sealed=18,verified_code_vectors=19982,verified_query_vectors=18,known_incremental_embedding_cost_usd=a['known_total_embedding_cost_usd'],known_incremental_embedding_tokens=a['known_accepted_prompt_tokens'],query_embedding_cost_usd='0.00004466',query_embedding_tokens=4466,source_pins={**v6.PINS,**o.EXTRA});r.put(out/'OFFLINE_SEAL.json',report);report['offline_seal_sha256']=r.hf(out/'OFFLINE_SEAL.json')
    except Exception as e:
        report['stop']=str(e) if re.fullmatch(r'STOP_[A-Za-z0-9_.-]+',str(e)) else type(e).__name__
    report['wall_seconds']=time.monotonic()-start;r.NAME=H.name;r.report_zip(argparse.Namespace(download=download),report);return 0 if report['status'].startswith('FRESH_OFFLINE_SIGNALS_COMPLETE') else 35
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--wp2',type=Path,required=True);p.add_argument('--download',type=Path,required=True);a=p.parse_args();sys.exit(main(a.wp2,a.download))
