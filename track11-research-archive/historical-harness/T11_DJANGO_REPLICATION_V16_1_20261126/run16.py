import argparse,hashlib,json,os,pathlib,subprocess,uuid,zipfile
from freeze_roster import EXCLUDED,sha,encode,REVISION,SEED,rank,N
HERE=pathlib.Path(__file__).resolve().parent
IMAGE='sha256:d992cc33ef83cacbc16291c1179a30f78520e437fceea3ae45e393d0d7068d33'
NAME='T11_DJANGO_REPLICATION_V16_1_20261126'
def need(v,msg):
    if not v:raise RuntimeError('STOP_'+msg)
def verify(r,out):
    need(r['revision']==REVISION and r['seed']==SEED and r['population']==500,'SNAPSHOT')
    need(r['excluded_ids']==list(EXCLUDED),'EXCLUSIONS')
    need(r.get('historical_anchor_verified') is True and r.get('remote_revision_verified') is True,'ANCHOR_OR_REMOTE_PIN')
    e=r['eligible'];t=r['tasks'];ids=[x['instance_id'] for x in e]
    need(len(ids)==len(set(ids))==r['eligible_count'] and not set(ids)&set(EXCLUDED),'ELIGIBLE')
    need(ids==sorted(ids,key=lambda i:(rank(i),i)),'ORDER')
    need(len(t)==N and [x['instance_id'] for x in t]==ids[:N],'SAMPLE')
    for i,x in enumerate(t):
        need(x==dict(position=i+1,**e[i]),'TASK_DRIFT')
        need(sha((out/'inputs'/x['instance_id']/'request.txt').read_bytes())==x['issue_sha256'],'ISSUE_DRIFT')
def main():
    a=argparse.ArgumentParser();a.add_argument('--wp2',type=pathlib.Path,required=True);a.add_argument('--download',type=pathlib.Path,required=True);a=a.parse_args()
    env={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ('API_KEY','TOKEN','SECRET','PASSWORD'))}
    old=a.wp2/'swe_lane_work'/'LANE_MANIFEST.json';need(sha(old.read_bytes())=='9a24200e5f9be41a4a31fc2d46b6415c9c1f04c8679e66a014630c74ba7df650','HISTORICAL_MANIFEST')
    need(set(x['instance_id'] for x in json.loads(old.read_text(encoding='utf-8-sig'))['tasks'])==set(EXCLUDED[:10]),'HISTORICAL_IDS')
    need(not (a.wp2/'audit_results'/'T11_DJANGO_REPLICATION_V16_20261124'/'ROSTER_SEAL.json').exists(),'ORIGINAL_V16_SEAL_EXISTS_REVIEW_NO_RESAMPLE')
    root=a.wp2/'audit_results'/NAME;root.mkdir(parents=True,exist_ok=True);seal=root/'ROSTER_SEAL.json'
    if seal.exists():
        s=json.loads(seal.read_text());out=root/s['run_id'];need(sha((out/'ROSTER.json').read_bytes())==s['roster_sha256'],'SEALED_ROSTER_DRIFT')
    else:
        runid=uuid.uuid4().hex[:12];out=root/runid;out.mkdir()
        # One dataset acquisition container; no model code, key, repo, or evaluator mounts.
        p=subprocess.run(['docker','--context','desktop-linux','run','--rm','--pull','never','--network','bridge','--memory','6g','--cpus','4','--pids-limit','1024','--cap-drop','ALL','--security-opt','no-new-privileges','-e','HF_HUB_DISABLE_IMPLICIT_TOKEN=1','-e','HF_HUB_DISABLE_TELEMETRY=1','--mount',f'type=bind,source={HERE / "freeze_roster.py"},target=/h/freeze_roster.py,readonly','--mount',f'type=bind,source={out},target=/output',IMAGE,'python','-B','/h/freeze_roster.py'],env=env,timeout=900)
        need(p.returncode==0,'DATASET_ACQUISITION');r=json.loads((out/'ROSTER.json').read_text(encoding='utf8'));verify(r,out)
        with seal.open('xb') as f:f.write(encode(dict(run_id=runid,roster_sha256=sha((out/'ROSTER.json').read_bytes()))))
    r=json.loads((out/'ROSTER.json').read_text(encoding='utf8'));verify(r,out)
    report=dict(status='REPLICATION_ROSTER_SEALED',roster_sha256=sha((out/'ROSTER.json').read_bytes()),local_inputs=str(out),population=r['population'],eligible_count=r['eligible_count'],tasks=r['tasks'],new_model_posts=0,new_embedding_posts=0,repair_e2e='NOT_RUN',confirmatory=False,revision=REVISION,seed=SEED,historical_anchor_verified=True,remote_revision_verified=True,additional_exposure_audit='PENDING_BEFORE_ADMISSION')
    dest=a.download/f'{NAME}_SAFE_RESULT_{uuid.uuid4().hex[:12]}.zip'
    with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
        z.write(out/'ROSTER.json','ROSTER.json');z.writestr('REPORT.json',encode(report));z.write(HERE/'PROTOCOL.md','PROTOCOL.md')
    print(json.dumps(report,indent=2));print('SAFE_RESULT='+str(dest)+' SHA256='+sha(dest.read_bytes()))
if __name__=='__main__':main()
