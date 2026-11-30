"""V8: read-only evidence recovery, optional digest-pinned Docker pull. No model requests."""
import argparse, hashlib, json, os, re, subprocess, sys, uuid, zipfile, time
from pathlib import Path
TASK='django__django-13658'
IMAGE='swebench/sweb.eval.x86_64.django_1776_django-13658:latest'
NAME='T11_DJ13658_E2E_ENGINE_RECOVERY_V9_20261124'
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
 if args and args[0]=='docker':args=('docker','--context','desktop-linux',*args[1:])
 try:
  p=subprocess.run(args,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout)
  return p.returncode,p.stdout.strip()
 except subprocess.TimeoutExpired:return 124,''
 except OSError:return 127,''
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
 # Prioritize the lane-specific roots, never consume a global budget in active snapshots.
 roots=[]
 for n in ('swe_lane_work','swe_lane_work_private','track11_swe_lane','track11_swe_lane;V'):
  p=wp2/n
  if p.is_dir() and not p.is_symlink():roots.append(p)
 for p in sorted(wp2.iterdir()):
  if p.is_dir() and not p.is_symlink() and re.search(r'swe|lane|harness',p.name,re.I) and p not in roots:roots.append(p)
 found=[]; archives=[]; stats=[]; top=[]
 for root in roots:
  examined=0; clipped=False
  top.append({'root':root.name,'code_entries':[p.name for p in sorted(root.iterdir()) if not p.is_symlink() and (p.name.lower() not in DENY) and (p.is_dir() or p.suffix.lower() in ('.py','.ps1','.sh','.zip','.toml'))][:100]})
  for base,dirs,files in os.walk(root,followlinks=False):
   p=Path(base); depth=len(p.relative_to(root).parts)
   dirs[:]=sorted(d for d in dirs if d.lower() not in DENY and not re.search(r'gold|oracle|secret|credential|token|response|patch',d,re.I) and not (p/d).is_symlink() and not getattr((p/d),'is_junction',lambda:False)() and depth<7)
   for n in sorted(files):
    f=p/n
    if f.is_symlink() or f.suffix.lower() not in ('.py','.ps1','.sh','.zip'):continue
    if re.search(r'gold|oracle|secret|credential|response|patch',n,re.I):continue
    if examined>=10000:clipped=True;break
    examined+=1
    if f.suffix.lower()=='.zip':
     if not re.search(r'swe|lane|harness|runner|eval',n,re.I):continue
     try:
      with zipfile.ZipFile(f) as z:
       members=[m for m in z.namelist() if m.lower().endswith(('.py','.ps1','.sh')) and not re.search(r'gold|oracle|secret|credential|response|patch|(?:^|/)tests/',m,re.I)][:50]
       if members:archives.append({'path':str(f.relative_to(wp2)),'members':members})
     except (OSError,zipfile.BadZipFile):pass
     continue
    try:
     if f.stat().st_size>750000:continue
     data=f.read_bytes()
    except OSError:continue
    low=data.lower(); hits=[x.decode() for x in (b'c-bm25',b'c-gold',b'swe_lane_work',b'swebench',b'run_evaluation',b'git apply',b'openrouter',b'fail_to_pass',b'pass_to_pass') if x in low]
    strong=('c-bm25' in hits and ('c-gold' in hits or 'swe_lane_work' in hits)) or ('swebench' in hits and ('run_evaluation' in hits or 'fail_to_pass' in hits or 'pass_to_pass' in hits))
    if not strong and not (len(hits)>=2 and re.search(r'run|eval|harness|lane|swe|generat',n,re.I)):continue
    found.append({'path':str(f.relative_to(wp2)),'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'markers':hits,'strong_match':strong,'secret_pattern_detected':bool(SECRET.search(data))})
   if clipped:break
  stats.append({'root':root.name,'examined_code_or_archive_files':examined,'clipped':clipped})
 found.sort(key=lambda x:(not x['strong_match'],-len(x['markers']),x['path']))
 return {'roots':[r.name for r in roots],'root_stats':stats,'root_entries':top,'examined':sum(x['examined_code_or_archive_files'] for x in stats),'clipped':any(x['clipped'] for x in stats),'source_candidates':found[:120],'archive_candidates':archives[:50]}
def ensure_engine(start):
 rc,ver=cmd('docker','info','--format','{{.ServerVersion}}',timeout=12)
 if rc==0:return True,ver,False
 started=False
 if start and os.name=='nt':
  exe=Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'Docker'/'Docker'/'Docker Desktop.exe'
  if exe.is_file():
   try:
    subprocess.Popen([str(exe)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);started=True
   except OSError:pass
  if started:
   deadline=time.monotonic()+120
   while time.monotonic()<deadline:
    time.sleep(4)
    rc,ver=cmd('docker','info','--format','{{.ServerVersion}}',timeout=10)
    if rc==0:return True,ver,started
 return False,None,started
def run(wp2,pull,start=False):
 lane=wp2/'swe_lane_work'; r={'task':TASK,'new_model_posts':0,'embedding_posts':0,'repair_e2e':'NOT_RUN','gold_scope_read':False,'gold_patch_read':False,'status':'RECOVERY_REVIEW_PENDING'}
 for n,h in PINS.items():require(sha(lane/n)==h,'STOP_LEGACY_RECEIPT_DRIFT_'+n)
 r['legacy_receipts_verified']=True
 j=json.loads((lane/'EVAL_IMAGES_RECEIPT.json').read_text(encoding='utf-8-sig')); ids,digs=receipt_identity(j);r['recorded_image_ids']=ids;r['recorded_repo_digests']=digs
 r['docker_context']='desktop-linux'
 ready,version,started=ensure_engine(start);rc=0 if ready else 1
 r['docker_engine_ready']=ready;r['docker_server_version']=version;r['docker_desktop_launch_requested']=started
 r['tag_inspect']=inspect(IMAGE) if rc==0 else None
 match=None
 if rc==0:
  for ref in ids+digs:
   meta=inspect(ref)
   if meta and meta['os']=='linux' and meta['architecture']=='amd64' and ((len(ids)==1 and meta['id']==ids[0]) or (not ids and len(digs)==1 and digs[0].removeprefix('docker.io/') in [x.removeprefix('docker.io/') for x in meta['repo_digests']])):match=meta;break
 if not match and pull and rc==0 and len(digs)==1 and len(ids)<=1:
  print('Pulling historical digest only:',digs[0],flush=True)
  try:
   rc=subprocess.run(['docker','--context','desktop-linux','pull','--platform','linux/amd64',digs[0]],timeout=3600).returncode
  except subprocess.TimeoutExpired:rc=124
  except OSError:rc=127
  r['pull_exit']=rc
  if rc==0:
   meta=inspect(digs[0]);
   if meta and meta['os']=='linux' and meta['architecture']=='amd64' and (not ids or meta['id']==ids[0]) and digs[0].removeprefix('docker.io/') in [x.removeprefix('docker.io/') for x in meta['repo_digests']]:match=meta
 r['verified_historical_image']=match;r['image_status']='HISTORICAL_IDENTITY_MATCH' if match else 'STOP_HISTORICAL_IMAGE_NOT_VERIFIED'
 r['harness_discovery']=scan(wp2)
 r['harness_status']='CANDIDATES_REVIEW_REQUIRED' if r['harness_discovery']['source_candidates'] or r['harness_discovery']['archive_candidates'] else 'STOP_HARNESS_SOURCE_NOT_LOCATED'
 return r
def main():
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=Path,required=True);p.add_argument('--download',type=Path,required=True);p.add_argument('--pull-pinned',action='store_true');p.add_argument('--start-desktop',action='store_true');a=p.parse_args()
 require(not os.environ.get('OPENROUTER_API_KEY'),'STOP_KEY_PRESENT');s=uuid.uuid4().hex[:12]
 try:r=run(a.wp2,a.pull_pinned,a.start_desktop)
 except Exception as e:r={'task':TASK,'status':'STOP_RECOVERY','error_type':type(e).__name__,'safe_stop':str(e) if str(e).startswith('STOP_') else 'STOP_REDACTED','new_model_posts':0,'repair_e2e':'NOT_RUN'}
 dest=a.download/f'{NAME}_SAFE_RESULT_{s}.zip'
 with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('RECOVERY_REPORT.json',json.dumps(r,indent=2,ensure_ascii=False)+'\n')
 print('SAFE_RESULT='+str(dest)+' SHA256='+sha(dest));print(json.dumps({k:v for k,v in r.items() if k!='harness_discovery'},indent=2));print('HARNESS_CANDIDATES='+str(len(r.get('harness_discovery',{}).get('source_candidates',[]))));print('NEW_PAID_POSTS=0; REPAIR_E2E=NOT_RUN')
 return 0 if r['status']=='RECOVERY_REVIEW_PENDING' else 29
if __name__=='__main__':sys.exit(main())
