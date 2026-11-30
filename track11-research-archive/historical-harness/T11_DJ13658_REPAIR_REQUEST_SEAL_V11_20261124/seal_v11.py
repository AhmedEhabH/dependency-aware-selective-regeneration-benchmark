"""Read-only host orchestration; isolated network-none Docker dry runs, no POSTs."""
import argparse,ast,csv,hashlib,json,os,re,shutil,subprocess,sys,uuid,zipfile
from pathlib import Path
from preflight_v7 import frozen,scope_card,need,sha,enc,TASK,PARENT,TREE,ISSUE,BM
HERE=Path(__file__).resolve().parent
NAME='T11_DJ13658_REPAIR_REQUEST_SEAL_V11_20261124'
DIGEST='swebench/sweb.eval.x86_64.django_1776_django-13658@sha256:eb867897d1362f64efd96d65ec1decc1d3783f433a59e74885bb5e92f6737cd9'
EVAL_ID='sha256:73b866dca1bd1098fe076dc5f0ce40e11aee0d10fced97ec75d9422e3b06a393'
PINS={'LANE_MANIFEST.json':'9a24200e5f9be41a4a31fc2d46b6415c9c1f04c8679e66a014630c74ba7df650','REQUEST_HASHES.json':'0fb6780545cf5ecefd38d86cc8f74f20cc989822788f0162d9f4f4c6120728cf','EVAL_IMAGES_RECEIPT.json':'ba3cb23c5a0f7fceb6dd76ed4f0491c68363d115bc29f42d0c4560fe7fa47235'}
SOURCE_PINS={'swe_lane/lane.py':'a8b0b23b3e787155389c40733a2c73f8b31be8e59a60024434dfaf943abf4fcd','swe_lane/run_lane.ps1':'ac4c625c077ba7f25b92dc5cf019aaf684632ec744c0c1ff0cb6565ec6716739','swe_lane/lane_resume.py':'23fc7d78cddd9fb6b1bbae8fa350d8dc0468092f0fb3507d46453148871015cb','swe_lane/resume_generate.ps1':'fbeb49284f813315eaedb1e9667e76632fb1a811496cf8699c1fab40c3e2caf4','offline_grade.py':'dcbca6103d5347d5a6b6462b47cd6c89aaee002ab3647c0fe67e111155df61c7','offline_grade_shadow.py':'8942d23121826c69cff141433c4a46355a78714fb1dbd30cd31f889e8937d82e'}
OLD_REQUEST_SHA='0781e33076ee9cc7a32bd60d2d8702daaf40b0d6843b599fdec845bca23b5dd3'
SECRET=re.compile(rb'sk-or-v1-[A-Za-z0-9_-]{18,}|sk-ant-[A-Za-z0-9_-]{18,}|ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{30,}|AKIA[A-Z0-9]{16}|-----BEGIN [^\r\n]*PRIVATE KEY-----')
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,x):p.write_bytes(enc(x))
def cmd(*a,timeout=180):
    env=dict(os.environ,GIT_NO_REPLACE_OBJECTS='1',GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0');env.pop('OPENROUTER_API_KEY',None)
    r=subprocess.run([str(v) for v in a],capture_output=True,env=env,timeout=timeout)
    return r.returncode,r.stdout.decode('utf8','replace').strip(),r.stderr.decode('utf8','replace')
def checked(*a,tag,timeout=180):
    rc,out,_=cmd(*a,timeout=timeout);need(rc==0,tag);return out

def mount(p,dest,ro=True):return ['--mount',f'type=bind,source={p.resolve()},target={dest}'+(',readonly' if ro else '')]
def docker_base():return ['docker','--context','desktop-linux','run','--rm','--pull','never','--network','none','--memory','6g','--cpus','4','--pids-limit','512','--cap-drop','ALL','--security-opt','no-new-privileges','-e','OPENROUTER_API_KEY=']
def stage_source(root,stage,safe):
    # Export only generator and its statically imported local Python modules; no old run data.
    pending=['generate.py'];seen=set();pins={}
    while pending:
        n=pending.pop(0)
        if n in seen:continue
        seen.add(n);p=root/n;need(p.is_file() and not p.is_symlink() and p.stat().st_size<=512000,'GENERATOR_SOURCE_MISSING_OR_UNSAFE')
        b=p.read_bytes();need(not SECRET.search(b) and b'django__django-13658' not in b,'SOURCE_EXPORT_GUARD')
        tree=ast.parse(b,filename=n)
        for node in ast.walk(tree):
            mods=[a.name for a in node.names] if isinstance(node,ast.Import) else [node.module or ''] if isinstance(node,ast.ImportFrom) else []
            for mod in mods:
                first=mod.split('.')[0]
                if first and (root/(first+'.py')).is_file():pending.append(first+'.py')
                if first and (root/first/'__init__.py').is_file():raise RuntimeError('STOP_LOCAL_PACKAGE_REQUIRES_REVIEW')
        (stage/n).write_bytes(b);(safe/n).write_bytes(b);pins[n]=sha(stage/n)
        need(len(seen)<=24,'SOURCE_DEPENDENCY_LIMIT')
    p=root/'provider.json';need(p.is_file(),'PROVIDER_CONFIG_MISSING');cfg=load(p)
    need(isinstance(cfg,dict) and set(cfg)<= {'provider','usage'} and cfg.get('provider')=={'order':['deepinfra/turbo'],'allow_fallbacks':False},'PROVIDER_DRIFT')
    need(not SECRET.search(p.read_bytes()),'PROVIDER_SECRET');shutil.copyfile(p,stage/'provider.json');shutil.copyfile(p,safe/'provider.json');pins['provider.json']=sha(p)
    return pins

def payload(p):
    j=load(p);j=j.get('request',j);need(isinstance(j,dict) and isinstance(j.get('messages'),list),'REQUEST_SCHEMA');return j

def same_contract(a,b):
    need(set(a)==set(b),'REQUEST_KEYS_DRIFT')
    need({k:v for k,v in a.items() if k!='messages'}=={k:v for k,v in b.items() if k!='messages'},'REQUEST_SETTINGS_DRIFT')
    need(len(a['messages'])==len(b['messages'])==2 and [x.get('role') for x in a['messages']]==[x.get('role') for x in b['messages']]==['system','user'],'MESSAGE_ROLE_DRIFT')
    need(a['messages'][0]==b['messages'][0],'SYSTEM_PROMPT_DRIFT')
    need(a['model']=='qwen/qwen3-coder' and a['temperature']==0 and a['max_tokens']==16384 and a['provider']=={'order':['deepinfra/turbo'],'allow_fallbacks':False},'ROUTE_DRIFT')

def usage(att):
    u=att.get('usage') or {};return {k:u[k] for k in ('prompt_tokens','completion_tokens','total_tokens','cost') if isinstance(u.get(k),(int,float))}

def run(wp2,out,safe,r):
    bm,rm,u=frozen();root=wp2/'track11_swe_lane';src=root/'swe_lane';lane=wp2/'swe_lane_work';priv=wp2/'swe_lane_work_private'/'evalonly';repo=wp2/'runs'/'T11_DJ13658_SOURCE_PARENT_V1_20261123';task=lane/'tasks'/TASK
    for rel,h in SOURCE_PINS.items():need(sha(root/rel)==h,'V10_SOURCE_DRIFT')
    for rel,h in PINS.items():need(sha(lane/rel)==h,'HISTORICAL_RECEIPT_DRIFT')
    for args,expected in [(('rev-parse','HEAD'),PARENT),(('rev-parse','HEAD^{tree}'),TREE),(('status','--porcelain'),'')]:need(checked('git','-C',repo,*args,tag='GIT_CHECK')==expected,'PARENT_DRIFT')
    need(sha(task/'request.txt')==ISSUE and sha(task/'scope_C-BM25.txt')==BM,'LEGACY_INPUT_DRIFT')
    for k,scope in [('BM25',bm),('RMCSS',rm)]:
        card=scope_card(scope,u,repo);card['arm']=k;write(safe/(k+'_SCOPE_CARD.json'),card)
    r['scope_cards']={k:sha(safe/(k+'_SCOPE_CARD.json')) for k in ('BM25','RMCSS')}
    laneid=(lane/'LANE_IMAGE_ID.txt').read_text(encoding='utf-8-sig').strip();need(re.fullmatch(r'sha256:[0-9a-f]{64}',laneid),'LANE_IMAGE_PIN')
    need(checked('docker','--context','desktop-linux','image','inspect','--format','{{.Id}}',laneid,tag='LANE_IMAGE_MISSING')==laneid,'LANE_IMAGE_DRIFT')
    ev=json.loads(checked('docker','--context','desktop-linux','image','inspect',EVAL_ID,tag='EVAL_IMAGE_MISSING'))[0];need(ev['Id']==EVAL_ID and DIGEST in ev['RepoDigests'] and ev['Os']=='linux' and ev['Architecture']=='amd64','EVAL_IMAGE_DRIFT')
    r['lane_image_id']=laneid;r['eval_image_id']=EVAL_ID
    code=out/'code';code.mkdir();export=safe/'generator_sources';export.mkdir();r['generator_source_hashes']=stage_source(src,code,export)
    inputs=out/'inputs';inputs.mkdir();shutil.copyfile(task/'request.txt',inputs/'request.txt');shutil.copyfile(task/'scope_C-BM25.txt',inputs/'BM25.txt');(inputs/'RMCSS.txt').write_bytes(('\n'.join(rm)+'\n').encode('utf8'))
    hist=lane/'runs'/'live'/'C-BM25'/TASK;need(sha(hist/'request.json')==OLD_REQUEST_SHA,'HISTORICAL_REQUEST_DRIFT');old=payload(hist/'request.json');oldatt=load(hist/'attempt.json');expected=load(lane/'REQUEST_HASHES.json')[TASK+'|C-BM25'];need(oldatt.get('request_sha256')==expected,'HISTORICAL_ATTEMPT_HASH_DRIFT')
    r['historical_bm25']={'request_sha256':expected,'attempt_status':oldatt.get('status'),'usage':usage(oldatt),'latency_sec':oldatt.get('latency_sec'),'attempt_file_sha256':sha(hist/'attempt.json')}
    dry=out/'dry';dry.mkdir();r['dry_runs']={}
    for arm in ('BM25','RMCSS'):
        print('OFFLINE_DRY_RUN='+arm,flush=True)
        args=docker_base()+mount(code,'/h')+mount(inputs,'/inputs')+mount(repo,'/repo')+mount(dry,'/output',False)+[laneid,'python','/h/generate.py','--repo','/repo','--request','/inputs/request.txt','--scope',f'/inputs/{arm}.txt','--out',f'/output/{arm}','--model','qwen/qwen3-coder','--base-url','https://openrouter.ai/api/v1','--max-output-tokens','16384','--max-prompt-chars','800000','--instance-id',TASK,'--extra-body-json','/h/provider.json','--dry-run']
        rc,stdout,stderr=cmd(*args,timeout=300);d=dry/arm;rec={'exit_code':rc,'stdout_sha256':hashlib.sha256(stdout.encode()).hexdigest(),'stderr_sha256':hashlib.sha256(stderr.encode()).hexdigest()};r['dry_runs'][arm]=rec
        if (d/'attempt.json').is_file():
            att=load(d/'attempt.json');rec.update({k:att.get(k) for k in ('status','request_sha256','prompt_chars','posts')})
        need(rc==0 and (d/'request.json').is_file() and (d/'attempt.json').is_file(),'DRY_RUN_'+arm)
        need(att.get('posts',0)==0 and att.get('status')=='DRY_RUN_NO_CALL','DRY_STATUS_'+arm)
        new=payload(d/'request.json');same_contract(old,new)
        rec['request_file_sha256']=sha(d/'request.json');rec['message_chars']=[len(m.get('content','')) for m in new['messages']]
        if arm=='BM25':need(new==old and att.get('request_sha256')==expected,'HISTORICAL_REQUEST_NOT_REPRODUCED');rec['historical_exact_object_match']=True
        else:
            need(new!=old and att.get('request_sha256')!=expected,'RMCSS_SCOPE_NOT_CHANGED');need(all(p in new['messages'][1]['content'] for p in rm),'RMCSS_PATH_MISSING');rec['scope_input_sha256']=sha(inputs/'RMCSS.txt')
    r['request_seal_status']='NONORACLE_DRY_REQUESTS_SEALED';r['local_private_artifacts']=str(out)
    # Separate evaluator only, after non-oracle request freeze. Never export test names or raw logs.
    print('OFFLINE_HISTORICAL_LOG_GRADING',flush=True)
    logs=lane/'logs';grader=out/'grader';grader.mkdir();shutil.copyfile(HERE/'grade_v11.py',grader/'grade_v11.py')
    rc,stdout,stderr=cmd(*(docker_base()+mount(grader,'/grader')+mount(priv/'EVAL_ROWS.json','/private/EVAL_ROWS.json')+mount(logs,'/logs')+[laneid,'python','/grader/grade_v11.py']),timeout=180)
    r['historical_grade_exit']=rc
    if rc==0:
        g=json.loads(stdout.splitlines()[-1]);r['historical_grades']=g
        p=g.get('PARENT',{});q=g.get('GOLD',{});b=g.get('C-BM25',{})
        r['historical_controls_valid']=p.get('status')=='GRADED_HISTORICAL_LOG' and p.get('f2p_pass')==0 and p.get('f2p_total',0)>0 and p.get('p2p_pass')==p.get('p2p_total') and q.get('resolved') is True
        r['historical_bm25_regrade_resolved']=b.get('resolved')
    r['status']='REQUESTS_SEALED_GENERATOR_REVIEW_PENDING'

def main():
    a=argparse.ArgumentParser();a.add_argument('--wp2',type=Path,required=True);a.add_argument('--download',type=Path,required=True);a=a.parse_args();need(not os.environ.get('OPENROUTER_API_KEY'),'KEY_PRESENT_OFFLINE')
    tag=uuid.uuid4().hex[:12];out=a.wp2/'audit_results'/NAME/tag;out.mkdir(parents=True);safe=out/'safe';safe.mkdir();r={'task':TASK,'status':'STOP_PREFLIGHT','new_model_posts':0,'embedding_posts':0,'repair_e2e':'NOT_RUN','new_behavioral_tests':0,'gold_scope_read_by_generator':False,'gold_patch_read_by_generator':False,'confirmatory':False}
    try:run(a.wp2,out,safe,r)
    except Exception as e:r.update(error_type=type(e).__name__,safe_stop=str(e) if str(e).startswith('STOP_') else 'STOP_REDACTED_RUNTIME_ERROR')
    write(safe/'REPORT.json',r);dest=a.download/f'{NAME}_SAFE_RESULT_{tag}.zip'
    with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(safe.rglob('*')):
            if f.is_file():z.write(f,f.relative_to(safe).as_posix())
    print('SAFE_RESULT='+str(dest)+' SHA256='+sha(dest));print(json.dumps(r,indent=2));return 0 if r['status']=='REQUESTS_SEALED_GENERATOR_REVIEW_PENDING' else 29
if __name__=='__main__':sys.exit(main())
