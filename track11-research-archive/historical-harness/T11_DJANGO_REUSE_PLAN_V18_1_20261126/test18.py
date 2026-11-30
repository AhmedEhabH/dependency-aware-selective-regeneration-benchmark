import unittest,plan18 as p, tempfile, subprocess
from pathlib import Path
class Tests(unittest.TestCase):
 def test_full_ranking(self):self.assertEqual(p.paths_from_ranking({'ranking':[{'path':'a.py'},{'path':'b.py'}]},2),['a.py','b.py'])
 def test_partial(self):
  with self.assertRaises(RuntimeError):p.paths_from_ranking([{'path':'a.py'}],2)
 def test_ambiguous(self):
  with self.assertRaises(RuntimeError):p.paths_from_ranking({'a':['a.py'],'b':['b.py']},1)
 def test_traversal(self):
  with self.assertRaises(RuntimeError):p.paths_from_ranking(['../a.py'],1)
 def test_batches(self):
  x={str(i):2000 for i in range(100)};g=p.groups(x);self.assertEqual(set(sum(g,[])),set(x));self.assertTrue(all(len(a)<=64 and sum(x[k] for k in a)<=120000 for a in g))
 def test_long(self):self.assertIn(['b'],p.groups({'a':10,'b':35000,'c':10}))
 def test_git_batch(self):
  with tempfile.TemporaryDirectory() as d:
   q=Path(d);subprocess.run(['git','init','-q',d],check=True);(q/'a.py').write_bytes(b'a=1\n');(q/'b.py').write_bytes(b'b=2\n');subprocess.run(['git','-C',d,'add','.'],check=True);subprocess.run(['git','-C',d,'-c','user.name=test','-c','user.email=test@example.invalid','commit','-qm','init'],check=True);self.assertEqual(dict(p.blobs(q,['b.py','a.py'])),{'a.py':b'a=1\n','b.py':b'b=2\n'})
 def test_full_k(self):self.assertEqual(p.validate_full((6,['a.py','b.py','c.py','d.py','e.py']),(6,['a.py','b.py','c.py','d.py','e.py','f.py'])),['a.py','b.py','c.py','d.py','e.py','f.py'])
 def test_full_k_partial(self):
  with self.assertRaises(RuntimeError):p.validate_full((6,['a.py','b.py','c.py','d.py','e.py']),(6,['a.py','b.py','c.py','d.py','e.py']))
 def test_full_k_order_drift(self):
  with self.assertRaises(RuntimeError):p.validate_full((5,['a.py','b.py','c.py','d.py','e.py']),(5,['b.py','a.py','c.py','d.py','e.py']))
 def test_scope_info(self):
  with tempfile.TemporaryDirectory() as d:
   x=Path(d)/'scope.txt';x.write_text('# candidates=6\na.py\nb.py\nc.py\nd.py\ne.py\n');self.assertEqual(p.scope_info(x),(6,['a.py','b.py','c.py','d.py','e.py']))
 def test_roster(self):self.assertEqual(p.hashfile(p.H/'ROSTER.json'),p.RS)
if __name__=='__main__':unittest.main(verbosity=2)
