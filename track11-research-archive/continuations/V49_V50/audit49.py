"""Metadata-only conservative exposure screening; no admission or model execution."""
import argparse, collections, hashlib, json, os, pathlib, re, socket, time, uuid, zipfile
import admit27 as a
import review28 as b
P=pathlib.Path; H=P(__file__).resolve().parent
NAME='T11_V49_RQ3_EXPOSURE_AUDIT'
PINS={'V16':'e901fa47046f4c197f92d0bd65bfa0482eff7b77196729cac25b1c294496690b','V27':'7ddcb6121334aaa7dba6fea8c3f5cde7acfa3eb32b9566ca306c6b66d9a2d289','V28':'d6984fc4968f7af1528b7e15cb70093508abbd60802d8c925e761dd38953890b','V43':'57c905c3d1382bd4060e311d68ffee5f85d1298ab0e73355f631291e8499c7c5'}
def load(v,member='REPORT.json'):
 p=H/(v+'_SAFE.zip');a.need(a.sha(p.read_bytes())==PINS[v],'SOURCE_'+v)
 with zipfile.ZipFile(p) as z:
  a.need(z.testzip() is None,'CRC_'+v);return json.loads(z.read(member))
def pool():
 r=load('V16','ROSTER.json');a.universe(r);v27=load('V27');v28=load('V28');v43=load('V43')
 old=r['tasks'];q=v27['provisional_queue'];ids={x['instance_id'] for x in v43['tasks']}
 a.need(len(old)==10 and len(q)==20 and len(ids)==18 and ids<={x['instance_id'] for x in q},'PRIOR_COHORT')
 blocked={x['instance_id'] for x in old+q}|ids|set(v27['flagged_ids'])|set(v28['flagged_ids'])|set(v27['exact_old_issue_duplicates'])
 ih={x['issue_sha256'] for x in old+q};ph={x['base_commit'] for x in old+q}
 rows=[x for x in r['eligible'] if x['instance_id'] not in blocked and x['issue_sha256'] not in ih and x['base_commit'] not in ph]
 a.need(len(rows)==197 and len(blocked)==30,'V48_POOL_DRIFT');return rows

def queue(rows,flagged,n=20):
 seen_i=set();seen_p=set();out=[];duplicates=[]
 for x in rows:
  if x['instance_id'] in flagged:continue
  if x['issue_sha256'] in seen_i or x['base_commit'] in seen_p:
   duplicates.append(x['instance_id']);continue
  seen_i.add(x['issue_sha256']);seen_p.add(x['base_commit']);out.append(x)
 return out[:n],duplicates,len(out)

# Use V28's bounded partition scanner, with extra identity-bearing metadata names.
original_metadata=b.metadata
def metadata(n):
 name=P(n).name.lower()
 if any(k in name for k in ('raw','request','prompt','gold','hidden','secret','credential','password','api_key','eval_rows')):return False
 if re.search(r'(?:^|[^a-z])patch(?:[^a-z]|$)',name):return False
 return original_metadata(n) or (P(name).suffix in {'.json','.jsonl','.csv','.tsv','.txt','.md'} and any(k in name for k in ('plan','checkpoint','transport','identity','cohort','dispatch','analysis','evaluation','status','task','index','coverage','run_log')))
b.metadata=metadata

def scan_downloads(root,ids):
 s=b.Review(root,ids)
 # Do not traverse general personal Downloads. Research-prefixed top-level regular files only.
 selected=[p for p in sorted(root.iterdir(),key=lambda x:x.name.lower()) if re.match(r'^(?:T(?:11|12|13|21|31|3|4|5|02)[_-]|TRACK[_ -]?\d|ICCI2026|CHATGPT_HANDOFF)',p.name,re.I) and not p.is_dir()]
 s.run_partition('RESEARCH_DOWNLOAD_FILES',selected);return s

def deny(*args,**kwargs):raise RuntimeError('STOP_NETWORK_FORBIDDEN')
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--wp2',type=P,required=True);parser.add_argument('--download',type=P,required=True);args=parser.parse_args();st=time.perf_counter()
 a.need(not os.environ.get('OPENROUTER_API_KEY'),'API_KEY_PRESENT')
 socket.socket.connect=deny;socket.socket.connect_ex=deny;socket.create_connection=deny
 rows=pool();ids={x['instance_id'] for x in rows};run=uuid.uuid4().hex[:12];out=args.wp2/'audit_results'/NAME/run;out.mkdir(parents=True,exist_ok=False)
 r={'status':'STOP_REVIEW','admission':'NOT_ADMITTED','assigned_new_tasks':0,'dispatch_authorized':False,'confirmatory':False,'new_model_posts':0,'new_docker_runs':0,'source_pins':PINS,'local_artifacts':str(out),'candidate_pool_count':len(rows)}
 try:
  roster=args.wp2/'audit_results'/'T11_DJANGO_REPLICATION_V16_1_20261126'/'e547ed3a78f2'/'ROSTER.json';a.need(a.sha(roster.read_bytes())==a.ROSTER_SHA,'LOCAL_ROSTER_DRIFT')
  s=b.Review(args.wp2,ids,exclude=[out]).run();scans=[('WP2',s)]
  if args.download.resolve()!=args.wp2.resolve():scans.append(('RESEARCH_DOWNLOADS',scan_downloads(args.download,ids)))
  matches=[];gaps=[];partitions=[];tot=collections.Counter()
  for label,scan in scans:
   matches.extend(dict(x,scope=label) for x in scan.matches);gaps.extend(dict(x,scope=label) for x in scan.gaps)
   partitions.extend(dict(x,scope=label) for x in scan.partitions)
   for part in scan.partitions:tot.update(part['counts'])
  flagged={i for m in matches for i in m['ids']};q,dup,n=queue(rows,flagged)
  e={'matches':matches,'gaps':gaps,'partitions':partitions,'flagged_ids':sorted(flagged)};a.write(out/'PRIVATE_EXPOSURE_EVIDENCE.json',e)
  qo={'status':'PROVISIONAL_NOT_ASSIGNED','selection_rule':'Original V16 rank; conservative identity flags excluded; no duplicate issue hash or parent among retained rows; first 20 at most','candidates':q};a.write(out/'PROVISIONAL_QUEUE.json',qo)
  r.update(status='IDENTITY_SCREEN_COMPLETE_NOT_ADMITTED',flagged_ids=sorted(flagged),flagged_count=len(flagged),no_detected_match_count=len(rows)-len(flagged),duplicate_candidate_ids=dup,remaining_unique_count=n,provisional_queue=q,provisional_queue_count=len(q),scan_counts=dict(tot),gap_count=len(gaps),gap_counts=dict(collections.Counter(x['reason'] for x in gaps)),partitions=partitions,entry_clipped_partitions=[{'scope':x['scope'],'partition':x['partition']} for x in partitions if x['entry_clipped']],private_evidence_sha256=a.sha((out/'PRIVATE_EXPOSURE_EVIDENCE.json').read_bytes()),queue_sha256=a.sha((out/'PROVISIONAL_QUEUE.json').read_bytes()),limitations=['Metadata mentions are conservative flags, not proof of prior exposure. No match is not clearance.','Bounded V28 scanner: .git, vendor, reparse, unsupported/nested archives, oversized records and unreadable entries are omitted and reported.','No raw requests/responses, gold, hidden tests, or outcome-based screening. Identity catalog copies ignored only by prior exact pins.','WP2 plus named top-level research download files only; external drives, remote-only history, other downloads and model training exposure not covered.','No human review claimed; no tasks admitted or repairs authorized. Parent/reference and preservation qualification still required.'])
 except Exception as ex:r['stop']=str(ex) if str(ex).startswith('STOP_') else type(ex).__name__
 r['wall_seconds']=time.perf_counter()-st;a.write(out/'REPORT.json',r)
 dest=args.download/(NAME+'_SAFE_RESULT_'+run+'.zip')
 with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:z.write(out/'REPORT.json','REPORT.json')
 print('STATUS='+r['status']);print('FLAGGED_COUNT='+str(r.get('flagged_count','UNKNOWN')));print('PROVISIONAL_COUNT='+str(r.get('provisional_queue_count','UNKNOWN')));print('GAP_COUNT='+str(r.get('gap_count','UNKNOWN')));print('SAFE_RESULT='+str(dest)+' SHA256='+a.sha(dest.read_bytes()));print('NEW_MODEL_POSTS=0');return 0 if r['status']=='IDENTITY_SCREEN_COMPLETE_NOT_ADMITTED' else 49
if __name__=='__main__':raise SystemExit(main())
