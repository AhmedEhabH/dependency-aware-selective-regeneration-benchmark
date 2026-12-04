import unittest,tempfile,subprocess,os,json,sys,shutil
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import preflight53 as v
class Tests(unittest.TestCase):
 def test_source(self):
  with tempfile.TemporaryDirectory() as t:
   wp=Path(t);root=wp/'audit_results'/'T11_V52_RQ3_PROTOCOL_FREEZE'/v.RID;root.mkdir(parents=True);k=wp/'kits'/'T11_V52_RQ3_PROTOCOL_FREEZE';k.mkdir(parents=True)
   rows=[{'instance_id':f'django__django-{i+1}','parent':f'{i+1:040x}','tree':f'{i+100:040x}','ancestor_count':1,'issue_sha256':f'{i+1:064x}'} for i in range(19)];ro={'status':'EXPLORATORY_PLANNING_ONLY','tasks':rows};v.put(root/'PUBLIC_INPUT_ROSTER_LOCAL.json',ro);rh=v.hf(root/'PUBLIC_INPUT_ROSTER_LOCAL.json');(k/'PROTOCOL.md').write_text('fixture');ph=v.hf(k/'PROTOCOL.md');a={'status':'V52_EXPLORATORY_DESIGN_FROZEN_NOT_DISPATCH_AUTHORIZED','authorization':'AUTHORIZE_V52_19_EXPLORATORY_TASKS_FREEZE_DESIGN_NO_PAID_CALLS','protocol_sha256':ph,'public_input_roster_sha256':rh,'qualified':19,'excluded':1,'replacements':0,'dispatch_authorized':False,'confirmatory':False};v.put(root/'ADMISSION.json',a);ah=v.hf(root/'ADMISSION.json')
   with patch.multiple(v,ADMISSION=ah,ROSTER=rh,PROTOCOL=ph):
    self.assertEqual(v.roster(wp),rows);(root/'PUBLIC_INPUT_ROSTER_LOCAL.json').write_text('{}');self.assertRaisesRegex(RuntimeError,'PIN_',v.roster,wp)
 def test_parent(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);subprocess.run(['git','init','-q',str(p)],check=True);(p/'a.py').write_text('a=1\n');subprocess.run(['git','-C',str(p),'add','a.py'],check=True);subprocess.run(['git','-C',str(p),'-c','user.email=test@example.invalid','-c','user.name=Test','commit','-qm','fixture'],check=True);head=v.git(p,'rev-parse','HEAD');tree=v.git(p,'rev-parse','HEAD^{tree}');subprocess.run(['git','-C',str(p),'checkout','--detach','-q',head],check=True);branch=v.git(p,'for-each-ref','--format=%(refname)');subprocess.run(['git','-C',str(p),'update-ref','-d',branch],check=True);x={'parent':head,'tree':tree,'ancestor_count':1};v.verify_parent(p,x);(p/'a.py').write_text('a=2\n');self.assertRaisesRegex(RuntimeError,'PARENT_STATE',v.verify_parent,p,x)
 def test_manifest(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);(p/'x.py').write_text('x=1');(p/'SHA256SUMS.txt').write_text(v.hf(p/'x.py')+'  x.py\n');m=v.hf(p/'SHA256SUMS.txt');self.assertEqual(v.manifest(p,m),{'x.py'});(p/'x.py').write_text('x=2');self.assertRaisesRegex(RuntimeError,'PIN_',v.manifest,p,m)
 def test_isolation(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);repo=p/'repo';repo.mkdir();req=p/'request';req.touch();s=p/'selector';s.touch();trace=p/'trace';trace.touch()
   def fake(cmd,**kw):
    self.assertIn('--pull',cmd);self.assertEqual(cmd[cmd.index('--pull')+1],'never');self.assertEqual(cmd[cmd.index('--network')+1],'none');self.assertIn(v.LANE,cmd);self.assertIn('readonly',next(x for x in cmd if 'target=/repo' in x));self.assertFalse(any('evaluator' in x.lower() for x in cmd));kw['stdout'].write(b'V41_CGROUP 12345 2000000\n');return SimpleNamespace(returncode=0)
   with patch.object(v.subprocess,'run',side_effect=fake):
    r=v.run_bm25(repo,req,p/'out',s,trace);self.assertEqual(r['docker_peak_ram_bytes'],12345);self.assertEqual(r['docker_cpu_seconds'],2)
 def test_bm25_fail(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)
   with patch.object(v.subprocess,'run',return_value=SimpleNamespace(returncode=7)):
    self.assertRaisesRegex(RuntimeError,'BM25_EXIT_7',v.run_bm25,p,p,p/'out',p,p);self.assertEqual(v.read(p/'out'/'RUN.json')['exit'],7)
 def test_dependency(self):
  wp=Path(os.environ['V53_TEST_WP2']);k,r,v34,p,p31,o,s35,v6=v.deps(wp);a,b,raw,proto=v34.chain();self.assertEqual(len(s35.final_report()['accepted_usage_receipts']),204);self.assertEqual(set(a['full_k_diagnostics'][0]['accepted_locators']),v.LOCATORS);self.assertEqual(v6.load_model(k/'deployment_artifact.json')['threshold'],.2)
 def test_frozen_universe(self):
  wp=Path(os.environ['V53_TEST_WP2']);_,r,v34,p,p31,o,s35,v6=v.deps(wp);paths=[f'{i}.py' for i in range(6)];p.ANCHOR_LOCATORS.clear();p.ANCHOR_LOCATORS.update(v.LOCATORS);rec={'locator':sorted(v.LOCATORS)[0],'paths':paths,'sha256':v.sha(('\n'.join(paths)+'\n').encode())};a,b=p.recover_universe((6,paths[:5]),(6,paths[:5]),[rec]);self.assertEqual(a,paths);self.assertRaises(RuntimeError,p.recover_universe,(6,paths[:5]),(6,paths[1:]),[rec])
 def test_embedding_requests(self):
  wp=Path(os.environ['V53_TEST_WP2']);_,r,v34,p,p31,o,s35,v6=v.deps(wp)
  class Tokenizer:
   def encode(self,text,add_special_tokens=True):return SimpleNamespace(ids=list(range(len(text))))
  with tempfile.TemporaryDirectory() as t:
   texts={v.sha(b'hello'):'hello',v.sha(b'world'):'world'};queries={'task1':'issue one','task2':'issue two'};out=Path(t)/'requests';specs,ct,qt=p31.build_requests(texts,queries,Tokenizer(),out);self.assertEqual(ct,10);self.assertEqual(qt,18);self.assertEqual([x['keys'][0] for x in specs if x['kind']=='QUERY'],list(queries));self.assertEqual({k for x in specs if x['kind']=='CODE' for k in x['keys']},set(texts));self.assertTrue(all(v.hf(out/(s['id']+'.json'))==s['request_sha256'] for s in specs));self.assertTrue(all(v.read(out/(s['id']+'.json'))['provider']['allow_fallbacks'] is False for s in specs))
if __name__=='__main__':unittest.main(verbosity=2)
