"""Evaluator custody only. No gold scope exported to non-oracle lane."""
import json,hashlib,pathlib
from datasets import load_dataset
from swebench.harness.test_spec.test_spec import make_test_spec
P=pathlib.Path
r=json.loads(P('/roster.json').read_bytes());out=P('/output')
assert not any(out.iterdir())
ds=load_dataset(r['dataset'],revision=r['revision'],split='test',token=False)
assert len(ds)==500
wanted={t['instance_id']:t for t in r['tasks']};rows={}
for row in ds:
 i=row['instance_id']
 if i in wanted:
  assert i not in rows and row['base_commit']==wanted[i]['base_commit'] and hashlib.sha256(row['problem_statement'].encode()).hexdigest()==wanted[i]['issue_sha256']
  rows[i]=row
assert set(rows)==set(wanted)
meta=[]
for i in wanted:
 row=rows[i];spec=make_test_spec(row,namespace='swebench');d=out/i;d.mkdir()
 (d/'eval.sh').write_bytes(spec.eval_script.encode());(d/'gold.diff').write_bytes(row['patch'].encode());(d/'row.json').write_text(json.dumps(row),encoding='utf8')
 meta.append({'instance_id':i,'image':spec.instance_image_key,'f2p_total':len(json.loads(row['FAIL_TO_PASS'])),'p2p_total':len(json.loads(row['PASS_TO_PASS'])),'hashes':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in d.iterdir()}})
(out/'EVAL_MANIFEST.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
