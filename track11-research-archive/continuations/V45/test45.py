import sys,unittest,tempfile,subprocess,pathlib,json
from pathlib import Path
import eval45 as e
sys.path.append(str(Path(sys.argv.pop(1))))
import parse45 as p
class Tests(unittest.TestCase):
 def test_source(self):
  s=e.source();self.assertEqual(len(s['tasks']),108);self.assertEqual(sum(x['state']=='UNSENT' for x in s['tasks']),54)
 def test_summary(self):
  s=e.summarize([]);self.assertIsNone(s['HARD']['assigned_success_rate']);self.assertEqual(s['HARD']['assigned'],18)
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.repo=self.tmp.name
  def git(*args):return subprocess.check_output(['git','-C',self.repo,*args],stderr=subprocess.STDOUT)
  self.git=git;git('init');git('config','user.name','Fixture');git('config','user.email','fixture@example.invalid');git('config','core.autocrlf','false')
  for f in ('a.py','b.py'):Path(self.repo,f).write_bytes(b'x = 1\n')
  git('add','.');git('commit','-m','fixture');self.tree=git('rev-parse','HEAD^{tree}')
 def block(self,f='a.py',old='x = 1',new='x = 2'):return f'@@@ FILE: {f}\n<<<<<<< SEARCH\n{old}\n=======\n{new}\n>>>>>>> REPLACE\n'
 def test_allowed(self):
  a,d=p.parse(self.repo,self.block(),['a.py']);self.assertEqual(a['status'],'PATCH_READY');self.assertIn(b'+x = 2',d);self.assertEqual(self.git('rev-parse','HEAD^{tree}'),self.tree);self.assertEqual(self.git('status','--porcelain'),b'')
 def test_atomic_deny(self):
  a,d=p.parse(self.repo,self.block()+self.block('b.py'),['a.py']);self.assertEqual(a['status'],'SCOPE_DENIAL');self.assertIsNone(d);self.assertEqual(a['edited'],[])
 def test_soft_allowed(self):
  a,d=p.parse(self.repo,self.block('b.py'),['a.py','b.py']);self.assertEqual(a['status'],'PATCH_READY')
 def test_missing_search(self):self.assertEqual(p.parse(self.repo,self.block(old='not there'),['a.py'])[0]['status'],'EDIT_APPLY_FAILED')
 def test_invalid(self):self.assertEqual(p.parse(self.repo,'<<<<<<< SEARCH\n',['a.py'])[0]['status'],'INVALID_FORMAT')
 def test_need_only(self):
  a,d=p.parse(self.repo,'@@@ NEED_FILE: b.py | reason\n',['a.py']);self.assertEqual(a['status'],'NO_EDITS');self.assertEqual(a['needs'][0]['path'],'b.py')
 def test_empty(self):self.assertEqual(p.parse(self.repo,self.block(new='x = 1'),['a.py'])[0]['status'],'EMPTY_PATCH')
if __name__=='__main__':unittest.main(verbosity=2)
