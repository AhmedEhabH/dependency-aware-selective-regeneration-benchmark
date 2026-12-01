import json, os, subprocess, tempfile, unittest
from pathlib import Path
import recover502 as r
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.logs=self.root/'logs';self.logs.mkdir();self.hooks=self.root/'hooks';self.hooks.mkdir();self.t=r.Transport(self.logs,self.hooks);self.origin=self.root/'origin';self.t.init(self.origin)
  self.t.git(self.origin,'USER','config','user.name','Test');self.t.git(self.origin,'EMAIL','config','user.email','test@example.invalid');(self.origin/'file.txt').write_text('first\n');self.t.git(self.origin,'ADD','add','file.txt');self.t.git(self.origin,'COMMIT','commit','-qm','first');self.a=self.t.out(self.origin,'HEAD','rev-parse','HEAD');(self.origin/'file.txt').write_text('second\n');self.t.git(self.origin,'ADD','add','file.txt');self.t.git(self.origin,'COMMIT','commit','-qm','second');self.b=self.t.out(self.origin,'HEAD','rev-parse','HEAD')
 def tearDown(self):self.tmp.cleanup()
 def test_cache_and_exact_parent(self):
  cache=self.root/'cache.git';self.t.init(cache,True);self.t.fetch(cache,str(self.origin),self.a,cache=True);self.t.fetch(cache,str(self.origin),self.b,cache=True);dest=self.root/'parent';x=self.t.parent(dest,self.a,cache,'TEST');self.assertEqual(x['verified']['ancestor_count'],1);self.assertEqual((dest/'repo'/'file.txt').read_text(),'first\n');self.assertFalse(self.t.has(dest/'repo',self.b));self.assertEqual(self.t.public_fetches,0);self.assertEqual(self.t.out(self.origin,'ORIGINAL','rev-parse','HEAD'),self.b)
 def test_local_history(self):
  x=self.t.parent(self.root/'parent',self.b,self.origin,'LOCAL_PARENT_ANCESTRY');self.assertEqual(x['verified']['ancestor_count'],2)
 def test_dirty_and_existing(self):
  d=self.root/'parent';self.t.parent(d,self.a,self.origin,'LOCAL');(d/'repo'/'file.txt').write_text('dirty');
  with self.assertRaisesRegex(RuntimeError,'STOP_DIRTY'):self.t.verify(d/'repo',self.a)
  with self.assertRaises(FileExistsError):self.t.parent(d,self.a,self.origin,'LOCAL')
 def test_failure_logs(self):
  with self.assertRaisesRegex(RuntimeError,'STOP_GIT_'):self.t.git(self.origin,'FAIL','cat-file','-e','0'*40+'^{commit}')
  files=list(self.logs.glob('*_FAIL.stderr'));self.assertEqual(len(files),1);self.assertTrue(files[0].read_bytes());self.assertEqual(json.loads(files[0].with_suffix('.json').read_bytes())['stderr_sha256'],r.sha(files[0]))
 def test_network_allowlist(self):
  with self.assertRaisesRegex(RuntimeError,'STOP_PUBLIC_ORIGIN'):self.t.fetch(self.origin,'https://example.invalid/repo.git',self.a,network=True)
 def test_source(self):
  path=os.environ.get('V502_TEST_STOP');self.assertTrue(path);s=r.report(Path(path));self.assertEqual(s['public_issues_verified'],20);bad=self.root/'bad.zip';bad.write_bytes(Path(path).read_bytes()+b'x')
  with self.assertRaisesRegex(RuntimeError,'STOP_PIN'):r.report(bad)
if __name__=='__main__':unittest.main(verbosity=2)
