"""Offline development discrimination of a fixed lexical-symbol fallback.
No behavioral runs, model dispatch, hidden tests, reference files or source edits.
"""
import argparse, ast, collections, hashlib, json, keyword, os, re, subprocess, sys, time, uuid, zipfile
from fractions import Fraction
from pathlib import Path as P
import plan25 as p
from contract import encode
H=P(__file__).resolve().parent
NAME='T11_DJANGO_RECOVERY_SYMBOL_PREFLIGHT_V26_20261127'
V25_SHA='7be6bf2a749189848941bbc6b5041ac8c123fd1ce5cdc059ed1cc37060ad954e'
PLAN_SHA='c25ea40e631e3a702ca571293cb901413569c4cf16f3757c29fe51252ddf71df'
V25_ROOT='T11_DJANGO_RECOVERY_PREFLIGHT_V25_1_20261127'
RID='2ee179296ddc'
ARMS=('DIRECT_PLUS_ISSUE_SYMBOLS','DIRECT_PLUS_ISSUE_AND_DELTA_SYMBOLS')
ID=re.compile(r'\b[A-Za-z_][A-Za-z_0-9]*\b')
def terms(s):return {x for x in ID.findall(s) if len(x)>=4 and not keyword.iskeyword(x)}
def delta_terms(blocks,issue):
 old=set().union(*(terms('\n'.join(b['search'])) for b in blocks))
 new=set().union(*(terms('\n'.join(b['replace'])) for b in blocks))
 return new-old-terms(issue)
def definitions(b):
 try:
  tree=ast.parse(b.decode('utf8'))
 except (SyntaxError,UnicodeError,ValueError,RecursionError):return None
 return {n.name for n in ast.walk(tree) if isinstance(n,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)) and len(n.name)>=4}
def rank(index,query,scope):
 df=collections.Counter(s for symbols in index.values() for s in symbols)
 scored=[]
 for path,symbols in index.items():
  if path in scope:continue
  hit=symbols & query
  if hit:scored.append((sum((Fraction(1,df[s]) for s in hit),Fraction(0)),path,sorted(hit)))
 return sorted(scored,key=lambda x:(-x[0],x[1]))
def candidate_rows(parent):
 # ls-tree -l is local and immutable at the verified HEAD.
 rows=[]
 for line in p.git(parent.repo,'ls-tree','-r','-l','-z','HEAD').decode('utf8','surrogateescape').split('\0'):
  if not line:continue
  meta,path=line.split('\t',1);mode,kind,oid,size=meta.split()
  if path in parent.files and path.startswith('django/') and path.endswith('.py') and kind=='blob' and int(size)<=p.CAP:
   p.need(re.fullmatch(r'[0-9a-f]{40}',oid) is not None,'OBJECT_ID');rows.append((path,oid,int(size)))
 p.need(len(rows)==len({x[0] for x in rows}),'INDEX_DUPLICATE');return sorted(rows)
def read_batch(repo,rows):
 env={k:v for k,v in os.environ.items() if not k.upper().startswith('GIT_') and not any(s in k.upper() for s in ('API_KEY','TOKEN','SECRET','PASSWORD'))}
 env.update(GIT_TERMINAL_PROMPT='0',GIT_NO_REPLACE_OBJECTS='1',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='')
 # Object IDs from HEAD only. No user text, path, or revision expressions sent to subprocess.
 q=subprocess.run(['git','-c','safe.directory=*','-c','core.autocrlf=false','-C',str(repo),'cat-file','--batch'],input=''.join(oid+'\n' for _,oid,_ in rows).encode('ascii'),capture_output=True,env=env,timeout=180)
 p.need(q.returncode==0,'CAT_FILE_BATCH');buf=q.stdout;off=0
 for path,oid,size in rows:
  end=buf.find(b'\n',off);p.need(end>=off,'BATCH_HEADER');p.need(buf[off:end]==f'{oid} blob {size}'.encode(),'BATCH_HEADER_DRIFT');off=end+1
  b=buf[off:off+size];p.need(len(b)==size and buf[off+size:off+size+1]==b'\n','BATCH_LENGTH');off+=size+1
  p.need(hashlib.sha1(f'blob {size}\0'.encode()+b).hexdigest()==oid,'BATCH_OBJECT_DRIFT');yield path,b
 p.need(off==len(buf),'BATCH_TRAILING')
def make_index(parent):
 rows=candidate_rows(parent);index={};bad=0
 for j in range(0,len(rows),32):
  for path,b in read_batch(parent.repo,rows[j:j+32]):
   sy=definitions(b) if b'\0' not in b else None
   if sy is None:bad+=1;continue
   index[path]=sy
 p.need(len(index)+bad==len(rows),'INDEX_ACCOUNTING');return index,bad,len(rows)
def validate_slot(base,record,parent,rm,model,text):
 folder=base/record['policy'];s=p.scope_read(folder/'scope.txt',record['scope_sha256']);p.need(s[:len(rm)]==rm and len(s)-len(rm)==record['added_file_count']<=1,'V25_SCOPE');extra=s[len(rm):];p.need(all(parent.admissible(x,rm) for x in extra),'V25_ADMIT')
 p.pin(folder/'SOURCE_CARDS.json',record['source_cards_sha256']);cards=p.read(folder/'SOURCE_CARDS.json');p.need(cards==[{'path':x,'sha256':p.sha(parent.blob(x)),'bytes':len(parent.blob(x))} for x in s],'V25_CARDS')
 p.pin(folder/'request.json',record['request_sha256']);q=p.read(folder/'request.json');p.verify_body(q,model);p.need(q['messages'][1]['content']==p.gen.build_prompt(text,[(x,parent.blob(x).decode('utf8')) for x in s],[]),'V25_PROMPT');return s,q

def seal(out,arm,model,parent,scope,body,text,extra,reason):
 s=scope+([extra] if extra else []);p.need(not extra or parent.admissible(extra,scope),'NEW_ADMISSION');d=out/arm;d.mkdir(parents=True,exist_ok=False);p.write(d/'scope.txt',('\n'.join(s)+'\n').encode());blobs=[(x,parent.blob(x)) for x in s];p.put(d/'SOURCE_CARDS.json',[{'path':x,'sha256':p.sha(b),'bytes':len(b)} for x,b in blobs]);q=dict(body,messages=[body['messages'][0],{'role':'user','content':p.gen.build_prompt(text,[(x,b.decode('utf8')) for x,b in blobs],[])}]);p.verify_body(q,model);p.need(sum(len(m['content']) for m in q['messages'])<=p.MAX_PROMPT_CHARS,'PROMPT_CAP');p.put(d/'request.json',q);n=sum(len(m['content'].encode()) for m in q['messages'])
 return {'policy':arm,'request_sha256':p.hf(d/'request.json'),'scope_sha256':p.hf(d/'scope.txt'),'source_cards_sha256':p.hf(d/'SOURCE_CARDS.json'),'scope_count':len(s),'added_file_count':int(extra is not None),'added_bytes':len(parent.blob(extra)) if extra else 0,'prompt_bytes':n,'guard_usd':str(p.guard(n,model)),'reason':reason}
def choose(index,issue,blocks,scope):
 iq=terms(issue);dq=delta_terms(blocks,issue);a=rank(index,iq,scope);b=rank(index,iq|dq,scope);return a,b,dq

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=P,required=True);ap.add_argument('--download',type=P,required=True);a=ap.parse_args();rid=uuid.uuid4().hex[:12];out=a.wp2/'audit_results'/NAME/rid;start=time.monotonic()
 r={'status':'STOP_REVIEW','admission':'DEVELOPMENT_ONLY','confirmatory':False,'dispatch_authorized':False,'new_model_posts':0,'new_embedding_posts':0,'new_sip_posts':0,'new_behavioral_test_runs':0,'reference_or_hidden_test_files_read':False,'assigned_initial_attempts':20,'preserved_successes':7,'assigned_failed_attempts':13,'cases':[],'local_artifacts':str(out)}
 try:
  p.need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT');sys.addaudithook(p.block_net);p.pin(H/'V25_1_SAFE.zip',V25_SHA)
  with zipfile.ZipFile(H/'V25_1_SAFE.zip') as z:p.need(z.testzip() is None and z.namelist()==['REPORT.json'],'V25_ZIP');v=json.loads(z.read('REPORT.json'))
  p.need(v['status']=='RECOVERY_POLICY_SEALS_READY_DEVELOPMENT_ONLY' and v['recovery_plan_sha256']==PLAN_SHA and v['evidence_vs_direct_distinct_cases']==0 and v['sealed_policy_slots']==52 and v['unique_case_payloads']==31 and not v['dispatch_authorized'],'V25_GATE')
  old=a.wp2/'audit_results'/V25_ROOT/RID;p.pin(old/'RECOVERY_PLAN.json',PLAN_SHA);p.need(p.read(old/'RECOVERY_PLAN.json')=={k:x for k,x in v.items() if k not in ('recovery_plan_sha256','wall_seconds')},'PLAN_CONTENT')
  v17,v22,v23=(p.report(x) for x in ('V17_SAFE.zip','V22_SAFE.zip','V23_SAFE.zip'));p.pin(H/'ROSTER.json',p.PINS['ROSTER.json']);p.pin(H/'generate.py',p.PINS['generate.py']);roster={x['instance_id']:x for x in p.read(H/'ROSTER.json')['tasks']};a17={x['instance_id']:x for x in v17['tasks']};a22={x['instance_id']:x for x in v22['tasks']};rows={(x['instance_id'],x['model']):x for x in v23['tasks'] if x['arm']=='RMCSS'}
  expected={(i,m) for i,m in rows if not rows[i,m]['resolved']};p.need(len(expected)==13 and {(c['instance_id'],c['model']) for c in v['cases']}==expected and len(v['cases'])==13,'DENOMINATOR');p.need({(c['instance_id'],c['model']) for c in v['pass_through']}==set(rows)-expected and len(v['pass_through'])==7,'PRESERVE');r['v25_plan_sha256']=PLAN_SHA
  root=a.wp2/'audit_results'/'T11_DJANGO_REPAIR_EXECUTION_V23_20261126'/p.RID;prior=a.wp2/'audit_results'/'T11_DJANGO_REPAIR_PREFLIGHT_V22_20261126'/p.RID;p.pin(root/'PLAN.json',v23['plan_sha256']);p.pin(prior/'NONORACLE_SEAL.json',v22['nonoracle_seal_sha256']);out.mkdir(parents=True,exist_ok=False)
  last=None;idx=None
  for c in v['cases']:
   i,m=c['instance_id'],c['model'];row=roster[i];print('SYMBOL_PREFLIGHT='+i+' '+m,flush=True)
   if i!=last:
    repo=a.wp2/'audit_results'/'T11_DJANGO_BATCH_PREP_V17_20261126'/'parents'/i/'repo';parent=p.Parent(repo,row['base_commit'],a17[i]['parent']['verified']['tree']);idx=None;last=i
   issuefile=a.wp2/'audit_results'/'T11_DJANGO_REPLICATION_V16_1_20261126'/'e547ed3a78f2'/'inputs'/i/'request.txt';p.pin(issuefile,row['issue_sha256']);issue=issuefile.read_text(encoding='utf8');rm=p.scope_read(prior/i/'RMCSS'/'scope.txt',a22[i]['requests']['RMCSS']['scope_sha256']);t=rows[i,m];q,reply,blocks,needs=p.load_receipt(root,prior,i,m,t,row['base_commit'],issue,rm);text=p.feedback(issue,reply,t);base=old/i/m;p.pin(base/'feedback_request.txt',c['feedback_sha256']);p.need((base/'feedback_request.txt').read_bytes()==text.encode(),'FEEDBACK_DRIFT');p.need(t['request_sha256']==c['initial_request_sha256'] and len(needs)==c['need_file_count'],'INITIAL_DRIFT')
   by={x['policy']:x for x in c['policies']};p.need(set(by)==set(p.POLICIES),'OLD_POLICIES');slots={k:validate_slot(base,x,parent,rm,m,text) for k,x in by.items()};direct=slots['DIRECT_CAPPED_ADMIT'][0][len(rm):];p.need(direct==([p.first(needs,lambda x:parent.admissible(x,rm))] if p.first(needs,lambda x:parent.admissible(x,rm)) else []),'DIRECT_DRIFT')
   if direct:
    extras=[direct[0]]*2;reasons=['EXPLICIT_REQUEST']*2;diagnostic={'indexed':False,'reason':'DIRECT_REQUEST_PRESENT'}
   else:
    if idx is None:idx=make_index(parent)
    index,bad,n=idx;aa,bb,dq=choose(index,issue,blocks,rm);extras=[aa[0][1] if aa else None,bb[0][1] if bb else None];reasons=['ISSUE_SYMBOL' if extras[0] else 'NO_EXPANSION','ISSUE_PLUS_DELTA_SYMBOL' if extras[1] else 'NO_EXPANSION'];diagnostic={'indexed':True,'eligible_python_blobs':n,'parsed_blobs':len(index),'ast_or_text_rejects':bad,'delta_identifier_count':len(dq),'issue_positive_candidates':len(aa),'issue_plus_delta_positive_candidates':len(bb),'top_issue_score':str(aa[0][0]) if aa else None,'top_augmented_score':str(bb[0][0]) if bb else None,'delta_hits_at_augmented_top':len(set(bb[0][2]) & dq) if bb else 0}
   d=out/i/m;d.mkdir(parents=True,exist_ok=False);p.write(d/'feedback_request.txt',text.encode());body=slots['GUIDED_RETRY'][1];new=[seal(d,arm,m,parent,rm,body,text,x,reason) for arm,x,reason in zip(ARMS,extras,reasons)];allslots=[*c['policies'],*new];groups=collections.defaultdict(list)
   for x in allslots:groups[x['request_sha256']].append(x['policy'])
   r['cases'].append({'instance_id':i,'model':m,'initial_status':c['initial_status'],'diagnostic':diagnostic,'new_policies':new,'distinct_augmented_vs_issue':new[0]['request_sha256']!=new[1]['request_sha256'],'distinct_augmented_vs_direct':new[1]['request_sha256']!=by['DIRECT_CAPPED_ADMIT']['request_sha256'],'identical_payload_groups':list(groups.values())})
  p.need(len(r['cases'])==13,'DENOMINATOR');r['new_sealed_slots']=26;r['distinct_augmented_vs_issue_cases']=sum(c['distinct_augmented_vs_issue'] for c in r['cases']);r['distinct_augmented_vs_direct_cases']=sum(c['distinct_augmented_vs_direct'] for c in r['cases']);r['unique_case_payloads_across_six_policies']=sum(len(c['identical_payload_groups']) for c in r['cases']);r['additional_file_cap']=1;r['additional_source_byte_cap']=p.CAP;r['max_output_tokens']=p.MAXOUT;r['billing_complete']=False;r['limits']=['Exposed development cases only, not an independent test.','Selection difference is not correctness or novelty. No reference files or hidden test feedback used for ranking.','Existing exact request admission unchanged; fallback scans matched parent Django Python files with same AST and byte caps.','Issue-only and issue-plus-delta differ only by extra identifier terms. Equal call, output and added-file caps; actual tokens/costs not matched yet.','No paid execution authorized. Independent cohort and observable trigger required for confirmatory RQ3.'];r['status']='SYMBOL_PREFLIGHT_COMPLETE_DEVELOPMENT_ONLY';p.put(out/'SYMBOL_PLAN.json',r);r['symbol_plan_sha256']=p.hf(out/'SYMBOL_PLAN.json')
 except Exception as e:r['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
 r['wall_seconds']=time.monotonic()-start;a.download.mkdir(parents=True,exist_ok=True);z=a.download/f'{NAME}_SAFE_RESULT_{rid}.zip'
 with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:f.writestr('REPORT.json',encode(r))
 print(json.dumps(r,indent=2));print('SAFE_RESULT='+str(z)+' SHA256='+p.hf(z));return 0 if r['status']=='SYMBOL_PREFLIGHT_COMPLETE_DEVELOPMENT_ONLY' else 26
if __name__=='__main__':sys.exit(main())
