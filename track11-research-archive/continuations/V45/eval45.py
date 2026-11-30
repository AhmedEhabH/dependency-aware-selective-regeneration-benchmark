"""V45: 54 accepted Claude responses only, no model posts, no new images."""
import argparse,collections,hashlib,json,os,pathlib,socket,sys,time,uuid,zipfile
from unittest.mock import patch
P=pathlib.Path;H=P(__file__).resolve().parent
NAME='T11_V45_CLAUDE_POLICY_EVALUATION'; RID='2b8ad5e56513'; PIN='a85f30ccf5133ed71a86ff1b954e0ddecea202989a03f0c7cd97facfc20ce8a6'; LEDGER='ad495c3e1fff4e808619c13d3fe66c03d776b9834c1be5cd3b9cae4f1c2a2258'
DEPS={'T11_DJANGO_FRESH_BEHAVIORAL_EVAL_V41_20261129':'c5ddc56c5b1787441a3fa1f304ef5e8c83473233ea01a95b1040d6d5f5b1a1c6','T11_DJANGO_CONTROLLED_POLICY_DISPATCH_V44_20261130':'074d25a05127653eba5b0601d0878e85e85b6f37420f6fadf3cf71343f955256'}
def sha(b):return hashlib.sha256(b).hexdigest()
def need(c,t):
    if not c:raise RuntimeError('STOP_'+t)
def enc(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()
def source():
    p=H/'V441_SAFE.zip';need(sha(p.read_bytes())==PIN,'SOURCE_PIN')
    with zipfile.ZipFile(p) as z:
        need(z.namelist()==['REPORT.json'] and z.testzip() is None,'SOURCE_ZIP');s=json.loads(z.read('REPORT.json'))
    rows=s['tasks'];need(s['status']=='V44_1_CLAUDE_54_COMPLETE_QWEN_DEFERRED' and s['evaluation']=='NOT_RUN' and s['accepted_count']==s['http_200_count']==s['cumulative_attempt_locks']==54 and s['unsent_count']==54 and s['http_429_count']==0 and s['known_cost_usd']=='7.267046' and s['ledger_sha256']==LEDGER==sha(enc(rows)),'SOURCE_STATE')
    need(len(rows)==108 and all(x['model']=='CLAUDE' and x['transport']['http']==200 and x['route_verified'] and x['response_contract_ok'] and x['price_guard_pass'] for x in rows[:54]) and all(x['model']=='QWEN' and x['state']=='UNSENT' for x in rows[54:]),'SOURCE_ORDER')
    need(len({x['normalized_telemetry']['response_id'] for x in rows[:54]})==54 and len({(x['instance_id'],x['policy']) for x in rows[:54]})==54,'DUPLICATES');return s

def dependencies(wp):
    import re
    for name,pin in DEPS.items():
        k=wp/'kits'/name;f=k/'SHA256SUMS.txt';need(sha(f.read_bytes())==pin,'DEPENDENCY_MANIFEST')
        for line in f.read_text().splitlines():
            m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_.-]+)',line);need(m is not None,'MANIFEST_FORMAT');need(sha((k/m[2]).read_bytes())==m[1],'DEPENDENCY_DRIFT')
        sys.path.append(str(k))
    import eval41,dispatch44
    return eval41,dispatch44

def evaluate(out,prior,rawroot,e,row,c,b):
    d=b.d;v=b.v;i=e['instance_id'];pol=e['policy'];dest=out/'attempts'/i/'CLAUDE'/pol;src=prior/i;raw=d.loc(rawroot,e)/'RAW_RESPONSE.bin';d.pin(raw,row['transport']['response_sha256']);req=src/pol/'CLAUDE'/'request.json';d.pin(req,e['request_sha256']);write=src/pol/'WRITE_SCOPE.json';d.pin(write,e['write_scope_sha256']);d.pin(src/'READ_SCOPE.json',e['read_scope_sha256']);scope=d.read(write);common=[x['path'] for x in d.read(src/'READ_SCOPE.json')];g=d.read(src/'GUIDANCE.json');need(scope==(g if pol=='HARD' else common),'POLICY_SCOPE')
    identity={'ledger_sha256':LEDGER,'instance_id':i,'policy':pol,'request_sha256':e['request_sha256'],'response_sha256':row['transport']['response_sha256'],'write_scope_sha256':e['write_scope_sha256'],'read_scope_sha256':e['read_scope_sha256'],'parent':c['parent'],'tree':c['tree'],'image_id':c['image']['id'],'eval_hashes':c['identity']['eval_hashes'],'parser_sha256':d.hf(H/'parse45.py'),'generator_sha256':d.hf(b.H/'generate.py'),'evaluator_sha256':d.hf(b.H/'evaluate.sh'),'grader_sha256':d.hf(b.H/'grade23.py'),'measurement_sha256':d.hf(b.H/'measure41.sh')}
    if dest.exists():need((dest/'CHECKPOINT.json').is_file(),'PARTIAL_ATTEMPT_NO_AUTOMATIC_RERUN');return b.completed(dest,identity),True
    dest.mkdir(parents=True);d.put(dest/'IDENTITY.json',identity);r={'instance_id':i,'model':'CLAUDE','policy':pol,'request_sha256':e['request_sha256'],'response_sha256':identity['response_sha256'],'read_files':len(common),'write_files':len(scope),'read_coverage':b.full_reference(common,c['gold']),'write_coverage':b.full_reference(scope,c['gold']),'guidance_coverage':b.full_reference(g,c['gold']) if pol!='NATIVE_LIKE' else None,'eligible_write_coverage':b.full_reference(scope,c['eligible']),'repair_telemetry':row['normalized_telemetry'],'resolved':False,'grade':None,'repair_status':None,'parse_timing':None,'evaluation_timing':None,'grading_timing':None,'edit_coverage':None,'edited_files_count':None,'denied_count':None,'need_file_count':None,'need_file_outside_write_count':None,'need_file_outside_read_count':None,'need_file_reference_hit_count':None,'patch_sha256':None}
    ch=d.read(raw)['choices'][0];reply=ch['message'].get('content')
    def end(status):r['repair_status']=status;return b.seal(dest,identity,r),False
    if ch.get('finish_reason')!='stop' or not isinstance(reply,str) or not reply.strip():return end('NO_VALID_COMPLETION')
    stub=dest/'reply.txt';d.write(stub,reply.encode());parsed=dest/'parsed';parsed.mkdir();print('PARSE='+i+' '+pol,flush=True)
    args=b.wrapper()+v.mount(H/'parse45.py','/h/parse45.py')+v.mount(b.H/'generate.py','/h/generate.py')+v.mount(c['repo'],'/repo')+v.mount(write,'/input/scope.json')+v.mount(stub,'/input/reply.txt')+v.mount(parsed,'/output',False)+[v.LANE,'bash','/h/measure41.sh','python','-B','/h/parse45.py','--repo','/repo','--reply','/input/reply.txt','--scope','/input/scope.json','--out','/output','--parent',c['parent'],'--tree',c['tree']]
    t=b.run_container(args,dest,'PARSE',300);r['parse_timing']=t;need(t['exit']==0,'PARSER_INFRA');a=d.read(parsed/'attempt.json');paths={x['path'] for x in a['needs']};r.update(denied_count=len(a['denied']),edited_files_count=len(a['edited']),need_file_count=len(a['needs']),need_file_outside_write_count=len(paths-set(scope)),need_file_outside_read_count=len(paths-set(common)),need_file_reference_hit_count=len(paths&(set(c['gold'])-set(scope))),patch_sha256=a['patch_sha256'])
    if a['status']!='PATCH_READY':need(a['status'] in b.TERMINAL and not (parsed/'patch.diff').exists(),'PARSE_STATUS');return end(a['status'])
    need(not a['denied'] and set(a['edited'])<=set(scope) and bool(a['edited']),'PATCH_SCOPE');pf=parsed/'patch.diff';d.pin(pf,a['patch_sha256']);r['edit_coverage']=b.full_reference(a['edited'],c['gold']);r['patch_bytes']=pf.stat().st_size
    for n,h in c['identity']['eval_hashes'].items():d.pin(c['ev']/n,h)
    logs=dest/'logs';logs.mkdir();print('EVALUATE='+i+' '+pol,flush=True)
    args=b.wrapper()+v.mount(b.H/'evaluate.sh','/h/evaluate.sh')+v.mount(c['repo'],'/parent')+v.mount(c['ev']/'eval.sh','/eval/eval.sh')+v.mount(pf,'/tmp/patch.diff')+[c['image']['id'],'bash','/h/measure41.sh','bash','/h/evaluate.sh',c['parent'],c['tree']];t=b.run_container(args,logs,'REPAIR',1920);r['evaluation_timing']=t;need(t['exit']==0,'EVAL_INFRA_REVIEW')
    args=b.wrapper()+v.mount(b.H/'grade23.py','/h/grade23.py')+v.mount(c['ev']/'row.json','/eval/row.json')+v.mount(logs,'/logs')+[v.LANE,'bash','/h/measure41.sh','python','-B','/h/grade23.py'];t=b.run_container(args,dest,'GRADE',180);r['grading_timing']=t;need(t['exit']==0,'GRADE_INFRA');lines=[l for l in (dest/'GRADE.log').read_text(encoding='utf8').splitlines() if l.startswith('{')];need(len(lines)==1,'GRADE_JSON');grade=b.grade_check(json.loads(lines[0]),c);r.update(grade=grade,resolved=grade['resolved']);return end('RESOLVED' if grade['resolved'] else 'UNRESOLVED')

def summarize(rows):
    result={}
    for pol in ('NATIVE_LIKE','SOFT','HARD'):
        rr=[r for r in rows if r['policy']==pol];gr=[r['grade'] for r in rr if r['grade'] is not None];n=sum(r['resolved'] for r in rr)
        result[pol]={'assigned':18,'terminal':len(rr),'graded':len(gr),'resolved':n,'assigned_success_rate':n/18 if len(rr)==18 else None,'statuses':dict(collections.Counter(r['repair_status'] for r in rr)),'preservation_assigned':16,'preservation_graded':sum(x['p2p_total']>0 for x in gr),'preservation_all_pass':sum(x['p2p_total']>0 and x['p2p_pass']==x['p2p_total'] for x in gr),'f2p_pass':sum(x['f2p_pass'] for x in gr),'f2p_total_graded':sum(x['f2p_total'] for x in gr),'p2p_pass':sum(x['p2p_pass'] for x in gr),'p2p_total_graded':sum(x['p2p_total'] for x in gr)}
    return result

def main(a):
    st=time.perf_counter();cpu=time.process_time();out=a.wp2/'audit_results'/NAME/RID;out.mkdir(parents=True,exist_ok=True);r={'status':'STOP_REVIEW','admission':'EXPLORATORY_ONLY','confirmatory':False,'human_review':'NOT_PERFORMED','native_unrestricted_implemented':False,'source_sha256':PIN,'source_ledger_sha256':LEDGER,'assigned':54,'new_model_posts':0,'new_repair_posts':0,'new_embedding_posts':0,'new_sip_posts':0,'qwen_deferred':54,'tasks':[],'checkpoint_reused':0,'local_artifacts':str(out)}
    def no_net(*args,**kw):raise RuntimeError('STOP_NETWORK_FORBIDDEN')
    try:
        need(not os.environ.get('OPENROUTER_API_KEY'),'API_KEY_PRESENT');s=source();b,v=dependencies(a.wp2);d=b.d;rawroot=a.wp2/'audit_results'/v.NAME/RID
        with v.process_lock(rawroot),patch.object(socket.socket,'connect',no_net),patch.object(socket.socket,'connect_ex',no_net),patch.object(socket,'create_connection',no_net):
            prior,original=v.inputs(a.wp2);plan=[e for e in original if e['model']=='CLAUDE']+[e for e in original if e['model']=='QWEN'];d.pin(rawroot/'DISPATCH_PLAN_V441.json',s['dispatch_plan_sha256']);need(d.read(rawroot/'DISPATCH_PLAN_V441.json')==plan,'PLAN_DRIFT');rows=v.scan(rawroot,plan);v.gate(rows);need(rows==s['tasks'],'LOCAL_LEDGER_DRIFT');_,_,_,_,ctx=b.verified_inputs(a.wp2);r['disk_before']=b.q.space(out);r['preflight_verified']=True;print('PREFLIGHT_VERIFIED_54=YES',flush=True)
            for e,row in zip(plan[:54],rows[:54]):
                r['current_policy']=e['policy'];r['current_instance_id']=e['instance_id'];x,reused=evaluate(out,prior,rawroot,e,row,ctx[e['instance_id']],b);r['tasks'].append(dict(x,checkpoint_sha256=d.hf(out/'attempts'/e['instance_id']/'CLAUDE'/e['policy']/'CHECKPOINT.json')));r['checkpoint_reused']+=int(reused)
            need(v.scan(rawroot,plan)==rows,'FINAL_LEDGER_DRIFT');r.update(status='V45_CLAUDE_54_EVALUATED_EXPLORATORY_ONLY',current_policy=None,current_instance_id=None)
    except BaseException as e:r['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
    r.update(terminal_count=len(r['tasks']),graded_count=sum(x['grade'] is not None for x in r['tasks']),summary=summarize(r['tasks']),stage_wall_seconds=time.perf_counter()-st,stage_client_cpu_seconds=time.process_time()-cpu)
    if 'b' in locals():r['client_process_resources']=b.tm.process_resources()
    a.download.mkdir(parents=True,exist_ok=True);p=a.download/(NAME+'_SAFE_RESULT_'+uuid.uuid4().hex[:12]+'.zip')
    with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',enc(r))
    print('STATUS='+r['status']);print('STOP='+str(r.get('stop','NONE')));print('TERMINAL_COUNT='+str(r['terminal_count']));print('GRADED_COUNT='+str(r['graded_count']));print('SAFE_RESULT='+str(p)+' SHA256='+sha(p.read_bytes()));return 0 if r['status'].startswith('V45_CLAUDE_54_') else 45
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--wp2',type=P,required=True);p.add_argument('--download',type=P,required=True);raise SystemExit(main(p.parse_args()))
