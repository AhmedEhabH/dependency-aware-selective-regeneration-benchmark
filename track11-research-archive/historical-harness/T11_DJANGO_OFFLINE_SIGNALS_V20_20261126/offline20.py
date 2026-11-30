"""No API dispatch: verify final ledger, dense and history signals, seal SIP inputs."""
import argparse, collections, csv, importlib, json, math, os, socket, sys, time, uuid, zipfile
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal
import run19 as r
import final429 as fin
import run_v6 as v6
H=Path(__file__).resolve().parent
need=r.need
FINAL='480e2da47afcf7b381241d2d947b998b85c3b24df240355e0b19abc865cb4a95'
LEDGER='acad0c1518182d7f37eab2cc54a4c9e207025221a01fc6e217f8e0515f9aa3ca'
MAPPING='4f92fbf3ce05701ffdbecd11409bbdfce701ade5b10df8fbe023111cb79ee78d'
EXTRA={'benchmark.issue_grounded.dense':'65c28d8461a62ad301dbbd5ee9c7c326fd643b69eb6c3e8cc6e0facab2016528','benchmark.signal.swrank_adapter':'7b23ca5cf312432b4e6b1906dd6bbcf65b3c6672ee024dc6c6c2350a93ec7a1a'}

def no_net(*a,**kw):raise RuntimeError('STOP_OFFLINE_NETWORK')
def final_inputs(base):
 rec=r.receipt('V19_6_FINAL.zip',FINAL)
 need(rec['status']=='EMBEDDINGS_COMPLETE_DEVELOPMENT_ONLY_BILLING_PENDING' and rec['accepted_groups']==266 and rec['accepted_new_code_units']==10068 and rec['accepted_query_vectors']==10 and rec['ledger_sha256']==LEDGER and rec['accepted_mapping_sha256']==MAPPING and rec['billing_complete'] is False,'FINAL_RECEIPT')
 for n,h in fin.PINS.items():need(r.hf(H/n)==h,'RECOVERY_SOURCE_DRIFT')
 specs=fin.prior.old.verify_seal(base);state,s,entry,_=fin.baseline(base,specs)
 report={};need(fin.snapshot(base,state,s,entry,report)=='ACCEPTED','FINAL_NOT_ACCEPTED')
 need(report['ledger_sha256']==LEDGER and report['known_total_embedding_cost_usd']=='0.04154247' and report['known_accepted_prompt_tokens']==4154247,'FINAL_LEDGER_DRIFT')
 p=base/'RECOVERY_ACCEPTED_MAPPING.json';need(r.hf(p)==MAPPING,'MAPPING_DRIFT');m=r.load(p);mapping=m['accepted_group_paths'];need(mapping=={**state[4],s['id']:fin.REL} and m['ledger_sha256']==LEDGER,'MAPPING_CONTENT')
 return specs,mapping

def checked_array(obj,dim=4096):
 import numpy as np
 keys=obj['unit_hashes'];v=np.asarray(obj['vectors'],dtype=np.float32)
 need(len(set(keys))==len(keys) and v.shape==(len(keys),dim) and np.isfinite(v).all(),'VECTOR_SHAPE');norm=np.linalg.norm(v.astype(np.float64),axis=1);need(bool((norm>0).all()),'ZERO_NORM');return keys,v,norm

def matrix(plan,base,specs,mapping):
 import numpy as np
 cached=plan['cached_unit_sources'];missing=plan['missing_unit_utf8_lengths'];keys=sorted(set(cached)|set(missing));idx={k:i for i,k in enumerate(keys)};need(len(keys)==18737,'MATRIX_KEYS');mat=np.empty((len(keys),4096),np.float32);seen=set();queries={}
 def add(k,v,n):
  need(k in idx and k not in seen,'MATRIX_DUPLICATE_OR_UNKNOWN');mat[idx[k]]=(v.astype(np.float64)/n).astype(np.float32);seen.add(k)
 files=collections.defaultdict(list)
 for k,e in cached.items():files[e['vector_file']].append((k,e))
 for file,entries in files.items():
  p=Path(file);need(r.hf(p)==entries[0][1]['vector_sha256'] and all(e['vector_sha256']==entries[0][1]['vector_sha256'] for k,e in entries),'CACHE_HASH');ks,vs,ns=checked_array(r.load(p))
  for k,e in entries:
   j=e['row'];need(ks[j]==k,'CACHE_ROW');add(k,vs[j],ns[j])
 for s in specs:
  d=base/mapping[s['id']];a=r.load(d/'ACCEPTED.json');p=d/'PRIVATE_UNIT_VECTORS.json';need(r.hf(p)==a['vectors_file_sha256'],'NEW_VECTOR_HASH');ks,vs,ns=checked_array(r.load(p));need(ks==s['keys'],'NEW_VECTOR_KEYS')
  if s['kind']=='QUERY':need(len(ks)==1 and ks[0] not in queries,'QUERY_DUPLICATE');queries[ks[0]]=vs[0]
  else:
   for k,v,n in zip(ks,vs,ns):add(k,v,n)
 need(seen==set(keys) and set(queries)==set(plan['maps']),'MATRIX_COVERAGE');return mat,idx,queries

def sip(p1,task,paths,uni,query):
 need((p1.P1_MODEL,p1.P1_PROVIDER_TAG,p1.P1_TEMPERATURE,p1.P1_MAX_COMPLETION_TOKENS)==(v6.MODEL,v6.ROUTE,0,16384),'SIP_ROUTE_CONSTANTS')
 case=p1.P1CaseBundle(case_id=task['instance_id'],repository='django/django',repository_url='https://github.com/django/django',parent_commit=task['base_commit'],target_commit='',intent_text=query,candidate_paths=tuple(paths),candidate_records=tuple(uni),graph_edges=(),public_bundle_sha256='')
 mapping=p1.build_p1_candidate_map(case.candidate_paths);mp=dict(mapping.id_to_path);need(set(mp)==set(range(1,len(paths)+1)) and set(mp.values())==set(paths),'SIP_MAP');prompt=p1.render_p1_sparse_prompt(case=case,mapping=mapping)
 return {'model':v6.MODEL,'messages':[{'role':'user','content':prompt}],'temperature':0,'max_tokens':16384,'stream':False,'response_format':{'type':'json_schema','json_schema':{'name':'real_commit_p1_common','strict':True,'schema':p1.p1_common_schema(len(paths))}},'provider':{'order':[v6.ROUTE],'allow_fallbacks':False,'require_parameters':True}},mp

def history(hist,repo,parent,paths,expected):
 need(r.git(repo,'rev-parse','--is-shallow-repository').strip()==b'false' and not r.git(repo,'remote').strip(),'HISTORY_REPO_CONTRACT');shas=r.git(repo,'rev-list',parent).decode().splitlines();need(len(shas)==len(set(shas))==expected,'ANCESTOR_COUNT')
 raw=r.git(repo,'log',parent,'--name-status',hist._FORMAT);records=hist._parse_log(raw.decode('utf8',errors='replace'));need(set(records)==set(shas),'ANCESTRY_INDEX_MISMATCH')
 th=hist.TaskHistory.__new__(hist.TaskHistory);th.repo='django';th.parent=parent;th._universe=frozenset(paths);th.commits={k:v for k,v in records.items() if set(v.paths)&th._universe};counts=collections.Counter(p for v in th.commits.values() for p in set(v.paths)&th._universe);th.history_change_count={p:counts[p] for p in paths};return th

def task_signals(task,repo,inv,query,q,mat,idx,mods,dense,agg,expected,out):
 import numpy as np
 start=time.monotonic();paths=sorted(inv['files']);files=inv['files'];file_blobs={p:files[p]['blob_sha256'] for p in paths};blobtexts={};uni=[]
 for p,raw in r.blobs(repo,paths):
  h=r.sha(raw);need(h==file_blobs[p],'BLOB_DRIFT');blobtexts[h]=raw.decode('utf8');ks=files[p]['units'];uni.append({'path':p,'sha256':h,'bytes':str(len(raw)),'n_code_units':str(len(ks)),'n_unique_units':str(len(set(ks)))})
 plan=dense.build_plan(blobtexts);need(set(plan)==set(blobtexts) and all(set(plan[file_blobs[p]])==set(files[p]['units']) for p in paths),'DENSE_PLAN_DRIFT');keys={k for ks in plan.values() for k in ks};need(keys<=set(idx),'DENSE_MISSING_KEYS')
 # Same original full-universe ranker and aggregation as V5. Per-task matrix avoids indexing unrelated keys.
 sk=sorted(keys);si={k:i for i,k in enumerate(sk)};m=mat[[idx[k] for k in sk]];ranks=dense.rank_files_full_universe(q,m,si,file_blobs,plan,paths);qn=dense._l2(q);rows=[]
 for p in paths:
  ks=plan[file_blobs[p]];scores=m[[si[k] for k in ks]]@qn if ks else [];val=agg.aggregate_file_score([(k,float(v)) for k,v in zip(ks,scores,strict=True)]) if ks else None
  need(val is None if not ks else isinstance(val,(int,float)) and math.isfinite(val),'DENSE_VALUE');rows.append({'path':p,'dense_rank':int(ranks[p]),'dense_file_score':val,'units':len(ks)})
 rows.sort(key=lambda x:x['dense_rank']);need([v['dense_rank'] for v in rows]==list(range(1,len(paths)+1)),'DENSE_RANK_COVERAGE');del m
 th=history(mods['history'],repo,task['base_commit'],paths,expected);records=[{'sha':x.sha,'subject':x.subject,'body':x.body,'paths':list(x.paths)} for _,x in sorted(th.commits.items())];raw=mods['episodic'].episode_signals(records,query);ep={p:v for p,v in raw.items() if p in th._universe};co=mods['cochange'].cochange_top1_map(th,rows[0]['path']);need(set(co)<=set(paths),'COCHANGE_PATHS')
 req,mp=sip(mods['p1_evaluation'],task,paths,uni,query)
 out.mkdir(exist_ok=False);payload={'DENSE_RANKS.json':rows,'PRIVATE_PARENT_HISTORY.json':records,'FILE_HISTORY_COUNTS.json':th.history_change_count,'EPISODIC_SIGNALS.json':ep,'COCHANGE_TOP1.json':co,'SIP_REQUEST.json':req,'CANDIDATE_MAP.json':mp,'CANDIDATE_UNIVERSE.json':uni}
 for n,x in payload.items():r.put(out/n,x)
 return {'instance_id':task['instance_id'],'parent':task['base_commit'],'files':len(paths),'unique_code_units':len(keys),'ancestor_count':expected,'production_changing_commits':len(records),'episode_files':len(ep),'cochange_top1_files':len(co),'dense_top1':rows[0]['path'],'sip_prompt_bytes':len(req['messages'][0]['content'].encode()),'wall_seconds':time.monotonic()-start,'files_sha256':{n:r.hf(out/n) for n in payload}}

def run(wp,download):
 report={'status':'STOP_REVIEW','admission':'DEVELOPMENT_ONLY','confirmatory':False,'billing_complete':False,'new_embedding_posts':0,'new_model_posts':0,'repair_e2e':'NOT_RUN','gold_read':False,'tasks':[],'graph_mode':'OFF_EXPLICIT_DEVELOPMENT_TRANSFER','cochange_sparse':'PENDING_SIP'};start=time.monotonic();out=wp/'audit_results'/H.name/uuid.uuid4().hex[:12];report['local_artifacts']=str(out)
 try:
  need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT_OFFLINE');r.sanitize_git();os.environ.update(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_ALLOW_PROTOCOL='file');base=wp/fin.prior.old.BASE;need(not (base/'SESSION.lock').exists(),'EMBEDDING_SESSION_ACTIVE')
  with patch.object(socket.socket,'connect',no_net),patch.object(socket.socket,'connect_ex',no_net),patch.object(socket,'create_connection',no_net):
   specs,mapping=final_inputs(base);plan,texts,queries=r.inputs(wp);del texts
   src=wp/'active'/'d7-r4-integration'/'src';mods=v6.source_modules(src);extra={}
   for n,h in EXTRA.items():
    p=src/(n.replace('.','/')+'.py');need(r.hf(p)==h,'DENSE_SOURCE_DRIFT');m=importlib.import_module(n);need(Path(m.__file__).resolve()==p.resolve(),'DENSE_IMPORT_DRIFT');extra[n]=m
   v6.load_model(H/'deployment_artifact.json');p1=mods['p1_evaluation'];anchor_req,anchor_map=v6.make_request(p1,sorted(x['path'] for x in csv.DictReader((H/'EXACT_CANDIDATE_UNIVERSE.csv').open(encoding='utf8'))),list(csv.DictReader((H/'EXACT_CANDIDATE_UNIVERSE.csv').open(encoding='utf8'))));need(r.sha(v6.dump(anchor_req))=='7c314fe7a0bdb6cc9bf91f6b4f7c08b4795ccda37c6c2902f89f1e4d675e76df','ANCHOR_SIP_DRIFT')
   mat,idx,q=matrix(plan,base,specs,mapping);print('VERIFIED_MATRIX=18737 CODE + 10 QUERY',flush=True);v17=r.receipt('V17_SAFE.zip','26b344f7418ca39f4cb85a17d228d31f354e927c4221a6fdf7e205c03ab38d4b');anc={t['instance_id']:t['parent']['verified']['ancestor_count'] for t in v17['tasks']};out.mkdir(parents=True,exist_ok=False)
   for t in r.load(H/'ROSTER.json')['tasks']:
    i=t['instance_id'];print('OFFLINE_SIGNALS='+i,flush=True);repo=wp/'audit_results'/r.V17/'parents'/i/'repo';rec=task_signals(t,repo,plan['maps'][i],queries[i],q[i],mat,idx,mods,extra['benchmark.issue_grounded.dense'],extra['benchmark.signal.swrank_adapter'],anc[i],out/i);report['tasks'].append(rec);print('TASK_READY='+i,flush=True)
   need(len(report['tasks'])==10,'TASK_COUNT');report.update(status='OFFLINE_SIGNALS_COMPLETE_SIP_SEALED_DEVELOPMENT_ONLY',embedding_ledger_sha256=LEDGER,accepted_mapping_sha256=MAPPING,sip_requests_sealed=10,known_embedding_cost_usd='0.04154247',known_embedding_prompt_tokens=4154247,source_pins={**v6.PINS,**EXTRA});r.put(out/'OFFLINE_SEAL.json',report);report['offline_seal_sha256']=r.hf(out/'OFFLINE_SEAL.json')
 except Exception as e:
  report['stop']=str(e) if str(e).startswith('STOP_') and len(str(e))<200 else type(e).__name__
 finally:
  report['wall_seconds']=time.monotonic()-start;r.NAME=H.name;r.report_zip(argparse.Namespace(download=download),report)
 return 0 if report['status'].startswith('OFFLINE_SIGNALS_COMPLETE') else 23
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=Path,required=True);p.add_argument('--download',type=Path,required=True);a=p.parse_args();sys.exit(run(a.wp2,a.download))
