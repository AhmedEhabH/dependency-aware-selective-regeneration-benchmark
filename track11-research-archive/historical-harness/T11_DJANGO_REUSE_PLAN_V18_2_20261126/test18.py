import unittest,plan18 as p, tempfile, subprocess, trace_universe as tr, json, sys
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
 def trace_record(self,paths,locator):
  paths=sorted(paths);return {'paths':paths,'locator':locator,'sha256':p.sha(('\n'.join(paths)+'\n').encode())}
 def test_observed_partial_real_script(self):
  with tempfile.TemporaryDirectory() as d:
   q=Path(d)/'selector.py';q.write_text("def main():\n    candidates=[('f%d.py'%i, ['word']) for i in range(8)]\n    ranking=[x[0] for x in candidates[:5]]\n    return ranking\nif __name__=='__main__': main()\n")
   records=tr.observe(q,8,[]);full={f'f{i}.py' for i in range(8)};top=sorted(full)[:5];anchor,loc=p.recover_universe((8,top),(8,sorted(full)),records,full);self.assertEqual(anchor,sorted(full));self.assertTrue(loc)
   recovered,_=p.recover_universe((8,top),(8,top),records);self.assertEqual(recovered,sorted(full))
 def test_trace_cross_task_new_paths(self):
  a=[f'a{i}.py' for i in range(8)];b=[f'b{i}.py' for i in range(8)];p.recover_universe((8,a[:5]),(8,a),[self.trace_record(a,'candidate')],set(a));got,_=p.recover_universe((8,b[:5]),(8,b[:6]),[self.trace_record(b,'candidate')]);self.assertEqual(got,b)
 def test_trace_ambiguity_fails(self):
  a=[f'a{i}.py' for i in range(8)];b=a[:7]+['z.py'];p.recover_universe((8,a[:5]),(8,a),[self.trace_record(a,'x'),self.trace_record(a,'y')],set(a))
  with self.assertRaisesRegex(RuntimeError,'AMBIGUOUS'):p.recover_universe((8,a[:5]),(8,a[:5]),[self.trace_record(a,'x'),self.trace_record(b,'y')])
 def test_trace_unknown_locator_fails(self):
  a=[f'a{i}.py' for i in range(8)];p.recover_universe((8,a[:5]),(8,a),[self.trace_record(a,'x')],set(a))
  with self.assertRaisesRegex(RuntimeError,'LOCATOR_NOT_FOUND'):p.recover_universe((8,a[:5]),(8,a[:5]),[self.trace_record(a,'y')])
 def test_trace_unsafe(self):
  self.assertIsNone(tr.normalize('../a.py'));self.assertIsNone(tr.normalize('/other/a.py'));self.assertEqual(tr.normalize('/repo/django/a.py'),'django/a.py')
 def test_trace_cli(self):
  with tempfile.TemporaryDirectory() as d:
   q=Path(d)/'s.py';out=Path(d)/'trace.json';q.write_text("import sys\nassert sys.argv[1:]==['--repo','/repo']\nfiles=['a.py','b.py']\n")
   subprocess.run([sys.executable,str(p.H/'trace_universe.py'),str(q),'2',str(out),'--repo','/repo'],check=True);self.assertTrue(any(x['paths']==['a.py','b.py'] for x in json.loads(out.read_text())))
if __name__=='__main__':unittest.main(verbosity=2)
