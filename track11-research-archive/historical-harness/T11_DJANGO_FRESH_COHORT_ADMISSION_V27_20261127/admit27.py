"""Offline identity-only exposure inventory; no assignments, model or evaluator calls."""
import argparse, collections, hashlib, json, os, pathlib, re, stat, sys, time, uuid, zipfile
P = pathlib.Path
HERE = P(__file__).resolve().parent
NAME = 'T11_DJANGO_FRESH_COHORT_ADMISSION_V27_20261127'
ROSTER_SHA = 'bc00280528b2e54a6e2276058ac83ca32c689ae4d88858cb2eabdb0a5f231a7c'
REV = 'c104f840cc67f8b6eec6f759ebc8b2693d585d4a'
SEED = '20261124-T11-DJANGO-REPLICATION-V16'
N = 20
PINS = {
 'V16_SAFE.zip':'e901fa47046f4c197f92d0bd65bfa0482eff7b77196729cac25b1c294496690b',
 'V24_1_SAFE.zip':'c7533172b8b03d0ccfe90279ef6796bec9d0ebd841e05013930a330676b6dc21',
 'V25_1_SAFE.zip':'7be6bf2a749189848941bbc6b5041ac8c123fd1ce5cdc059ed1cc37060ad954e',
 'V26_SAFE.zip':'317556803d67024e135de2c6f7acd32de458927367cd82656004c092f7b2c9a4',
}
# Exact bytes previously verified as identity-only catalogs, not outcomes.
CATALOGS = {ROSTER_SHA, 'ec5e4bd12b41b3d98941c50a230fd7604c3d15cda17f1d0eb3def6b31935ae36'}
ID = re.compile(rb'(?<![A-Za-z0-9_-])django__django-\d+(?!\d)')
HEX = re.compile(r'^[0-9a-f]{64}$')
SKIP_DIR = {'.git','.venv','venv','node_modules','__pycache__','site-packages','.cache','.mypy_cache','.pytest_cache'}
MAX_ENTRIES=500000; MAX_RECORD=8*1024**2; MAX_TOTAL=2*1024**3; MAX_ZIP=128*1024**2; MAX_MEMBERS=100000

def need(ok, tag):
 if not ok: raise RuntimeError('STOP_'+tag)
def sha(b): return hashlib.sha256(b).hexdigest()
def encode(x): return (json.dumps(x,indent=2,sort_keys=True,ensure_ascii=False)+'\n').encode('utf8')
def write(p,x):
 with p.open('xb') as f: f.write(encode(x))
def load(p): return json.loads(p.read_bytes())
def pinned():
 out={}
 for n,h in PINS.items():
  p=HERE/n; need(sha(p.read_bytes())==h,'PIN_'+n)
  with zipfile.ZipFile(p) as z:
   need(z.testzip() is None,'CRC_'+n); out[n]=json.loads(z.read('REPORT.json'))
   if n=='V16_SAFE.zip': out['roster_bytes']=z.read('ROSTER.json')
 need(sha(out['roster_bytes'])==ROSTER_SHA,'ROSTER_SHA')
 v=out['V26_SAFE.zip']; a=out['V24_1_SAFE.zip']; p=out['V25_1_SAFE.zip']
 need(v['status']=='SYMBOL_PREFLIGHT_COMPLETE_DEVELOPMENT_ONLY' and v['new_model_posts']==0 and v['distinct_augmented_vs_issue_cases']==0 and v['distinct_augmented_vs_direct_cases']==6 and v['unique_case_payloads_across_six_policies']==36 and v['assigned_failed_attempts']==13 and not v['dispatch_authorized'],'V26_RESULT')
 need(all(not x['distinct_augmented_vs_issue'] and x['new_policies'][0]['request_sha256']==x['new_policies'][1]['request_sha256'] for x in v['cases']),'V26_EQUIVALENCE')
 need(a['status']=='EVIDENCE_REPLAY_AND_REGRADE_COMPLETE_DEVELOPMENT_ONLY' and a['parser_replays_verified']==60 and a['repair_logs_regraded']==44 and a['control_logs_regraded']==20,'V24_AUDIT')
 need(p['status']=='RECOVERY_POLICY_SEALS_READY_DEVELOPMENT_ONLY' and p['unique_case_payloads']==31 and p['new_model_posts']==0,'V25_RESULT')
 return json.loads(out['roster_bytes']),out

def universe(r):
 need(r['revision']==REV and r['seed']==SEED and r['population']==500 and r['eligible_count']==227 and r['historical_anchor_verified'] and r['remote_revision_verified'],'CORPUS')
 es=r['eligible']; ts=r['tasks']; ids=[x['instance_id'] for x in es]
 need(len(ids)==len(set(ids))==227 and len(ts)==10,'DENOMINATOR')
 need(ids==sorted(ids,key=lambda i:(sha((SEED+'\n'+i).encode()),i)),'RANK_ORDER')
 need(ts==[dict(position=i+1,**x) for i,x in enumerate(es[:10])],'ROSTER_ORDER')
 need(not set(ids)&set(r['excluded_ids']),'HISTORICAL_EXCLUSION')
 for e in es:
  need(ID.fullmatch(e['instance_id'].encode()) and e['repo']=='django/django' and re.fullmatch('[0-9a-f]{40}',e['base_commit']) and HEX.fullmatch(e['issue_sha256']) and e['selection_rank_key']==sha((SEED+'\n'+e['instance_id']).encode()),'IDENTITY')
 old_hashes={x['issue_sha256'] for x in ts}
 duplicate=[e['instance_id'] for e in es[10:] if e['issue_sha256'] in old_hashes]
 return es[10:],duplicate

def reparse(p):
 s=p.lstat(); return stat.S_ISLNK(s.st_mode) or bool(getattr(s,'st_file_attributes',0)&0x400)
def record_name(n):
 n=P(n).name.lower(); ext=P(n).suffix.lower()
 return ext in {'.json','.jsonl','.csv','.md','.txt','.tsv'} and any(k in n for k in ('manifest','receipt','attempt','summary','report','result','ledger','roster','handoff','exposure','qualification','audit','seal')) and not any(k in n for k in ('raw_response','request','prompt','gold','patch','hidden','eval_rows','secret','credential','password','api_key'))
def hits(b,ids): return {m.decode('ascii') for m in ID.findall(b)}&ids

class Scan:
 def __init__(self,root,ids,max_entries=MAX_ENTRIES,max_total=MAX_TOTAL):
  self.root=root;self.ids=set(ids);self.max_entries=max_entries;self.max_total=max_total;self.count=collections.Counter();self.evidence=[];self.flagged=set();self.clipped=False
 def add(self,where,kind,found,digest=None):
  if not found:return
  self.flagged.update(found);self.evidence.append(dict(location=where,kind=kind,ids=sorted(found),sha256=digest))
 def take(self):
  if self.count['entries_seen']>=self.max_entries:self.clipped=True;return False
  self.count['entries_seen']+=1;return True
 def record(self,b,where,kind):
  self.count['records_read']+=1;self.count['metadata_bytes_read']+=len(b);h=sha(b)
  if h in CATALOGS:self.count['known_catalog_copies_ignored']+=1;return
  self.add(where,kind,hits(b,self.ids),h)
 def within(self,size):
  if size>MAX_RECORD:self.count['large_metadata_skipped']+=1;return False
  if self.count['metadata_bytes_read']+size>self.max_total:self.count['metadata_budget_skips']+=1;self.clipped=True;return False
  return True
 def zip(self,p,rel):
  if p.stat().st_size>MAX_ZIP:self.count['large_zip_skipped']+=1;return
  try:
   with zipfile.ZipFile(p) as z:
    self.count['zip_archives_opened']+=1;ls=z.infolist()
    if len(ls)>MAX_MEMBERS:self.count['large_zip_directory_skipped']+=1;return
    for m in ls:
     if not self.take():break
     where=rel+'!'+m.filename
     self.add(where,'ARCHIVE_MEMBER_NAME',hits(m.filename.encode('utf8','replace'),self.ids))
     if m.is_dir():continue
     if P(m.filename).suffix.lower() in {'.zip','.7z','.rar','.tar','.gz'}:self.count['nested_archive_not_opened']+=1;continue
     if not record_name(m.filename) or not self.within(m.file_size):continue
     try:
      with z.open(m) as f:b=f.read(MAX_RECORD+1)
      if len(b)!=m.file_size:self.count['record_read_errors']+=1;continue
      self.record(b,where,'ARCHIVE_METADATA_MENTION')
     except (OSError,ValueError,RuntimeError,NotImplementedError,zipfile.BadZipFile,EOFError):self.count['record_read_errors']+=1
  except (OSError,ValueError,RuntimeError,NotImplementedError,zipfile.BadZipFile,EOFError):self.count['archive_open_errors']+=1
 def run(self):
  def err(e):self.count['walk_errors']+=1
  for d,dirs,files in os.walk(self.root,topdown=True,followlinks=False,onerror=err):
   if self.clipped:break
   keep=[]
   for n in sorted(dirs):
    p=P(d,n)
    if not self.take():break
    if n.lower() in SKIP_DIR or n.startswith(NAME):self.count['excluded_directory_count']+=1;continue
    try:
     if reparse(p):self.count['reparse_skipped']+=1;continue
    except OSError:self.count['walk_errors']+=1;continue
    rel=p.relative_to(self.root).as_posix();self.add(rel,'DIRECTORY_NAME',hits(rel.encode('utf8','replace'),self.ids));keep.append(n)
   dirs[:]=keep
   for n in sorted(files):
    if self.clipped or not self.take():break
    p=P(d,n);rel=p.relative_to(self.root).as_posix()
    try:
     if reparse(p) or not p.is_file():self.count['reparse_skipped']+=1;continue
     self.add(rel,'FILE_NAME',hits(rel.encode('utf8','replace'),self.ids))
     ext=p.suffix.lower()
     if ext=='.zip':self.zip(p,rel)
     elif ext in {'.7z','.rar','.tar','.gz'}:self.count['other_archive_not_opened']+=1
     elif record_name(n) and self.within(p.stat().st_size):
      with p.open('rb') as f:b=f.read(MAX_RECORD+1)
      if len(b)>MAX_RECORD:self.count['large_metadata_skipped']+=1;continue
      self.record(b,rel,'METADATA_MENTION')
    except OSError:self.count['record_read_errors']+=1
  return self

def queue(pool,duplicate,flagged,n=N):
 # Exclude exact issue duplicates with earlier cohort and any unresolved identity evidence.
 # No outcomes, gold paths or test pass rates are used to rank or filter.
 blocked=set(duplicate)|set(flagged); available=[e for e in pool if e['instance_id'] not in blocked]
 return available[:n],available

def main():
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);a=p.parse_args();start=time.perf_counter();run=uuid.uuid4().hex[:12]
 root=a.wp2/'audit_results'/NAME/run;root.mkdir(parents=True,exist_ok=False)
 report=dict(status='STOP_REVIEW',admission='NOT_ADMITTED',confirmatory=False,dispatch_authorized=False,new_model_posts=0,new_sip_posts=0,new_embedding_posts=0,new_behavioral_test_runs=0,assigned_new_tasks=0,local_artifacts=str(root))
 try:
  r,prior=pinned();pool,dup=universe(r)
  local=a.wp2/'audit_results'/'T11_DJANGO_REPLICATION_V16_1_20261126';seal=load(local/'ROSTER_SEAL.json')
  need(seal['run_id']=='e547ed3a78f2' and seal['roster_sha256']==ROSTER_SHA and sha((local/seal['run_id']/'ROSTER.json').read_bytes())==ROSTER_SHA,'LOCAL_ROSTER_DRIFT')
  print('CANDIDATE_POOL=217; SCANNING LOCAL IDENTITY EVIDENCE',flush=True)
  s=Scan(a.wp2,{e['instance_id'] for e in pool}).run();q,available=queue(pool,dup,s.flagged)
  evidence=dict(records=s.evidence,flagged_ids=sorted(s.flagged),duplicate_issue_ids=dup,scan=dict(s.count),clipped=s.clipped)
  write(root/'PRIVATE_IDENTITY_EVIDENCE.json',evidence)
  # Queue is explicitly not a sealed assignment: human exposure and independent evaluator review precede admission.
  qobj=dict(status='PROVISIONAL_NOT_ASSIGNED',source_roster_sha256=ROSTER_SHA,revision=REV,selection_rule='continue original V16 hash order after first ten; withhold unresolved identity matches and exact previous issue duplicates; first 20 for feasibility review only',requested_queue_size=N,candidates=q)
  write(root/'PROVISIONAL_QUEUE.json',qobj)
  report.update(status='FRESH_COHORT_IDENTITY_REVIEW_REQUIRED',source_roster_sha256=ROSTER_SHA,corpus_revision=REV,prior_eligible=227,previous_development_tasks=10,remaining_candidate_pool=217,prior_exclusions=r['excluded_ids'],exact_old_issue_duplicates=dup,flagged_identity_count=len(s.flagged),flagged_ids=sorted(s.flagged),no_detected_match_count=len(available),provisional_queue_count=len(q),provisional_queue=q,provisional_queue_sha256=sha((root/'PROVISIONAL_QUEUE.json').read_bytes()),private_evidence_sha256=sha((root/'PRIVATE_IDENTITY_EVIDENCE.json').read_bytes()),scan=dict(s.count),scan_clipped=s.clipped,local_scope=str(a.wp2),outcome_screening=False,reference_or_hidden_test_payload_used_for_ranking=False,admission_blockers=['Owner review of cross-track mentions and unscanned sources','Independent evaluator/test review and parent RED/reference GREEN qualification','Freeze observable recovery trigger, comparator and budget before new outcomes','Public benchmark model-training contamination not established'],limitations=['Identity matches are conservative flags, not proven exposure; no-match is not clearance.','No raw prompt or hidden-test payload inspection; selected receipt/manifest/report metadata only. Only exact known identity catalogs ignored.','ZIP directory names and selected metadata inspected; no extraction or nested archives. Reparse/vendor paths, non-ZIP archives and oversized files omitted.','20 is an unapproved feasibility queue, not a powered confirmatory sample. No assignments or replacements made.'])
 except Exception as e:report['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
 report['wall_seconds']=time.perf_counter()-start;write(root/'REPORT.json',report)
 dest=a.download/f'{NAME}_SAFE_RESULT_{run}.zip'
 with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:z.write(root/'REPORT.json','REPORT.json')
 print(json.dumps(report,indent=2));print('SAFE_RESULT='+str(dest)+' SHA256='+sha(dest.read_bytes()));return 0 if report['status']=='FRESH_COHORT_IDENTITY_REVIEW_REQUIRED' else 23
if __name__=='__main__':sys.exit(main())
