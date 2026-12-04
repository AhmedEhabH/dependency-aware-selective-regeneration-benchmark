"""V52.2: repeat original strict inspection and original admission, with private diagnostics."""
import argparse, hashlib, importlib, json, os, re, sys, time, uuid
from pathlib import Path as P
H=P(__file__).resolve().parent
MAN52='3b6ccd02e49aa1182fe80e452a8f3e153ac6ad3613aacde6436cdbf906b94e89'
DIAG='c786123b7eea2a41cae1d88bf7c9b5f8fad611d365a796e940120292c76f2f6e'
def need(ok,reason):
 if not ok:raise RuntimeError('STOP_'+reason)
def hf(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load_original(k):
 m=k/'SHA256SUMS.txt';need(hf(m)==MAN52,'V52_MANIFEST');seen=set()
 for line in m.read_text().splitlines():
  a=re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9_.-]+)',line);need(a is not None and a[2] not in seen and hf(k/a[2])==a[1],'V52_FILE');seen.add(a[2])
 need(seen=={'PROTOCOL.md','V51_SUMMARY.json','VALIDATION.txt','admit52.py','test52.py'},'V52_MANIFEST_MEMBERS')
 sys.path.insert(0,str(k));a=importlib.import_module('admit52');need(P(a.__file__).resolve()==(k/'admit52.py').resolve(),'V52_IMPORT');return a

def diagnostic(p,rows):
 need(hf(p)==DIAG,'DIAGNOSTIC_HASH');d=json.loads(p.read_bytes());need(len(d['details'])==len(rows)==20,'DIAGNOSTIC_COUNT')
 s=d['summary'];need(s['classification']=={'EXACT_V52_IMAGE_MATCH':20} and all(s[k]==20 for k in ('cases','pinned_ids_verified','tags_verified','original_digests_verified')) and all(s[k]==0 for k in ('new_image_pulls','new_behavioral_runs','new_model_posts')),'DIAGNOSTIC_SUMMARY')
 for j,(x,t) in enumerate(zip(d['details'],rows),1):
  e=t['image'];need(x['ordinal']==j and x['expected']==e and x['status']=='EXACT_V52_IMAGE_MATCH' and not x['added_digests'] and not x['missing_digests'],'DIAGNOSTIC_JOIN')
  need(bool(e['digests']) and len(x['by_digest'])==len(e['digests']),'DIAGNOSTIC_DIGEST_COUNT')
  for y in [x['by_id'],x['by_tag'],*x['by_digest']]:
   need(y['exit']==0 and y['id']==e['id'] and y['os']=='linux' and y['architecture']=='amd64' and sorted(y['digests'])==e['digests'] and e['tag'] in y['tags'] and bool(y['layers']) and y['layers']==x['by_id']['layers'],'DIAGNOSTIC_IDENTITY')
 return s

def preflight(v,rows):
 for j,x in enumerate(rows,1):
  e=x['image']
  for ref in [e['id'],e['tag'],*e['digests']]:
   got=v.inspect(ref,e['tag']);need(got==e,'STRICT_IMAGE_MATCH_ORDINAL_'+str(j))
  print(f'ORIGINAL_INSPECT_VERIFIED={j}/20',flush=True)

def main(args):
 start=time.perf_counter();need(not os.environ.get('OPENROUTER_API_KEY'),'API_KEY_PRESENT')
 a=load_original(args.wp2/'kits'/'T11_V52_RQ3_PROTOCOL_FREEZE');r=a.load(args.v51,a.PIN51);s=a.load(args.v502,a.PIN502);a.check(r,s);diagnostic(args.diagnostic,r['tasks']);v=a.dep(args.wp2)
 out=args.wp2/'audit_results'/'T11_V52_RQ3_PROTOCOL_FREEZE'/v.RID;need(not out.exists(),'OUTPUT_EXISTS_REVIEW')
 private=args.wp2/'audit_results'/'T11_V52_2_ADMISSION_RESUME'/uuid.uuid4().hex[:12];private.mkdir(parents=True,exist_ok=False);log=private/'INSPECT_LOCAL.jsonl';original=v.cmd
 def observed(args,*p,**kw):
  q=original(args,*p,**kw)
  if list(args[:5])==v.D+['image','inspect']:
   with log.open('a',encoding='utf8') as f:
    f.write(json.dumps({'ref':str(args[-1]),'exit':q.returncode,'stderr':q.stderr.decode('utf8','replace'),'stdout':q.stdout.decode('utf8','replace')},ensure_ascii=True)+'\n')
  return q
 v.cmd=observed
 try:
  preflight(v,r['tasks']);print('STRICT_ORIGINAL_INSPECT=20/20; START_ORIGINAL_V52',flush=True)
  # Original main performs all local evidence checks and its own strict image guard, then asks for researcher approval.
  a.main(args)
  receipt=v.read(out/'ADMISSION.json');need(receipt['status']=='V52_EXPLORATORY_DESIGN_FROZEN_NOT_DISPATCH_AUTHORIZED' and receipt['qualified']==19 and receipt['excluded']==1 and not receipt['dispatch_authorized'] and receipt['authorization']==a.AUTH and receipt['protocol_sha256']==hf(P(a.__file__).parent/'PROTOCOL.md'),'ADMISSION_RECEIPT')
  need(receipt['public_input_roster_sha256']==hf(out/'PUBLIC_INPUT_ROSTER_LOCAL.json'),'ADMISSION_ROSTER')
  summary={'status':'V52_ORIGINAL_STRICT_ADMISSION_COMPLETE','previous_stop':'STOP_IMAGE_DRIFT','historical_cause':'UNDETERMINED','diagnostic_sha256':DIAG,'source_v51_sha256':a.PIN51,'source_v502_sha256':a.PIN502,'original_v52_manifest_sha256':MAN52,'original_v52_code_sha256':hf(P(a.__file__)),'original_protocol_sha256':receipt['protocol_sha256'],'admission_receipt_sha256':hf(out/'ADMISSION.json'),'private_inspect_log_sha256':hf(log),'original_inspect_preflight_verified':20,'original_admission_checkpoint_and_image_checks_completed':20,'qualified':19,'excluded':1,'replacements':0,'new_model_posts':0,'new_behavioral_runs':0,'new_image_pulls':0,'dispatch_authorized':False,'confirmatory':False,'wall_seconds':time.perf_counter()-start}
  v.put(out/'V522_PUBLIC_SUMMARY.json',summary);print('STATUS=V52_ORIGINAL_STRICT_ADMISSION_COMPLETE');print('PUBLIC_SUMMARY_SHA256='+hf(out/'V522_PUBLIC_SUMMARY.json'))
 finally:
  v.cmd=original;print('PRIVATE_INSPECT_LOG='+str(log),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for k in ('wp2','v51','v502','diagnostic'):p.add_argument('--'+k,type=P,required=True)
 main(p.parse_args())
