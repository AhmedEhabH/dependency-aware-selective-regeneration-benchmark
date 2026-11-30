import argparse,hashlib,json,os,pathlib,shutil,subprocess,sys,time,zipfile,uuid
from pathlib import Path
from wire import EXPECTED,validate
HERE=Path(__file__).resolve().parent; NAME='T11_DJ13658_FIRST_RMCSS_REPAIR_V12_20261124'; TASK='django__django-13658'; PARENT='0773837e15bb632afffb6848a58c59a791008fa1'; TREE='b2891298b75e864c23de86c20b74ea440f690744'; LANE='sha256:d992cc33ef83cacbc16291c1179a30f78520e437fceea3ae45e393d0d7068d33'; EVAL='sha256:73b866dca1bd1098fe076dc5f0ce40e11aee0d10fced97ec75d9422e3b06a393'; DIGEST='swebench/sweb.eval.x86_64.django_1776_django-13658@sha256:eb867897d1362f64efd96d65ec1decc1d3783f433a59e74885bb5e92f6737cd9'
def need(v,msg):
    if not v:raise RuntimeError('STOP_'+msg)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def put(p,j):
    with p.open('x',encoding='utf8') as f:json.dump(j,f,indent=2,sort_keys=True);f.flush();os.fsync(f.fileno())
def cmd(args,timeout=180,key=False):
    env=dict(os.environ,GIT_NO_REPLACE_OBJECTS='1',GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0');
    if not key:env.pop('OPENROUTER_API_KEY',None)
    return subprocess.run([str(x) for x in args],capture_output=True,timeout=timeout,env=env)
def checked(args,tag):
    p=cmd(args);need(p.returncode==0,tag);return p.stdout.decode('utf8','replace').strip()
def mount(p,d,ro=True):return ['--mount',f'type=bind,source={p.resolve()},target={d}'+(',readonly' if ro else '')]
def base(network='none',memory='6g'):
    return ['docker','--context','desktop-linux','run','--rm','--pull','never','--network',network,'--memory',memory,'--cpus','4','--pids-limit','2048','--cap-drop','ALL','--security-opt','no-new-privileges']
def setup(wp):
    need(sha(HERE/'V11_SAFE.zip')=='729071ed1d9555edbe23c784370a51b072dd3895dfe5eddb5881286de9fe728e','V11_PIN')
    with zipfile.ZipFile(HERE/'V11_SAFE.zip') as z:
        r=json.loads(z.read('REPORT.json'));scope=json.loads(z.read('RMCSS_SCOPE_CARD.json'));need(z.read('generator_sources/generate.py')==(HERE/'generate.py').read_bytes(),'GENERATOR_PIN')
    need(r['historical_controls_valid'] and r['historical_bm25_regrade_resolved'],'HISTORICAL_CONTROLS')
    old=wp/'audit_results'/'T11_DJ13658_REPAIR_REQUEST_SEAL_V11_20261124'/'34b6145e99e7';req=old/'dry'/'RMCSS'/'request.json';validate(req.read_bytes())
    need(sha(old/'inputs'/'RMCSS.txt')=='008a14f5888e3eefd0ed9fe585e784e2e31626959665b04941bcc3ed61b4609e','SCOPE_PIN');need(sha(old/'inputs'/'request.txt')==scope['issue_sha256'],'ISSUE_PIN');need(sha(old/'code'/'provider.json')==r['generator_source_hashes']['provider.json'],'PROVIDER_PIN')
    repo=wp/'runs'/'T11_DJ13658_SOURCE_PARENT_V1_20261123';need(checked(['git','-C',repo,'rev-parse','HEAD'],'GIT')==PARENT,'PARENT');need(checked(['git','-C',repo,'rev-parse','HEAD^{tree}'],'GIT')==TREE,'TREE')
    for f in scope['files']:need(sha(repo/f['path'])==f['sha256'],'SOURCE_DRIFT')
    for im in (LANE,EVAL):
        x=json.loads(checked(['docker','--context','desktop-linux','image','inspect',im],'IMAGE_MISSING'))[0];need(x['Id']==im,'IMAGE_DRIFT')
        if im==EVAL:need(DIGEST in x['RepoDigests'],'DIGEST_DRIFT')
    priv=wp/'swe_lane_work_private'/'evalonly';ev=priv/TASK/'eval.sh';rows=priv/'EVAL_ROWS.json';need(ev.is_file() and rows.is_file(),'EVAL_INPUT_MISSING')
    lane=wp/'swe_lane_work';need(sha(lane/'LANE_MANIFEST.json')=='9a24200e5f9be41a4a31fc2d46b6415c9c1f04c8679e66a014630c74ba7df650','MANIFEST_DRIFT');need(sha(lane/'runs'/'live'/'C-BM25'/TASK/'attempt.json')==r['historical_bm25']['attempt_file_sha256'],'BASELINE_DRIFT')
    return r,scope,old,req,repo,ev,rows

def main():
    a=argparse.ArgumentParser();a.add_argument('--wp2',type=Path,required=True);a.add_argument('--download',type=Path,required=True);a.add_argument('phase',choices=['preflight','dispatch','finish']);a=a.parse_args();root=a.wp2/'audit_results'/NAME;root.mkdir(parents=True,exist_ok=True);wire=root/'wire';wire.mkdir(exist_ok=True)
    if a.phase=='preflight':
        need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_IN_PREFLIGHT');setup(a.wp2);print('PREFLIGHT=PASS; SEALED_REQUEST='+EXPECTED);print('PRIOR_DISPATCH='+str((root/'ATTEMPT_LOCK.json').exists()));return 0
    if a.phase=='dispatch':
        r,s,old,req,repo,ev,rows=setup(a.wp2);need(os.environ.get('OPENROUTER_API_KEY'),'NO_KEY');need(not any(wire.iterdir()),'WIRE_NOT_EMPTY');need(not (root/'ATTEMPT_LOCK.json').exists(),'PRIOR_ATTEMPT_NO_REPLAY')
        inp=root/'sealed';inp.mkdir(exist_ok=True);p=inp/'request.json';
        if not p.exists():shutil.copyfile(req,p)
        validate(p.read_bytes());put(root/'ATTEMPT_LOCK.json',{'request_sha256':EXPECTED,'maximum_posts':1,'state':'AUTHORIZED_DISPATCH_NO_REPLAY','eval_script_sha256':sha(ev),'eval_rows_sha256':sha(rows)})
        # Only wire.py and the sealed payload enter the network-enabled container.
        try:
            q=cmd(base('bridge')+['-e','OPENROUTER_API_KEY']+mount(HERE/'wire.py','/h/wire.py')+mount(inp,'/input')+mount(wire,'/output',False)+[LANE,'python','/h/wire.py'],timeout=660,key=True);print('DISPATCH_CONTAINER_EXIT='+str(q.returncode))
        except Exception as e:print('DISPATCH_REVIEW='+type(e).__name__)
        return 0
    need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_IN_FINISH');report={'task':TASK,'status':'STOP_REVIEW','confirmatory':False,'request_sha256':EXPECTED,'embedding_posts':0,'new_model_posts':None,'repair_e2e':'NOT_RUN','historical_bm25':{'resolved':True,'f2p_pass':1,'p2p_pass':181,'total_tokens':16852,'cost':0.0052124},'sip_cost_usd':0.0040762}
    try:
        r,scope,old,req,repo,ev,rows=setup(a.wp2);lock=read(root/'ATTEMPT_LOCK.json');need(lock['request_sha256']==EXPECTED and sha(ev)==lock['eval_script_sha256'] and sha(rows)==lock['eval_rows_sha256'],'EVAL_INPUT_DRIFT');report['new_model_posts']=1 if (wire/'DISPATCH_STARTED.json').exists() else None
        tr=read(wire/'transport.json');report['transport']=tr;need(tr.get('http_status')==200,'HTTP_OR_TRANSPORT');need(sha(wire/'raw_response.json')==tr['response_sha256'],'RESPONSE_DRIFT');obj=read(wire/'raw_response.json');choice=obj['choices'][0];u=obj.get('usage') or {};report['usage']={k:u[k] for k in ('prompt_tokens','completion_tokens','total_tokens','cost','completion_tokens_details','prompt_tokens_details') if k in u};report['served_model']=obj.get('model');report['provider']=obj.get('provider');report['finish_reason']=choice.get('finish_reason');need(choice.get('finish_reason')!='length','TRUNCATED');need(isinstance(choice['message'].get('content'),str),'NO_CONTENT')
        # Original parser/apply unchanged; offline stub uses exact returned content, no additional call.
        stub=root/'stub';stub.mkdir(exist_ok=True);text=stub/'raw_text.txt';b=choice['message']['content'].encode('utf8')
        if not text.exists():text.write_bytes(b)
        need(text.read_bytes()==b,'STUB_DRIFT');parsed=root/'parsed'
        if not parsed.exists():
            parsed.mkdir()
            p=cmd(base()+mount(HERE/'generate.py','/h/generate.py')+mount(old/'code'/'provider.json','/h/provider.json')+mount(old/'inputs'/'request.txt','/inputs/request.txt')+mount(old/'inputs'/'RMCSS.txt','/inputs/scope.txt')+mount(repo,'/repo')+mount(stub,'/stub')+mount(parsed,'/output',False)+[LANE,'python','/h/generate.py','--repo','/repo','--request','/inputs/request.txt','--scope','/inputs/scope.txt','--out','/output','--model','qwen/qwen3-coder','--max-output-tokens','16384','--max-prompt-chars','800000','--instance-id',TASK,'--extra-body-json','/h/provider.json','--expect-request-sha256',EXPECTED,'--stub-response','/stub/raw_text.txt'],timeout=300);report['parser_exit']=p.returncode
        att=read(parsed/'attempt.json');need(att['request_sha256']==EXPECTED and att['posts']==0 and att['parent_sha']==PARENT,'PARSER_CONTRACT');report['patch_status']=att['status'];report['denied_count']=len(att['denied_out_of_scope_edits']);report['need_file_count']=len(att['need_file_requests']);report['files_changed']=att['files_changed'];report['patch_sha256']=att['patch_sha256'];need(att['status']=='PATCH_READY','MODEL_'+att['status']);need(set(att['files_changed'])<=set(f['path'] for f in scope['files']) and not att['denied_out_of_scope_edits'],'SCOPE_DENIAL');patch=parsed/'patch.diff';need(sha(patch)==att['patch_sha256'],'PATCH_DRIFT')
        logs=root/'logs';logs.mkdir(exist_ok=True);log=logs/'RMCSS.log';timing=root/'eval_timing.json'
        if not log.exists():
            inner='cd /testbed || exit 97; test "$(git rev-parse HEAD)" = '+PARENT+' || { echo V12_INFRA_ERROR; exit 97; }; git apply -v /tmp/patch.diff || { echo ">>>>> Patch Apply Failed"; exit 0; }; timeout 1800 bash /eval/eval.sh; rc=$?; if [ "$rc" -eq 124 ]; then echo ">>>>> Tests Timed Out"; elif [ "$rc" -ne 0 ]; then echo ">>>>> Tests Errored"; fi'
            t=time.monotonic();q=cmd(base(memory='8g')+mount(patch,'/tmp/patch.diff')+mount(ev,'/eval/eval.sh')+[EVAL,'/bin/bash','-c',inner],timeout=1860);log.write_bytes(q.stdout+b'\n'+q.stderr);put(timing,{'wall_sec':time.monotonic()-t,'container_exit':q.returncode,'log_sha256':sha(log)})
        report['evaluation_timing']=read(timing);need(sha(log)==report['evaluation_timing']['log_sha256'],'LOG_DRIFT');need(report['evaluation_timing']['container_exit']==0,'EVALUATOR_EXIT');q=cmd(base()+mount(HERE/'grade.py','/h/grade.py')+mount(rows,'/private/EVAL_ROWS.json')+mount(logs,'/logs')+[LANE,'python','/h/grade.py']);need(q.returncode==0,'GRADE_EXIT');grade=json.loads(q.stdout.decode().splitlines()[-1]);report['grade']=grade;need(grade['status']=='GRADED','GRADE_REVIEW');report['repair_e2e']='EXECUTED';report['status']='RESOLVED' if grade['resolved'] else 'UNRESOLVED';report['correctness_vs_bm25']='TIE' if grade['resolved'] else 'LOSS'
    except Exception as e:
        report['stop']=str(e) if str(e).startswith('STOP_') else type(e).__name__
        if report['stop'] in ('STOP_MODEL_INVALID_FORMAT','STOP_MODEL_NO_EDITS','STOP_MODEL_EMPTY_PATCH','STOP_MODEL_EDIT_APPLY_FAILED','STOP_MODEL_BAD_PATH','STOP_TRUNCATED','STOP_NO_CONTENT','STOP_SCOPE_DENIAL'):
            report['status']='NONTESTABLE_REPAIR_FAILURE';report['correctness_vs_bm25']='LOSS';report['repair_e2e']='GENERATION_ATTEMPTED_TESTS_NOT_RUN'
    u=report.get('usage',{});cost=u.get('cost');tokens=u.get('total_tokens')
    if isinstance(cost,(int,float)):
        report['repair_cost_saving_pct']=100*(1-cost/.0052124);report['sip_plus_repair_cost_lower_bound']=cost+.0040762;report['warm_cost_saving_upper_bound_pct']=100*(1-(cost+.0040762)/.0052124)
    if isinstance(tokens,(int,float)):report['repair_token_saving_pct']=100*(1-tokens/16852)
    suffix=uuid.uuid4().hex[:12];dest=a.download/f'{NAME}_SAFE_RESULT_{suffix}.zip';b=json.dumps(report,indent=2,sort_keys=True).encode();(root/f'REPORT_{suffix}.json').write_bytes(b)
    with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('REPORT.json',b)
    print('SAFE_RESULT='+str(dest)+' SHA256='+sha(dest));print(b.decode());return 0 if report['status'] in ('RESOLVED','UNRESOLVED') else 23
if __name__=='__main__':sys.exit(main())
