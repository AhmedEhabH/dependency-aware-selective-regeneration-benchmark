"""Public issue extraction only. No evaluator artefacts exported."""
import json,hashlib,pathlib
from datasets import load_dataset
P=pathlib.Path
r=json.loads(P('/roster.json').read_bytes()); out=P('/output'); assert not any(out.iterdir())
ds=load_dataset(r['dataset'],revision=r['revision'],split='test',token=False).select_columns(['instance_id','repo','base_commit','problem_statement'])
assert len(ds)==500
wanted={x['instance_id']:x for x in r['tasks']};seen=set()
for row in ds:
 i=row['instance_id']
 if i not in wanted:continue
 t=wanted[i];b=row['problem_statement'].encode('utf8');assert i not in seen and row['repo']==t['repo'] and row['base_commit']==t['base_commit'] and hashlib.sha256(b).hexdigest()==t['issue_sha256'];seen.add(i)
 p=out/i;p.mkdir();(p/'request.txt').write_bytes(b)
assert seen==set(wanted)
