"""Container-only replay of original parser against already saved model content."""
import json, pathlib, subprocess, sys, os
p=pathlib.Path
assert not os.environ.get('OPENROUTER_API_KEY')
plan=json.loads(p('/audit/PARSE_PLAN.json').read_bytes())
for e in plan:
 k=e['slot']; out=p('/audit')/k/'replay';out.parent.mkdir(exist_ok=True)
 args=[sys.executable,'-B','/h/generate.py','--repo','/repo','--request','/input/request.txt','--scope',f'/scopes/{k}.txt','--out',str(out),'--model',e['wire_model'],'--max-output-tokens','16384','--max-prompt-chars','800000','--instance-id',e['instance_id'],'--extra-body-json',f'/configs/{k}.json','--expect-request-sha256',e['request_sha256'],'--stub-response',f'/replies/{k}.txt']
 q=subprocess.run(args,capture_output=True,timeout=300)
 (out.parent/'replay.log').write_bytes(q.stdout+b'\n'+q.stderr)
 (out.parent/'exit.json').write_text(json.dumps({'exit':q.returncode}),encoding='utf8')
