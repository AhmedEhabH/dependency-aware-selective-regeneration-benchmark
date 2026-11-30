import unittest,tempfile,subprocess,json,hashlib,pathlib,os
import run17 as r
from frozen_math import load_model
class Tests(unittest.TestCase):
 def test_roster(self):
  self.assertEqual(r.sha(r.HERE/'ROSTER.json'),r.ROSTER);x=r.load(r.HERE/'ROSTER.json');self.assertEqual(len(x['tasks']),10);self.assertEqual(len(x['eligible']),227);self.assertEqual([t['instance_id'] for t in x['tasks']],[t['instance_id'] for t in x['eligible'][:10]])
 def test_frozen_model(self):self.assertEqual(load_model(r.HERE/'deployment_artifact.json')['threshold'],.2)
 def test_anchor(self):self.assertEqual(r.sha(r.HERE/'ANCHOR_BM25.txt'),'e59e65c835563784ab670798987a48f008f32272a71e6be4c69c148801b23d22');self.assertEqual(len(r.scope(r.HERE/'ANCHOR_BM25.txt')),5)
 def test_env(self):
  os.environ['OPENROUTER_API_KEY']='synthetic';
  try:self.assertNotIn('OPENROUTER_API_KEY',r.env());self.assertEqual(r.env()['GIT_NO_REPLACE_OBJECTS'],'1')
  finally:os.environ.pop('OPENROUTER_API_KEY',None)
 def test_exposure(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);old=p/'audit_results'/'old';old.mkdir(parents=True);(old/'REPORT.json').write_text('{"task":"django__django-11740"}');new=p/'audit_results'/'T11_DJANGO_REPLICATION_V16_1_20261126';new.mkdir();(new/'REPORT.json').write_text('django__django-14089');x=r.exposure(p,{'django__django-11740','django__django-14089'});self.assertEqual(x['status'],'REVIEW_REQUIRED');self.assertEqual(len(x['hits']),1);self.assertEqual(x['hits'][0]['ids'],['django__django-11740'])
 def test_isolation(self):self.assertEqual(r.docker('none')[r.docker('none').index('--network')+1],'none');self.assertIn('never',r.docker('none'));self.assertNotIn('docker.sock',' '.join(r.docker('none')))
 def test_parent_local_fetch(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);hist=p/'audit_results'/'T11_DJ13658_PARENT_HISTORY_V2_20261124'/'parent_history.git';hist.mkdir(parents=True);r.git(hist,'init','-q');(hist/'x.py').write_text('x=1\n');r.git(hist,'add','x.py');r.git(hist,'-c','user.name=test','-c','user.email=test@example.invalid','commit','-qm','one');base=r.gout(hist,'rev-parse','HEAD');out=p/'target';out.mkdir();x=r.parent(p,out,base);self.assertEqual(x['source'],'LOCAL_PARENT_ANCESTRY');self.assertEqual(x['verified']['ancestor_count'],1);self.assertEqual(r.parent(p,out,base),x);(out/'repo'/'x.py').write_text('x=2\n');
   with self.assertRaises(RuntimeError):r.parent(p,out,base)
 def test_no_model_dispatch(self):
  for n in ('run17.py','eval_prepare.py'):
   s=(r.HERE/n).read_text();self.assertNotIn('api/v1/chat/completions',s);self.assertNotIn('api/v1/embeddings',s)
if __name__=='__main__':unittest.main(verbosity=2)
