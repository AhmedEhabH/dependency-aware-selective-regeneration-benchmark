import unittest, tempfile, os, pathlib, copy
import admit52 as a
class Tests(unittest.TestCase):
 def setUp(self):
  self.r=a.load(pathlib.Path(os.environ['V52_SOURCE51']),a.PIN51);self.s=a.load(pathlib.Path(os.environ['V52_SOURCE502']),a.PIN502)
 def test_sources(self):self.assertEqual(len(a.check(self.r,self.s)),19)
 def test_order(self):
  self.r['tasks'].reverse()
  with self.assertRaises(RuntimeError):a.check(self.r,self.s)
 def test_mismatch(self):
  bad=[x for x in self.r['tasks'] if not a.qualified(x['grades'])];self.assertEqual(len(bad),1);self.assertEqual(bad[0]['grades']['PARENT']['f2p_pass'],1)
 def test_changed_grade(self):
  self.r['tasks'][0]['grades']['PARENT']['f2p_pass']=1
  with self.assertRaises(RuntimeError):a.check(self.r,self.s)
 def test_tamper(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'x.zip';p.write_bytes(pathlib.Path(os.environ['V52_SOURCE51']).read_bytes()+b'x')
   with self.assertRaises(RuntimeError):a.load(p,a.PIN51)
if __name__=='__main__':unittest.main(verbosity=2)
