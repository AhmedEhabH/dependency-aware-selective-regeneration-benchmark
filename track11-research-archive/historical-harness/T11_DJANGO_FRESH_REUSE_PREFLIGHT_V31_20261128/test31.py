import unittest,tempfile,subprocess,json,hashlib,os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import plan31 as m
class Tests(unittest.TestCase):
 def test_receipts(self):
  a,_,b,_=m.receipts();self.assertEqual(len(a['tasks']),18);self.assertEqual(b['control_qualified_tasks'],18);self.assertEqual(b['qualified_tasks'],0);self.assertEqual(sum(t['controls']['grades']['PARENT']['f2p_total'] for t in b['tasks']),39)
 def test_cache_index(self):
  i={};k='a'*64;m.add_index(i,k,{'row':0});self.assertEqual(i[k]['row'],0)
  with self.assertRaisesRegex(RuntimeError,'CACHE_KEY'):m.add_index(i,k,{'row':1})
  with self.assertRaisesRegex(RuntimeError,'CACHE_KEY'):m.add_index(i,'bad',{})
 def test_vector(self):
  keys,_,norm=m.o.checked_array({'unit_hashes':['a'],'vectors':[[3.,4.]]},2);self.assertEqual(keys,['a']);self.assertEqual(norm.tolist(),[5.])
  for bad in ([0.,0.],[float('nan'),1.],[1.]):
   with self.assertRaises(RuntimeError):m.o.checked_array({'unit_hashes':['a'],'vectors':[bad]},2)
 def test_recovery_pins(self):
  for n,h in m.o.fin.PINS.items():self.assertEqual(m.r.hf(m.H/n),h)
 def test_inventory_real_git(self):
  with tempfile.TemporaryDirectory() as td:
   d=Path(td);g=lambda *a:subprocess.run(['git','-c','core.autocrlf=false','-C',str(d),*a],capture_output=True,check=True).stdout
   g('init','-q');(d/'a.py').write_bytes(b'x=1\ny=2\n');(d/'b.py').write_bytes(b'x=1\nz=3\n');g('add','.');g('-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','init');k=m.r.sha(b'x=1');lengths={};missing={};idx={k:{'row':0}};ex=SimpleNamespace(extract_code_units=lambda s:s.splitlines(),sha256_text=lambda s:m.r.sha(s.encode()));files,keys=m.inventory(d,['a.py','b.py'],ex,lengths,missing,idx);self.assertEqual(len(keys),3);self.assertEqual(len(missing),2);self.assertNotIn(k,missing);self.assertEqual(files['a.py']['units'][0],k);self.assertFalse(g('status','--porcelain'))
 def test_requests(self):
  with tempfile.TemporaryDirectory() as td:
   d=Path(td)/'requests';t=SimpleNamespace(encode=lambda s,**kw:SimpleNamespace(ids=list(s)));k=m.r.sha(b'abc');specs,ct,qt=m.build_requests({k:'abc'},{'task':'issue'},t,d);self.assertEqual((ct,qt),(3,5));self.assertEqual([s['kind'] for s in specs],['CODE','QUERY']);self.assertEqual(m.r.hf(d/'C0001.json'),specs[0]['request_sha256']);self.assertEqual(m.r.load(d/'C0001.json')['provider'],{'order':['DeepInfra'],'allow_fallbacks':False})
 def test_no_missing(self):
  with tempfile.TemporaryDirectory() as td:
   t=SimpleNamespace(encode=lambda s,**kw:SimpleNamespace(ids=list(s)));specs,c,q=m.build_requests({}, {'task':'x'},t,Path(td)/'req');self.assertEqual((len(specs),c,q),(1,0,1))
 def test_context_stop(self):
  with tempfile.TemporaryDirectory() as td:
   t=SimpleNamespace(encode=lambda s,**kw:SimpleNamespace(ids=range(m.r.LIMIT+1)))
   with self.assertRaisesRegex(RuntimeError,'CONTEXT_LIMIT'):m.build_requests({}, {'task':'x'},t,Path(td)/'req')
 def test_trace_anchor(self):
  paths=['a.py','b.py','c.py','d.py','e.py','f.py'];a={'paths':paths,'sha256':m.r.sha(('\n'.join(paths)+'\n').encode()),'locator':'x'};self.assertEqual(m.p.recover_universe((6,paths[:5]),(6,paths[:5]),[a],set(paths))[0],paths);self.assertEqual(m.p.recover_universe((6,paths[:5]),(6,paths[:5]),[a])[0],paths)
 def test_offline_guard(self):
  with self.assertRaisesRegex(RuntimeError,'OFFLINE_NETWORK'):m.o.no_net()
if __name__=='__main__':unittest.main(verbosity=2)
