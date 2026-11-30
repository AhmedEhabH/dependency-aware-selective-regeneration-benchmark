"""Offline evaluator recovery: zero API capability; all artifacts in a fresh run directory."""
import argparse,hashlib,json,os,pathlib,re,subprocess,time,uuid,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
TASK='django__django-13658'; PARENT='0773837e15bb632afffb6848a58c59a791008fa1'; TREE='b2891298b75e864c23de86c20b74ea440f690744'
LANE='sha256:d992cc33ef83cacbc16291c1179a30f78520e437fceea3ae45e393d0d7068d33'; EVAL='sha256:73b866dca1bd1098fe076dc5f0ce40e11aee0d10fced97ec75d9422e3b06a393'
DIGEST='swebench/sweb.eval.x86_64.django_1776_django-13658@sha256:eb867897d1362f64efd96d65ec1decc1d3783f433a59e74885bb5e92f6737cd9'
REQ='507c9d505a8414b991390c0be6de4b06fe2f7ba133b3d79dfb29ccb953fe5a3a'; PATCH='70c009960e966f9e7f83b4d2f8e259f846aa5b994de5fb215c60e02acf0b4518'; RESPONSE='b7740b375f1e8512ed64f406f97f07857b759fb35202827574ac793984bbed8f'
NAME='T11_DJ13658_OFFLINE_EVAL_RECOVERY_V13_20261124'
def need(v,why):
    if not v: raise RuntimeError('STOP_'+why)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def pin(p,expected,tag):need(sha(p)==expected,tag)
def cmd(args,timeout=180):
    env=dict(os.environ,GIT_NO_REPLACE_OBJECTS='1',GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0');env.pop('OPENROUTER_API_KEY',None)
    return subprocess.run([str(x) for x in args],capture_output=True,timeout=timeout,env=env)
def checked(args,tag):
    q=cmd(args);need(q.returncode==0,tag);return q.stdout.decode('utf8','replace').strip()
def mount(p,d):return ['--mount',f'type=bind,source={p.resolve()},target={d},readonly']
def base(memory='8g'):
    return ['docker','--context','desktop-linux','run','--rm','--pull','never','--network','none','--memory',memory,'--cpus','4','--pids-limit','2048','--cap-drop','ALL','--security-opt','no-new-privileges']
def flags(s):
    return {'v12_infra_marker':'V12_INFRA_ERROR' in s,'dubious_ownership':'dubious ownership' in s.lower(),'not_git_repository':'not a git repository' in s.lower(),'testbed_missing':'/testbed' in s and ('No such file' in s or 'cannot cd' in s),'permission_denied':'permission denied' in s.lower()}
def log_summary(s):
    out={'initial_head':None,'initial_tree':None,'local_parent_import':'V13_LOCAL_PARENT_IMPORT_REQUIRED' in s,'ephemeral_parent_reset':'V13_EPHEMERAL_PARENT_RESET' in s,'parent_verified':'V13_PARENT_VERIFIED' in s,'patch_stage_complete':'V13_PATCH_STAGE_COMPLETE' in s,'eval_started':'V13_EVAL_SCRIPT_STARTED' in s,'eval_complete':'V13_EVAL_SCRIPT_COMPLETE' in s,'test_output_start':'>>>>> Start Test Output' in s,'test_output_end':'>>>>> End Test Output' in s,'infra_error':None,'script_exit':None}
    for key,pat in [('initial_head',r'^V13_INITIAL_HEAD=([a-f0-9]{40})$'),('initial_tree',r'^V13_INITIAL_TREE=([a-f0-9]{40})$'),('infra_error',r'^V13_INFRA_ERROR:([A-Z_]+)$'),('script_exit',r'^V13_EVAL_SCRIPT_EXIT=([0-9]+)$')]:
        m=re.search(pat,s,re.M)
        if m:out[key]=int(m[1]) if key=='script_exit' else m[1]
    return out

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--wp2',type=Path,required=True);ap.add_argument('--download',type=Path,required=True);a=ap.parse_args()
    need(not os.environ.get('OPENROUTER_API_KEY'),'API_KEY_PRESENT')
    rid=uuid.uuid4().hex[:12];out=a.wp2/'audit_results'/NAME/rid;out.mkdir(parents=True);logs=out/'logs';logs.mkdir();report={'task':TASK,'new_model_posts':0,'embedding_posts':0,'original_v12_model_posts':1,'confirmatory':False,'repair_e2e':'NOT_RUN','status':'STOP_REVIEW','evaluations':{}}
    try:
        pin(HERE/'V12_SAFE.zip','bd80a248091851a3faa40c5d517c5bfa79471c03cdd86de2eef7a5b392977fe3','V12_SAFE');pin(HERE/'V11_SAFE.zip','729071ed1d9555edbe23c784370a51b072dd3895dfe5eddb5881286de9fe728e','V11_SAFE')
        with zipfile.ZipFile(HERE/'V12_SAFE.zip') as z:v12=json.loads(z.read('REPORT.json'))
        with zipfile.ZipFile(HERE/'V11_SAFE.zip') as z:v11=json.loads(z.read('REPORT.json'));scope=json.loads(z.read('RMCSS_SCOPE_CARD.json'))
        need(v12['patch_status']=='PATCH_READY' and v12['evaluation_timing']['container_exit']==97 and v12['new_model_posts']==1,'V12_STATE')
        root=a.wp2/'audit_results'/'T11_DJ13658_FIRST_RMCSS_REPAIR_V12_20261124';lock=read(root/'ATTEMPT_LOCK.json');need(lock['request_sha256']==REQ and lock['maximum_posts']==1,'LOCK')
        pin(root/'sealed'/'request.json',REQ,'SEALED_REQUEST');pin(root/'wire'/'raw_response.json',RESPONSE,'RESPONSE');tr=read(root/'wire'/'transport.json');need(tr['response_sha256']==RESPONSE and tr['http_status']==200,'TRANSPORT');need(read(root/'wire'/'DISPATCH_STARTED.json')['request_sha256']==REQ,'DISPATCH_RECEIPT')
        obj=read(root/'wire'/'raw_response.json');choice=obj['choices'][0];need(obj['model']=='qwen/qwen3-coder' and obj['provider']=='DeepInfra' and choice['finish_reason']=='stop','MODEL_ID');need((root/'stub'/'raw_text.txt').read_bytes()==choice['message']['content'].encode('utf8'),'STUB_DRIFT')
        att=read(root/'parsed'/'attempt.json');need(att['request_sha256']==REQ and att['parent_sha']==PARENT and att['posts']==0 and att['status']=='PATCH_READY' and att['patch_sha256']==PATCH and not att['denied_out_of_scope_edits'] and set(att['files_changed'])<=set(f['path'] for f in scope['files']),'PARSER_CONTRACT');rm=root/'parsed'/'patch.diff';pin(rm,PATCH,'PATCH')
        oldlog=root/'logs'/'RMCSS.log';pin(oldlog,v12['evaluation_timing']['log_sha256'],'OLD_LOG');need(read(root/'eval_timing.json')==v12['evaluation_timing'],'OLD_TIMING');report['v12_diagnostics']=flags(oldlog.read_text(encoding='utf-8-sig',errors='replace'))
        repo=a.wp2/'runs'/'T11_DJ13658_SOURCE_PARENT_V1_20261123';need(checked(['git','-C',repo,'rev-parse','HEAD'],'PARENT_REPO')==PARENT,'PARENT');need(checked(['git','-C',repo,'rev-parse','HEAD^{tree}'],'PARENT_TREE')==TREE,'TREE')
        for f in scope['files']:pin(repo/f['path'],f['sha256'],'SOURCE_DRIFT')
        for im in (LANE,EVAL):
            x=json.loads(checked(['docker','--context','desktop-linux','image','inspect',im],'IMAGE_MISSING'))[0];need(x['Id']==im,'IMAGE_ID');need(im!=EVAL or DIGEST in x['RepoDigests'],'IMAGE_DIGEST')
        priv=a.wp2/'swe_lane_work_private'/'evalonly';ev=priv/TASK/'eval.sh';rows=priv/'EVAL_ROWS.json';pin(ev,lock['eval_script_sha256'],'EVAL_SCRIPT');pin(rows,lock['eval_rows_sha256'],'EVAL_ROWS')
        lane=a.wp2/'swe_lane_work';pin(lane/'LANE_MANIFEST.json','9a24200e5f9be41a4a31fc2d46b6415c9c1f04c8679e66a014630c74ba7df650','LANE_MANIFEST');bmroot=lane/'runs'/'live'/'C-BM25'/TASK;pin(bmroot/'attempt.json',v11['historical_bm25']['attempt_file_sha256'],'BM25_ATTEMPT');bmatt=read(bmroot/'attempt.json');need(bmatt['status']=='PATCH_READY' and bmatt['request_sha256']==v11['historical_bm25']['request_sha256'],'BM25_CONTRACT');bm=bmroot/'patch.diff';pin(bm,bmatt['patch_sha256'],'BM25_PATCH')
        empty=out/'empty.diff';empty.write_bytes(b'');gold=priv/TASK/'gold.diff';need(gold.is_file() and gold.stat().st_size>0,'REFERENCE_PATCH_MISSING')
        report['input_pins']={'rmcss_patch':PATCH,'bm25_patch':sha(bm),'reference_patch_evaluator_only':sha(gold),'eval_script':sha(ev),'eval_rows':sha(rows),'image_id':EVAL,'image_digest':DIGEST}
        report['usage']=v12['usage'];report['historical_bm25']=v12['historical_bm25'];report['repair_cost_saving_pct']=v12['repair_cost_saving_pct'];report['repair_token_saving_pct']=v12['repair_token_saving_pct'];report['sip_plus_repair_cost_lower_bound']=v12['sip_plus_repair_cost_lower_bound'];report['warm_cost_saving_upper_bound_pct']=v12['warm_cost_saving_upper_bound_pct']
        print('PREFLIGHT=PASS; V12 PATCH VERIFIED; NEW API POSTS=0',flush=True)
        # Four fixed, fresh evaluator runs. The gold patch is never sent to a generator.
        for mode,patch in [('PARENT',empty),('REFERENCE',gold),('BM25',bm),('RMCSS',rm)]:
            print('OFFLINE_EVALUATION='+mode,flush=True);t=time.monotonic()
            q=cmd(base()+mount(HERE/'evaluate.sh','/h/evaluate.sh')+mount(repo,'/parent')+mount(patch,'/tmp/patch.diff')+mount(ev,'/eval/eval.sh')+[EVAL,'/bin/bash','/h/evaluate.sh'],timeout=1900)
            log=logs/(mode+'.log');log.write_bytes(q.stdout+b'\n'+q.stderr);s=log.read_text(encoding='utf8',errors='replace');d=log_summary(s);d.update(container_exit=q.returncode,wall_sec=time.monotonic()-t,log_sha256=sha(log));report['evaluations'][mode]=d;print(json.dumps(d),flush=True)
            need(q.returncode==0 and d['parent_verified'] and d['eval_complete'] and d['test_output_start'] and d['test_output_end'],'EVALUATION_INFRA_'+mode)
        q=cmd(base('6g')+mount(HERE/'grade_v13.py','/h/grade.py')+mount(rows,'/private/EVAL_ROWS.json')+mount(logs,'/logs')+[LANE,'python','/h/grade.py']);(out/'grader.log').write_bytes(q.stdout+b'\n'+q.stderr);need(q.returncode==0,'GRADER_EXIT');grades=json.loads(q.stdout.decode().splitlines()[-1]);report['grades']=grades
        controls=(grades['PARENT']['f2p_pass']==0 and grades['PARENT']['p2p_pass']==181 and not grades['PARENT']['resolved'] and grades['REFERENCE']['resolved'] and grades['REFERENCE']['f2p_pass']==1 and grades['REFERENCE']['p2p_pass']==181)
        report['fresh_controls_valid']=controls;need(controls,'CONTROLS');report['historical_bm25_reproduced']=grades['BM25']['resolved'] and grades['BM25']['f2p_pass']==1 and grades['BM25']['p2p_pass']==181;need(report['historical_bm25_reproduced'],'BM25_REPLAY_DRIFT')
        report['repair_e2e']='EXECUTED';report['status']='RESOLVED' if grades['RMCSS']['resolved'] else 'UNRESOLVED';report['correctness_vs_bm25']='TIE' if grades['RMCSS']['resolved'] else 'LOSS'
    except Exception as e:report['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
    report['local_private_artifacts']=str(out);b=json.dumps(report,indent=2,sort_keys=True).encode();(out/'REPORT.json').write_bytes(b);dest=a.download/f'{NAME}_SAFE_RESULT_{rid}.zip'
    with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',b)
    print('SAFE_RESULT='+str(dest)+' SHA256='+sha(dest));print(b.decode());return 0 if report['status'] in ('RESOLVED','UNRESOLVED') else 23
if __name__=='__main__':raise SystemExit(main())
