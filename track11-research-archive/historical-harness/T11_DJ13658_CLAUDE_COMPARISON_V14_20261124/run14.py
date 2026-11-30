"""Fixed three-arm development comparison; no generation retries, immutable prior artifacts."""
import argparse,hashlib,json,os,shutil,subprocess,time,uuid,zipfile,sys
from pathlib import Path
from contract import MODEL,PROVIDER,ARMS,convert,validate,encode,sha_bytes
import run_v13 as v
HERE=Path(__file__).resolve().parent
NAME='T11_DJ13658_CLAUDE_COMPARISON_V14_20261124'
TASK=v.TASK;PARENT=v.PARENT;TREE=v.TREE;LANE=v.LANE;EVAL=v.EVAL
need=v.need;sha=v.sha;read=v.read;pin=v.pin;cmd=v.cmd;checked=v.checked
V11='729071ed1d9555edbe23c784370a51b072dd3895dfe5eddb5881286de9fe728e'
V13='71f315134d3a00c85f15b34087995043befbcc6d075543d47ee572bfa3fe2185'
GEN='573cedc079b43471a4a317f9063abf419ef2ce07b511fd9f083f89c9eca62f30'
ISSUE='764f9340434a4ec85588c26979702eceac011b8e753ca0165b78bbdefae98bb5'
QWEN_BM='0781e33076ee9cc7a32bd60d2d8702daaf40b0d6843b599fdec845bca23b5dd3'
QWEN_RM=v.REQ
SIP=.0040762

def put(p,b):
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def ensure(p,b):
    if not p.exists():put(p,b)
    need(p.read_bytes()==b,'ARTIFACT_DRIFT')
def mount(p,d,ro=True):return ['--mount',f'type=bind,source={p.resolve()},target={d}'+(',readonly' if ro else '')]
def base(network='none',memory='6g'):
    return ['docker','--context','desktop-linux','run','--rm','--pull','never','--network',network,'--memory',memory,'--cpus','4','--pids-limit','2048','--cap-drop','ALL','--security-opt','no-new-privileges']
def safe_report(a,report):
    tag=uuid.uuid4().hex[:12];b=json.dumps(report,indent=2,sort_keys=True).encode();out=a.download/f'{NAME}_SAFE_RESULT_{tag}.zip'
    with zipfile.ZipFile(out,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',b)
    print('SAFE_RESULT='+str(out)+' SHA256='+sha(out),flush=True);print(b.decode(),flush=True)
def common(wp):
    pin(HERE/'V11_SAFE.zip',V11,'V11');pin(HERE/'V13_SAFE.zip',V13,'V13');pin(HERE/'generate.py',GEN,'GENERATOR')
    with zipfile.ZipFile(HERE/'V11_SAFE.zip') as z:r11=json.loads(z.read('REPORT.json'));cards={k:json.loads(z.read(k+'_SCOPE_CARD.json')) for k in ('BM25','RMCSS')}
    with zipfile.ZipFile(HERE/'V13_SAFE.zip') as z:r13=json.loads(z.read('REPORT.json'))
    need(r13['status']=='RESOLVED' and r13['fresh_controls_valid'] and r13['historical_bm25_reproduced'],'V13_CONTROLS')
    # The coordinator verifies evaluator input hashes only; nothing is mounted in dispatch.
    prior=wp/'audit_results'/'T11_DJ13658_REPAIR_REQUEST_SEAL_V11_20261124'/'34b6145e99e7';repo=wp/'runs'/'T11_DJ13658_SOURCE_PARENT_V1_20261123';lane=wp/'swe_lane_work';priv=wp/'swe_lane_work_private'/'evalonly'
    for name,expected in [('LANE_MANIFEST.json','9a24200e5f9be41a4a31fc2d46b6415c9c1f04c8679e66a014630c74ba7df650'),('REQUEST_HASHES.json','0fb6780545cf5ecefd38d86cc8f74f20cc989822788f0162d9f4f4c6120728cf')]:pin(lane/name,expected,'LANE_RECEIPT')
    need(checked(['git','-C',repo,'rev-parse','HEAD'],'GIT')==PARENT,'PARENT');need(checked(['git','-C',repo,'rev-parse','HEAD^{tree}'],'GIT')==TREE,'TREE')
    for k in ('BM25','RMCSS'):
        for f in cards[k]['files']:pin(repo/f['path'],f['sha256'],'SOURCE_DRIFT')
    pin(prior/'inputs'/'request.txt',ISSUE,'ISSUE');pin(prior/'inputs'/'RMCSS.txt','008a14f5888e3eefd0ed9fe585e784e2e31626959665b04941bcc3ed61b4609e','RM_SCOPE')
    for im in (LANE,EVAL):
        x=json.loads(checked(['docker','--context','desktop-linux','image','inspect',im],'IMAGE'))[0];need(x['Id']==im and (im!=EVAL or v.DIGEST in x['RepoDigests']),'IMAGE_DRIFT')
    ev=priv/TASK/'eval.sh';rows=priv/'EVAL_ROWS.json';need(ev.is_file() and rows.is_file(),'EVAL_INPUT_MISSING');pin(ev,r13['input_pins']['eval_script'],'EVAL_SCRIPT');pin(rows,r13['input_pins']['eval_rows'],'EVAL_ROWS')
    return r11,r13,cards,prior,repo,lane,ev,rows

def dry_args(repo,issue,scope,out,cfg):
    return base()+mount(HERE/'generate.py','/h/generate.py')+mount(cfg,'/h/provider.json')+mount(repo,'/repo')+mount(issue,'/input/request.txt')+mount(scope,'/input/scope.txt')+mount(out,'/output',False)+[LANE,'python','/h/generate.py','--repo','/repo','--request','/input/request.txt','--scope','/input/scope.txt','--out','/output','--model',MODEL,'--max-output-tokens','16384','--max-prompt-chars','800000','--instance-id',TASK,'--extra-body-json','/h/provider.json']

def prepare(wp,root):
    r11,r13,cards,prior,repo,lane,ev,rows=common(wp);root.mkdir(parents=True,exist_ok=True)
    cfg=root/'provider.json';ensure(cfg,encode({'provider':PROVIDER,'usage':{'include':True}}))
    hist=lane/'runs'/'live'/'C-GOLD'/TASK;hmap=read(lane/'REQUEST_HASHES.json');goldhash=hmap[TASK+'|C-GOLD'];pin(hist/'request.json',goldhash,'GOLD_OLD_REQUEST')
    inputs={'BM25':(prior/'dry'/'BM25'/'request.json',QWEN_BM,prior/'inputs'/'BM25.txt'),'RMCSS':(prior/'dry'/'RMCSS'/'request.json',QWEN_RM,prior/'inputs'/'RMCSS.txt'),'GOLD':(hist/'request.json',goldhash,lane/'tasks'/TASK/'scope_C-GOLD.txt')}
    result={};system=None
    for arm in ARMS:
        old,expected,scope=inputs[arm];pin(old,expected,'ORIGINAL_REQUEST_'+arm);orig=read(old);new=convert(orig)
        if system is None:system=new['messages'][0]
        need(new['messages'][0]==system,'SYSTEM_DRIFT');d=root/arm;d.mkdir(exist_ok=True);inp=d/'sealed';inp.mkdir(exist_ok=True);p=inp/'request.json';ensure(p,encode(new));scp=d/'scope.txt';ensure(scp,scope.read_bytes())
        dry=d/'dry';dry.mkdir(exist_ok=True)
        if not (dry/'attempt.json').exists():
            need(not any(dry.iterdir()),'PARTIAL_DRY_'+arm);print('OFFLINE_DRY_RUN='+arm,flush=True);q=cmd(dry_args(repo,prior/'inputs'/'request.txt',scp,dry,cfg)+['--dry-run'],timeout=300);need(q.returncode==0,'DRY_EXIT_'+arm)
        att=read(dry/'attempt.json');need(att['status']=='DRY_RUN_NO_CALL' and att['posts']==0 and att['parent_sha']==PARENT and att['request_sha256']==sha(p),'DRY_CONTRACT_'+arm);need((dry/'request.json').read_bytes()==p.read_bytes(),'REQUEST_REPRODUCTION_'+arm)
        result[arm]={'request_sha256':sha(p),'old_request_sha256':expected,'scope_sha256':sha(scp),'scope_files':len(att['scope']),'prompt_chars':att['prompt_chars'],'oracle_scope':arm=='GOLD','prior_dispatch':(d/'ATTEMPT_LOCK.json').exists()}
        if arm!='GOLD':need(set(att['scope'])=={f['path'] for f in cards[arm]['files']},'SCOPE_DRIFT_'+arm)
    # Authorize the complete fixed arm set; excludes mutable prior-dispatch state.
    seal={k:{n:x for n,x in val.items() if n!='prior_dispatch'} for k,val in result.items()};ensure(root/'SEAL.json',encode(seal));return result

def wire_cmd(args):
    env=dict(os.environ);need(bool(env.get('OPENROUTER_API_KEY')),'NO_KEY');return subprocess.run([str(x) for x in args],capture_output=True,timeout=660,env=env)

def receipt(d,expected):
    pin(d/'sealed'/'request.json',expected,'SEALED');lock=read(d/'ATTEMPT_LOCK.json');need(lock['request_sha256']==expected and lock['maximum_posts']==1,'LOCK');tr=read(d/'wire'/'transport.json');need(read(d/'wire'/'DISPATCH_STARTED.json')['request_sha256']==expected,'DISPATCH_MARKER');need(tr.get('http_status')==200,'HTTP_OR_TRANSPORT');pin(d/'wire'/'raw_response.json',tr['response_sha256'],'RESPONSE');obj=read(d/'wire'/'raw_response.json');need(obj.get('model') in (MODEL,'anthropic/claude-sonnet-5.5'),'SERVED_MODEL');need(obj.get('provider') in ('Claude AWS','Claude Platform on AWS','Claude on AWS','claude-on-aws'),'SERVED_PROVIDER');return tr,obj

def dispatch(wp,root,expected_seal):
    # All requests must be sealed before any call. Never parse/evaluate between calls.
    need(bool(expected_seal),'SEAL_AUTH_MISSING');pin(root/'SEAL.json',expected_seal,'SEAL_AUTH_DRIFT');seal=read(root/'SEAL.json');need(set(seal)==set(ARMS),'SEAL');need(bool(os.environ.get('OPENROUTER_API_KEY')),'NO_KEY')
    for arm in ARMS:
        d=root/arm;p=d/'sealed'/'request.json';pin(p,seal[arm]['request_sha256'],'REQUEST_DRIFT');validate(read(p));pin(d/'scope.txt',seal[arm]['scope_sha256'],'SCOPE_DRIFT')
        if (d/'ATTEMPT_LOCK.json').exists():receipt(d,sha(p))
    for arm in ARMS:
        d=root/arm;p=d/'sealed'/'request.json';expected=sha(p);w=d/'wire';w.mkdir(exist_ok=True)
        if (d/'ATTEMPT_LOCK.json').exists():print('REUSE_EXISTING_RESPONSE='+arm,flush=True);continue
        need(not any(w.iterdir()),'UNEXPECTED_WIRE_CONTENT');put(d/'ATTEMPT_LOCK.json',encode({'request_sha256':expected,'maximum_posts':1,'state':'AUTHORIZED_NO_REPLAY'}));print('DISPATCH='+arm,flush=True)
        q=wire_cmd(base('bridge')+['-e','OPENROUTER_API_KEY']+mount(HERE/'wire14.py','/h/wire14.py')+mount(HERE/'contract.py','/h/contract.py')+mount(d/'sealed','/input')+mount(w,'/output',False)+[LANE,'python','/h/wire14.py',expected]);print('DISPATCH_EXIT='+str(q.returncode),flush=True);need(q.returncode==0,'DISPATCH_EXIT_'+arm);receipt(d,expected)

def finish(wp,root,report):
    need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT');r11,r13,cards,prior,repo,lane,ev,rows=common(wp);pins=r13['input_pins'];pin(ev,pins['eval_script'],'EVAL_SCRIPT');pin(rows,pins['eval_rows'],'EVAL_ROWS');seal=read(root/'SEAL.json')
    for arm in ARMS:
        d=root/arm;rec=report['arms'][arm]={'status':'NOT_DISPATCHED','request_sha256':seal[arm]['request_sha256'],'scope_files':seal[arm]['scope_files'],'prompt_chars':seal[arm]['prompt_chars'],'oracle_scope':arm=='GOLD','attempt_locked':(d/'ATTEMPT_LOCK.json').exists()}
        if not rec['attempt_locked']:continue
        rec['status']='STOP_REVIEW';rec['dispatch_marker_present']=(d/'wire'/'DISPATCH_STARTED.json').exists()
        try:
            expected=rec['request_sha256'];
            if (d/'wire'/'transport.json').is_file():rec['transport']=read(d/'wire'/'transport.json')
            tr,obj=receipt(d,expected);rec['transport']=tr;rec['served_model']=obj['model'];rec['provider']=obj['provider'];choice=obj['choices'][0];rec['finish_reason']=choice.get('finish_reason');u=obj.get('usage') or {};rec['usage']={k:u[k] for k in ('prompt_tokens','completion_tokens','total_tokens','cost','completion_tokens_details','prompt_tokens_details') if k in u}
            if choice.get('finish_reason')=='length' or not isinstance(choice['message'].get('content'),str):rec['status']='TRUNCATED_OR_NO_CONTENT';continue
            stub=d/'stub';stub.mkdir(exist_ok=True);text=stub/'raw_text.txt';ensure(text,choice['message']['content'].encode('utf8'));parsed=d/'parsed';parsed.mkdir(exist_ok=True)
            pin(d/'scope.txt',seal[arm]['scope_sha256'],'SCOPE_DRIFT')
            if not (parsed/'attempt.json').exists():
                need(not any(parsed.iterdir()),'PARTIAL_PARSE')
                args=dry_args(repo,prior/'inputs'/'request.txt',d/'scope.txt',parsed,root/'provider.json');idx=args.index(LANE);args[idx:idx]=mount(text,'/stub/raw_text.txt');q=cmd(args+['--expect-request-sha256',expected,'--stub-response','/stub/raw_text.txt'],timeout=300);rec['parser_exit']=q.returncode
            att=read(parsed/'attempt.json');need(att['request_sha256']==expected and att['parent_sha']==PARENT and att['posts']==0,'PARSER_CONTRACT');rec['patch_status']=att['status'];rec['files_changed_count']=len(att['files_changed']);rec['denied_count']=len(att['denied_out_of_scope_edits']);rec['need_file_count']=len(att['need_file_requests']);rec['patch_sha256']=att['patch_sha256']
            if att['status']!='PATCH_READY':rec['status']=att['status'];continue
            if att['denied_out_of_scope_edits'] or not set(att['files_changed'])<=set(att['scope']):rec['status']='SCOPE_DENIAL';continue
            patch=parsed/'patch.diff';pin(patch,att['patch_sha256'],'PATCH');logs=d/'logs';logs.mkdir(exist_ok=True);log=logs/'CLAUDE.log';timing=d/'eval_timing.json'
            if not timing.exists():
                need(not log.exists(),'PARTIAL_EVALUATION');print('OFFLINE_EVALUATION='+arm,flush=True);t=time.monotonic();q=cmd(base(memory='8g')+mount(HERE/'evaluate.sh','/h/evaluate.sh')+mount(repo,'/parent')+mount(patch,'/tmp/patch.diff')+mount(ev,'/eval/eval.sh')+[EVAL,'/bin/bash','/h/evaluate.sh'],timeout=1900);put(log,q.stdout+b'\n'+q.stderr);summary=v.log_summary(log.read_text(encoding='utf8',errors='replace'));summary.update(container_exit=q.returncode,wall_sec=time.monotonic()-t,log_sha256=sha(log));put(timing,encode(summary))
            summary=read(timing);pin(log,summary['log_sha256'],'LOG_DRIFT');rec['evaluation']=summary;need(summary['container_exit']==0 and summary['parent_verified'] and summary['eval_complete'] and summary['test_output_start'] and summary['test_output_end'],'EVAL_INFRA')
            q=cmd(base()+mount(HERE/'grade14.py','/h/grade.py')+mount(rows,'/private/EVAL_ROWS.json')+mount(logs,'/logs')+[LANE,'python','/h/grade.py']);need(q.returncode==0,'GRADE_EXIT');rec['grade']=json.loads(q.stdout.decode().splitlines()[-1])['CLAUDE'];rec['status']='RESOLVED' if rec['grade']['resolved'] else 'UNRESOLVED'
        except Exception as e:rec['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
    b,r=report['arms']['BM25'],report['arms']['RMCSS'];report['new_dispatch_markers']=sum(bool(x.get('dispatch_marker_present')) for x in report['arms'].values());report['locked_attempts']=sum(x['attempt_locked'] for x in report['arms'].values());report['qwen_historical']={'BM25':{'resolved':True,'total_tokens':16852,'cost':.0052124},'RMCSS':{'resolved':True,'total_tokens':9021,'cost':.0028631},'GOLD':{'status':'INVALID_FORMAT_HISTORICAL'}}
    if all(isinstance(x.get('usage',{}).get('cost'),(int,float)) for x in (b,r)):
        bc=b['usage']['cost'];rc=r['usage']['cost'];report['claude_comparison']={'repair_cost_bm25':bc,'repair_cost_rmcss':rc,'sip_cost':SIP,'sip_plus_repair_lower_bound':rc+SIP,'break_even_selection_budget':bc-rc,'repair_cost_saving_pct':100*(1-rc/bc) if bc else None,'combined_cost_saving_upper_bound_pct':100*(1-(rc+SIP)/bc) if bc else None}
    if all(isinstance(x.get('usage',{}).get('total_tokens'),int) for x in (b,r)) and b['usage']['total_tokens']:
        report.setdefault('claude_comparison',{})['repair_token_saving_pct']=100*(1-r['usage']['total_tokens']/b['usage']['total_tokens'])
    if all(x.get('status') in ('RESOLVED','UNRESOLVED','TRUNCATED_OR_NO_CONTENT','INVALID_FORMAT','NO_EDITS','EMPTY_PATCH','EDIT_APPLY_FAILED','SCOPE_DENIAL','BAD_PATH') for x in report['arms'].values()):report['status']='CLAUDE_DEVELOPMENT_COMPARISON_COMPLETE'
    if all(x.get('grade') for x in (b,r)):
        report.setdefault('claude_comparison',{})['correctness_vs_bm25']='TIE' if b['grade']['resolved']==r['grade']['resolved'] else ('WIN' if r['grade']['resolved'] else 'LOSS')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=Path,required=True);ap.add_argument('--download',type=Path,required=True);ap.add_argument('--expect-seal');ap.add_argument('phase',choices=['preflight','dispatch','finish']);a=ap.parse_args();root=a.wp2/'audit_results'/NAME;report={'task':TASK,'status':'STOP_REVIEW','phase':a.phase,'model':MODEL,'provider_policy':PROVIDER,'maximum_new_posts':3,'embedding_posts':0,'sip_posts':0,'confirmatory':False,'arms':{}}
    try:
        if a.phase=='preflight':
            need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT');report['arms']=prepare(a.wp2,root);report['status']='SEALED';print('PREFLIGHT=PASS; SEAL_SHA256='+sha(root/'SEAL.json'),flush=True)
        elif a.phase=='dispatch':dispatch(a.wp2,root,a.expect_seal);return 0
        else:finish(a.wp2,root,report)
    except Exception as e:report['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
    safe_report(a,report);return 0 if report['status'] in ('SEALED','CLAUDE_DEVELOPMENT_COMPARISON_COMPLETE') else 23
if __name__=='__main__':sys.exit(main())
