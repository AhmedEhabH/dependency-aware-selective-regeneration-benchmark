"""Focused, bounded identity review. No assignments, network, model calls or outcome screening."""
import argparse, collections, hashlib, json, os, pathlib, re, socket, sys, time, uuid, zipfile
import admit27 as a
P=pathlib.Path
HERE=P(__file__).resolve().parent
NAME='T11_DJANGO_FRESH_COHORT_REVIEW_V28_20261127'
V27_SHA='7ddcb6121334aaa7dba6fea8c3f5cde7acfa3eb32b9566ca306c6b66d9a2d289'
REPORT_SHA='89cdd605f85271dd9a9f911eb6dcde65f88a8198b747fc7c04f2e2feac4118ad'
QUEUE_SHA='046fae8abab68a92ccfef9b35f1c2f1a304ae62e929242e7f50fb68b8a1fb0e1'
EVIDENCE_SHA='67c74aa52f4a3f94bb78cca98c97f3719b4302e5c999cc59a0880658fe16ef36'
MAX_ENTRIES=2_000_000; MAX_TOTAL=4*1024**3; MAX_RECORD=64*1024**2; MAX_ZIP=2*1024**3; MAX_MEMBERS=200_000
CATALOGS=a.CATALOGS|{REPORT_SHA,QUEUE_SHA,EVIDENCE_SHA}
ALIAS=re.compile(rb'(?<![A-Za-z0-9_-])(?:django__django-|django_1776_django-|django-)(\d+)(?![0-9])',re.I)

def deny(*args,**kwargs): raise RuntimeError('STOP_NETWORK_FORBIDDEN')
def pins():
 b=(HERE/'V27_SAFE.zip').read_bytes();a.need(a.sha(b)==V27_SHA,'V27_PIN')
 with zipfile.ZipFile(HERE/'V27_SAFE.zip') as z:
  a.need(z.namelist()==['REPORT.json'] and z.testzip() is None,'V27_ZIP'); raw=z.read('REPORT.json')
 a.need(a.sha(raw)==REPORT_SHA,'V27_REPORT_PIN');r=json.loads(raw)
 roster,_=a.pinned();pool,dup=a.universe(roster)
 a.need(r['status']=='FRESH_COHORT_IDENTITY_REVIEW_REQUIRED' and r['admission']=='NOT_ADMITTED' and not r['dispatch_authorized'] and not r['confirmatory'] and r['assigned_new_tasks']==0 and r['new_model_posts']==0 and r['new_embedding_posts']==0 and r['new_sip_posts']==0 and r['new_behavioral_test_runs']==0,'V27_STATE')
 a.need(r['scan_clipped'] and r['flagged_identity_count']==0 and r['exact_old_issue_duplicates']==dup==[] and r['provisional_queue']==pool[:20] and r['provisional_queue_sha256']==QUEUE_SHA and r['private_evidence_sha256']==EVIDENCE_SHA,'V27_QUEUE')
 return r

def local_pins(wp,r):
 p=wp/'audit_results'/a.NAME/'5436e3328aef'
 for n,h in [('REPORT.json',REPORT_SHA),('PROVISIONAL_QUEUE.json',QUEUE_SHA),('PRIVATE_IDENTITY_EVIDENCE.json',EVIDENCE_SHA)]:
  a.need(a.sha((p/n).read_bytes())==h,'LOCAL_'+n)
 q=a.load(p/'PROVISIONAL_QUEUE.json');a.need(q['status']=='PROVISIONAL_NOT_ASSIGNED' and q['candidates']==r['provisional_queue'],'LOCAL_QUEUE')
 return q

def ids_in(b,ids):
 return {'django__django-'+m.decode('ascii') for m in ALIAS.findall(b)}&ids

def metadata(n):
 # Include more metadata names than V27, not raw requests/responses or source/test payloads.
 return a.record_name(n) or (P(n).suffix.lower() in {'.json','.jsonl','.csv','.tsv','.txt','.md'} and any(k in P(n).name.lower() for k in ('task_index','task_list','tasks_index','run_index','index_tasks','metrics','spend','experiment','execution','candidate_ids','instance_ids','progress')) and not any(k in P(n).name.lower() for k in ('raw','request','prompt','gold','patch','hidden','secret','credential','password','api_key','eval_rows')))

class Review:
 def __init__(self,root,ids,exclude=(),max_entries=MAX_ENTRIES,max_total=MAX_TOTAL):
  self.root=root;self.ids=set(ids);self.exclude={p.resolve() for p in exclude};self.max_entries=max_entries;self.max_total=max_total;self.matches=[];self.gaps=[];self.partitions=[];self.count=collections.Counter();self.clipped=False
 def gap(self,path,reason):
  self.count[reason]+=1;self.gaps.append({'location':str(path),'reason':reason,'partition':self.part})
 def take(self,path):
  if self.count['entries_seen']>=self.max_entries:
   self.clipped=True;self.gap(path,'entry_budget_clipped');return False
  self.count['entries_seen']+=1;return True
 def hit(self,path,kind,b,digest=None):
  found=ids_in(b,self.ids)
  if found:self.matches.append({'location':str(path),'kind':kind,'ids':sorted(found),'sha256':digest})
 def record(self,b,path,kind):
  self.count['records_read']+=1;self.count['metadata_bytes_read']+=len(b);h=a.sha(b)
  if h in CATALOGS:self.count['known_catalog_copies_ignored']+=1;return
  self.hit(path,kind,b,h)
  # UTF-16 metadata is occasionally emitted by PowerShell.
  if b.startswith((b'\xff\xfe',b'\xfe\xff')):
   try:self.hit(path,kind+'_UTF16',b.decode('utf-16').encode('utf8'),h)
   except UnicodeError:self.gap(path,'utf16_decode_error')
 def within(self,n,path):
  if n>MAX_RECORD:self.gap(path,'oversize_metadata');return False
  if self.count['metadata_bytes_read']+n>self.max_total:self.gap(path,'metadata_budget_skipped');return False
  return True
 def archive(self,p,rel):
  if p.stat().st_size>MAX_ZIP:self.gap(rel,'oversize_zip');return
  try:
   with zipfile.ZipFile(p) as z:
    self.count['zip_archives_opened']+=1;members=z.infolist()
    if len(members)>MAX_MEMBERS:self.gap(rel,'oversize_zip_directory');return
    for m in members:
     where=rel+'!'+m.filename
     if not self.take(where):break
     self.hit(where,'ARCHIVE_MEMBER_NAME',m.filename.encode('utf8','replace'))
     if m.is_dir():continue
     if P(m.filename).suffix.lower() in {'.zip','.7z','.rar','.tar','.gz','.tgz','.bz2','.xz'}:self.gap(where,'nested_archive_not_opened');continue
     if not metadata(m.filename) or not self.within(m.file_size,where):continue
     try:
      with z.open(m) as f:b=f.read(MAX_RECORD+1)
      if len(b)!=m.file_size:self.gap(where,'record_size_drift');continue
      self.record(b,where,'ARCHIVE_METADATA_MENTION')
     except Exception:self.gap(where,'archive_member_error')
  except Exception:self.gap(rel,'archive_open_error')
 def visit(self,p):
  rel=p.relative_to(self.root).as_posix()
  if not self.take(rel):return False
  try:
   self.hit(rel,'PATH_NAME',rel.encode('utf8','replace'))
   if a.reparse(p):self.gap(rel,'reparse_skipped');return False
   if p.is_dir():
    if p.resolve() in self.exclude:self.count['exact_current_output_excluded']+=1;return False
    if p.name.lower() in a.SKIP_DIR:self.gap(rel,'vendor_or_git_directory_excluded');return False
    return True
   if not p.is_file():self.gap(rel,'nonregular_entry');return False
   ext=p.suffix.lower()
   if ext=='.zip':self.archive(p,rel)
   elif ext in {'.7z','.rar','.tar','.gz','.tgz','.bz2','.xz'}:self.gap(rel,'unsupported_archive')
   elif metadata(p.name) and self.within(p.stat().st_size,rel):
    with p.open('rb') as f:b=f.read(MAX_RECORD+1)
    if len(b)>MAX_RECORD:self.gap(rel,'oversize_metadata')
    else:self.record(b,rel,'METADATA_MENTION')
  except OSError:self.gap(rel,'entry_read_error')
  return False
 def run_partition(self,part,entries):
  self.part=part;self.count=collections.Counter();self.clipped=False;start=time.perf_counter();stack=[]
  for p in entries:
   if self.clipped:break
   if self.visit(p):stack.append(p)
  while stack and not self.clipped:
   p=stack.pop()
   try:children=sorted(p.iterdir(),key=lambda x:x.name.lower())
   except OSError:self.gap(p.relative_to(self.root),'directory_read_error');continue
   for child in children:
    if self.clipped:break
    if self.visit(child):stack.append(child)
  self.partitions.append({'partition':part,'counts':dict(self.count),'entry_clipped':self.clipped,'wall_seconds':time.perf_counter()-start})
 def run(self):
  # No global entry budget: a clipped partition cannot prevent later roots from being scanned.
  roots=sorted(self.root.iterdir(),key=lambda x:x.name.lower());files=[];dirs=[]
  for p in roots:
   if not a.reparse(p) and p.is_dir():dirs.append(p)
   else:files.append(p)
  self.run_partition('<ROOT_FILES>',files)
  for p in dirs:
   print('IDENTITY_PARTITION='+p.name,flush=True);self.run_partition(p.name,[p])
  return self

def main():
 p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);x=p.parse_args();start=time.perf_counter();run=uuid.uuid4().hex[:12];root=x.wp2/'audit_results'/NAME/run;root.mkdir(parents=True,exist_ok=False)
 socket.socket.connect=deny;socket.socket.connect_ex=deny;socket.create_connection=deny
 r=dict(status='STOP_REVIEW',admission='NOT_ADMITTED',confirmatory=False,dispatch_authorized=False,assigned_new_tasks=0,new_model_posts=0,new_embedding_posts=0,new_sip_posts=0,new_behavioral_test_runs=0,local_artifacts=str(root))
 try:
  a.need(not os.environ.get('OPENROUTER_API_KEY'),'API_KEY_PRESENT');v=pins();q=local_pins(x.wp2,v);ids={e['instance_id'] for e in q['candidates']}
  s=Review(x.wp2,ids,exclude=[root]).run();flagged=sorted({i for m in s.matches for i in m['ids']});tot=collections.Counter()
  for part in s.partitions:tot.update(part['counts'])
  evidence={'queue_sha256':QUEUE_SHA,'matches':s.matches,'gaps':s.gaps,'partitions':s.partitions,'flagged_ids':flagged};a.write(root/'PRIVATE_FOCUSED_EVIDENCE.json',evidence)
  a.write(root/'QUEUE_COPY_NOT_ASSIGNED.json',q)
  review={'status':'OWNER_REVIEW_REQUIRED','queue_sha256':QUEUE_SHA,'no_replacements':True,'tasks':[{'instance_id':e['instance_id'],'identity_flagged':e['instance_id'] in flagged,'owner_prior_exposure_review':'PENDING','independent_test_review':'PENDING','parent_red_reference_green':'NOT_RUN'} for e in q['candidates']],'unscanned_sources_review':'PENDING','protocol_approval':'PENDING'};a.write(root/'OWNER_REVIEW_TEMPLATE.json',review)
  r.update(status='FOCUSED_IDENTITY_REVIEW_COMPLETE_OWNER_DECISION_REQUIRED',source_queue_sha256=QUEUE_SHA,queue_count=20,queue_unchanged=True,flagged_ids=flagged,flagged_count=len(flagged),no_detected_match_count=20-len(flagged),partitions=s.partitions,scan=dict(tot),gap_count=len(s.gaps),entry_clipped_partitions=[p['partition'] for p in s.partitions if p['entry_clipped']],private_evidence_sha256=a.sha((root/'PRIVATE_FOCUSED_EVIDENCE.json').read_bytes()),owner_review_template_sha256=a.sha((root/'OWNER_REVIEW_TEMPLATE.json').read_bytes()),limits=['Only selected identity metadata and names, no raw prompts or test payloads.','Each top-level partition independently bounded; omitted paths remain uncertainty.','No inspection of sources outside WP2; owner review required.','No match is not exposure clearance; public benchmark training contamination unknown.','No task assignment or replacement. Independent test review and control qualification still required.'])
 except Exception as e:r['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
 r['wall_seconds']=time.perf_counter()-start;a.write(root/'REPORT.json',r);dest=x.download/f'{NAME}_SAFE_RESULT_{run}.zip'
 with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:z.write(root/'REPORT.json','REPORT.json')
 print(json.dumps(r,indent=2));print('SAFE_RESULT='+str(dest)+' SHA256='+a.sha(dest.read_bytes()));return 0 if r['status'].startswith('FOCUSED_IDENTITY_REVIEW_COMPLETE') else 28
if __name__=='__main__':sys.exit(main())
