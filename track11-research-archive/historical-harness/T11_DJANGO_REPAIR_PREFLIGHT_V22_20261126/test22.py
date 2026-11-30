import json,unittest,tempfile,subprocess,sys
from pathlib import Path
from unittest.mock import patch
import run22 as m
class Tests(unittest.TestCase):
 def test_pins(self):
  for n,h in m.PINS.items():m.pin(m.H/n,h)
 def test_report(self):
  r=m.reportzip('V21_SAFE.zip');self.assertEqual(r['scored_tasks'],10);self.assertEqual(sum(x['rmcss_files'] for x in r['selections']),15);self.assertEqual(sum(x['selected_bytes'] for x in r['selections']),664862)
 def test_scope(self):
  self.assertEqual(m.scope(['django/foo.py']),['django/foo.py'])
  for s in ([],['a','a'],['../a'],['/a'],['a//b'],['a\\b']):
   with self.assertRaises(RuntimeError):m.scope(s)
 def test_metrics(self):
  self.assertEqual(m.metrics(['a','c'],['a','b'])['recall'],.5);self.assertEqual(m.metrics(['a','c'],['a','b'])['fp'],1);self.assertFalse(m.metrics(['a'],[])['full_coverage'])
 def test_gold(self):
  self.assertEqual(m.gold_paths(b'diff --git a/django/a.py b/django/a.py\ndiff --git a/tests/test_a.py b/tests/test_a.py\n'),['django/a.py'])
  with self.assertRaises(RuntimeError):m.gold_paths(b'diff --git a/old b/new\n')
 def test_control(self):
  p=dict(f2p_pass=0,f2p_total=1,p2p_pass=2,p2p_total=2,resolved=False);r=dict(p,f2p_pass=1,resolved=True);self.assertTrue(m.qualified({'PARENT':p,'REFERENCE':r}));self.assertFalse(m.qualified({'PARENT':dict(p,f2p_pass=1),'REFERENCE':r}));self.assertFalse(m.qualified({'PARENT':p,'REFERENCE':dict(r,p2p_pass=1)}))
 def test_docker_offline(self):
  a=m.docker();self.assertEqual(a[a.index('--network')+1],'none');self.assertEqual(a[a.index('--pull')+1],'never');self.assertIn('OPENROUTER_API_KEY=',a)
 def test_secret_env(self):
  with patch.dict(m.os.environ,{'OPENROUTER_API_KEY':'test-only-not-a-real-key','GIT_DIR':'fake'}):self.assertNotIn('OPENROUTER_API_KEY',m.env());self.assertNotIn('GIT_DIR',m.env())
 def test_contract_real_dry(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);repo=root/'repo';repo.mkdir();subprocess.run(['git','init','-q',str(repo)],check=True);(repo/'a.py').write_text('x = 1\n');subprocess.run(['git','-C',str(repo),'add','a.py'],check=True);subprocess.run(['git','-C',str(repo),'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','parent'],check=True);issue=root/'issue.txt';issue.write_text('Change x to 2.');scope=root/'scope.txt';scope.write_text('a.py\n');out=root/'out';q=subprocess.run([sys.executable,str(m.H/'generate.py'),'--repo',str(repo),'--request',str(issue),'--scope',str(scope),'--out',str(out),'--max-output-tokens','16384','--extra-body-json',str(m.H/'provider.json'),'--dry-run'],capture_output=True,env=m.env());self.assertEqual(q.returncode,0,q.stderr);a=m.read(out/'attempt.json');self.assertEqual(a['posts'],0);self.assertEqual(a['status'],'DRY_RUN_NO_CALL');r=m.read(out/'request.json');c=m.convert(r);self.assertEqual(c['messages'],r['messages']);self.assertEqual(c['model'],m.MODEL);self.assertEqual(a['request_sha256'],m.hf(out/'request.json'));self.assertEqual(m.card(repo,['a.py'],None)[0]['sha256'],m.sha(b'x = 1\n'))
 def test_no_gold_before_nonoracle_gate(self):
  src=(m.H/'run22.py').read_text();self.assertLess(src.index('NONORACLE_INCOMPLETE_NO_GOLD_READ'),src.index("evroot=wp/'T11_DJANGO_V17_EVALUATOR_PRIVATE'"))
if __name__=='__main__':unittest.main(verbosity=2)
