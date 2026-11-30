"""V8: read-only evidence recovery, optional digest-pinned Docker pull. No model requests."""
import argparse, hashlib, json, os, re, subprocess, sys, uuid, zipfile
from pathlib import Path
TASK='django__django-13658'
IMAGE='swebench/sweb.eval.x86_64.django_1776_django-13658:latest'
NAME='T11_DJ13658_E2E_RECOVERY_V8_20261124'
PINS={'EVAL_IMAGES_RECEIPT.json':'ba3cb23c5a0f7fceb6dd76ed4f0491c68363d115bc29f42d0c4560fe7fa47235','LANE_MANIFEST.json':'9a24200e5f9be41a4a31fc2d46b6415c9c1f04c8679e66a014630c74ba7df650','REQUEST_HASHES.json':'0fb6780545cf5ecefd38d86cc8f74f20cc989822788f0162d9f4f4c6120728cf'}
DID=re.compile(r'^sha256:[0-9a-f]{64}$')
DIG=re.compile(r'^(?:docker\.io/)?swebench/sweb\.eval\.x86_64\.django_1776_django-13658@sha256:[0-9a-f]{64}$')
SECRET=re.compile(rb'sk-(?:or-v1-|ant-)?[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9_]{20,}|AKIA[A-Z0-9]{16}|-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def require(ok,why):
 if not ok:raise RuntimeError(why)
def cmd(*args, timeout=60):
 p=subprocess.run(args,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout)
 return p.returncode,p.stdout.strip()
def values(obj):
 if isinstance(obj,dict):
  for v in obj.values():yield from values(v)
 elif isinstance(obj,list):
  for v in obj:yield from values(v)
 elif isinstance(obj,str):yield obj
def records(obj):
 # Find the smallest task-specific receipt objects, including task-keyed maps.
 if isinstance(obj,dict):
  for k,v in obj.items():
   if k in (TASK,IMAGE) and isinstance(v,(dict,list,str)):yield v
   elif isinstance(v,(dict,list)):yield from records(v)
  scalars=[v for v in obj.values() if isinstance(v,str)]
  if any(v in (TASK,IMAGE) or v==IMAGE.removesuffix(':latest') for v in scalars):yield obj
 elif isinstance(obj,list):
  for v in obj:yield from records(v)
def receipt_identity(j):
 ids=set(); digs=set()
 for r in records(j):
  for v in values(r):
   if DID.fullmatch(v):ids.add(v)
   if DIG.fullmatch(v):digs.add(v)
 return sorted(ids),sorted(digs)
def inspect(ref):
 rc,s=cmd('docker','image','inspect',ref)
 if rc:return None
 j=json.loads(s)[0]; i=j.get('Id','')
 return {'id':i,'repo_digests':j.get('RepoDigests') or [],'repo_tags':j.get('RepoTags') or [],'os':j.get('Os'),'architecture':j.get('Architecture')} if DID.fullmatch(i) else None
DENY={'tasks','data','datasets','gold','oracle','logs','results','runs','live','predictions','artifacts','outputs','__pycache__','.git','.venv','venv','node_modules','site-packages','tests','repos','repositories','audit_results','private','raw','cache','embeddings'}
def scan(wp2):
 # Broader than V7 but bounded, excludes task/evidence trees; never execute discovered code.
 roots=[wp2/'swe_lane_work']
 for p in wp2.iterdir():
  if p.is_dir() and (re.search(r'swe|lane|harness',p.name,re.I) or p.name in ('kits','active','handoffs','scripts','tools')) and p not in roots:roots.append(p)
 found=[]; archives=[]; examined=0; clipped=False
 for root in roots:
  if not root.is_dir() or root.is_symlink():continue
  for base,dirs,files in os.walk(root,followlinks=False):
   p=Path(base); depth=len(p.relative_to(root).parts)
   dirs[:]=sorted(d for d in dirs if d.lower() not in DENY and not (p/d).is_symlink() and depth<5)
   for name in sorted(files):
    f=p/name
    if f.is_symlink():continue
    if examined>=18000:clipped=True;break
    examined+=1
    if f.suffix.lower()=='.zip' and re.search(r'swe|lane|harness',name,re.I):
     try:
      with zipfile.ZipFile(f) as z:
       members=[n for n in z.namelist() if re.search(r'(swe|lane|harness|eval|repair|runner|parser)',n,re.I) and n.lower().endswith(('.py','.ps1','.sh'))][:50]
      if members:archives.append({'path':str(f.relative_to(wp2)),'members':members})
     except (OSError,zipfile.BadZipFile):pass
    if f.suffix.lower() not in ('.py','.ps1','.sh') or f.stat().st_size>750000:continue
    try:b=f.read_bytes()
    except OSError:continue
    l=b.lower(); hits=[x.decode() for x in (b'c-bm25',b'c-gold',b'swe_lane_work',b'swebench',b'run_evaluation',b'git apply',b'openrouter') if x in l]
    if not (len(hits)>=2 and any(x in hits for x in ('c-bm25','c-gold','swe_lane_work','swebench','run_evaluation'))):continue
    # Report only path/hash/keywords. Never copy source or request/test content in this gate.
    found.append({'path':str(f.relative_to(wp2)),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'markers':hits,'secret_pattern_detected':bool(SECRET.search(b))})
   if clipped:break
  if clipped:break
 found.sort(key=lambda x:(-len(x['markers']),x['path']))
 return {'roots':[str(x.relative_to(wp2)) for x in roots],'examined':examined,'clipped':clipped,'source_candidates':found[:150],'archive_candidates':archives[:50]}
def run(wp2,pull):
 lane=wp2/'swe_lane_work'; r={'task':TASK,'new_model_posts':0,'embedding_posts':0,'repair_e2e':'NOT_RUN','gold_scope_read':False,'gold_patch_read':False,'status':'RECOVERY_REVIEW_PENDING'}
 for n,h in PINS.items():require(sha(lane/n)==h,'STOP_LEGACY_RECEIPT_DRIFT_'+n)
 r['legacy_receipts_verified']=True
 j=json.loads((lane/'EVAL_IMAGES_RECEIPT.json').read_text(encoding='utf-8-sig')); ids,digs=receipt_identity(j);r['recorded_image_ids']=ids;r['recorded_repo_digests']=digs
 rc,ctx=cmd('docker','context','show');r['docker_context']=ctx if rc==0 else None
 rc,_=cmd('docker','info','--format','{{.ServerVersion}}');r['docker_engine_ready']=rc==0
 r['tag_inspect']=inspect(IMAGE) if rc==0 else None
 match=None
 if rc==0:
  for ref in ids+digs:
   meta=inspect(ref)
   if meta and meta['os']=='linux' and meta['architecture']=='amd64' and ((len(ids)==1 and meta['id']==ids[0]) or (not ids and len(digs)==1 and digs[0].removeprefix('docker.io/') in [x.removeprefix('docker.io/') for x in meta['repo_digests']])):match=meta;break
 if not match and pull and rc==0 and len(digs)==1 and len(ids)<=1:
  print('Pulling historical digest only:',digs[0],flush=True)
  rc,_=cmd('docker','pull','--platform','linux/amd64',digs[0],timeout=1800);r['pull_exit']=rc
  if rc==0:
   meta=inspect(digs[0]);
   if meta and meta['os']=='linux' and meta['architecture']=='amd64' and (not ids or meta['id']==ids[0]) and digs[0].removeprefix('docker.io/') in [x.removeprefix('docker.io/') for x in meta['repo_digests']]:match=meta
 r['verified_historical_image']=match;r['image_status']='HISTORICAL_IDENTITY_MATCH' if match else 'STOP_HISTORICAL_IMAGE_NOT_VERIFIED'
 r['harness_discovery']=scan(wp2)
 r['harness_status']='CANDIDATES_REVIEW_REQUIRED' if r['harness_discovery']['source_candidates'] or r['harness_discovery']['archive_candidates'] else 'STOP_HARNESS_SOURCE_NOT_LOCATED'
 return r
def main():
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=Path,required=True);p.add_argument('--download',type=Path,required=True);p.add_argument('--pull-pinned',action='store_true');a=p.parse_args()
 require(not os.environ.get('OPENROUTER_API_KEY'),'STOP_KEY_PRESENT');s=uuid.uuid4().hex[:12]
 try:r=run(a.wp2,a.pull_pinned)
 except Exception as e:r={'task':TASK,'status':'STOP_RECOVERY','error_type':type(e).__name__,'safe_stop':str(e) if str(e).startswith('STOP_') else 'STOP_REDACTED','new_model_posts':0,'repair_e2e':'NOT_RUN'}
 dest=a.download/f'{NAME}_SAFE_RESULT_{s}.zip'
 with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('RECOVERY_REPORT.json',json.dumps(r,indent=2,ensure_ascii=False)+'\n')
 print('SAFE_RESULT='+str(dest)+' SHA256='+sha(dest));print(json.dumps({k:v for k,v in r.items() if k!='harness_discovery'},indent=2));print('HARNESS_CANDIDATES='+str(len(r.get('harness_discovery',{}).get('source_candidates',[]))));print('NEW_PAID_POSTS=0; REPAIR_E2E=NOT_RUN')
 return 0 if r['status']=='RECOVERY_REVIEW_PENDING' else 29
if __name__=='__main__':sys.exit(main())
