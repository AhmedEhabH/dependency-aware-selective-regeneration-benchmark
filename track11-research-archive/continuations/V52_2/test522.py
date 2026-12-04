import copy, json, os, pathlib, tempfile, unittest, zipfile
from unittest.mock import Mock
import resume522 as a
P=pathlib.Path
class Tests(unittest.TestCase):
 def setUp(self):
  with zipfile.ZipFile(os.environ['V522_V51']) as z:self.rows=json.loads(z.read('REPORT.json'))['tasks']
  self.diag=P(os.environ['V522_DIAG']);self.original=a.load_original(P(os.environ['V522_V52KIT']))
 def test_diagnostic(self):self.assertEqual(a.diagnostic(self.diag,self.rows)['cases'],20)
 def test_join(self):
  self.rows.reverse()
  with self.assertRaises(RuntimeError):a.diagnostic(self.diag,self.rows)
 def test_tamper(self):
  with tempfile.TemporaryDirectory() as t:
   p=P(t)/'diag';p.write_bytes(self.diag.read_bytes()+b' ')
   with self.assertRaises(RuntimeError):a.diagnostic(p,self.rows)
 def test_preflight(self):
  expected={r['image']['tag']:r['image'] for r in self.rows};v=Mock();v.inspect.side_effect=lambda ref,tag:expected[tag];a.preflight(v,self.rows);self.assertEqual(v.inspect.call_count,60)
 def test_missing(self):
  v=Mock();v.inspect.return_value=None
  with self.assertRaises(RuntimeError):a.preflight(v,self.rows)
 def test_digest_drift(self):
  v=Mock();v.inspect.return_value=dict(self.rows[0]['image'],digests=[])
  with self.assertRaises(RuntimeError):a.preflight(v,self.rows)
 def test_tag_drift(self):
  v=Mock();e=self.rows[0]['image'];v.inspect.side_effect=[e,dict(e,id='sha256:'+'0'*64)]
  with self.assertRaises(RuntimeError):a.preflight(v,self.rows)
 def test_original_pinned(self):self.assertEqual(a.hf(P(self.original.__file__)),'8244e703e47426165072ddcc77c68c6edc328038a265dca5927335ea9da233b2')
if __name__=='__main__':unittest.main(verbosity=2)
