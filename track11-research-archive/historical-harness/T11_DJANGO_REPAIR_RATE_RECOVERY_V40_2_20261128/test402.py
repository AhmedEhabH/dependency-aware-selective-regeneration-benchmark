import unittest,tempfile
from pathlib import Path
import recover402 as r
import dispatch40 as d
from test40 import Tests,RollingTests,MainRollingTests
class RecoveryTests(unittest.TestCase):
 def test_actual_source(self):
  x=r.source();self.assertEqual(x['accepted_count'],125);self.assertEqual(x['unsent_count'],18)
 def test_reject(self):r.rejection(b'{"error":{"code":429}}')
 def test_ambiguous(self):
  for b in [b'{"error":{"code":500}}',b'{"error":{"code":429},"usage":{"total_tokens":1}}',b'{"error":{"code":429},"choices":[{}]}']:
   with self.assertRaises(RuntimeError):r.rejection(b)
 def test_copy(self):
  with tempfile.TemporaryDirectory() as t:
   a,b=Path(t)/'a',Path(t)/'b';a.write_bytes(b'x');r.copy_exact(a,b);r.copy_exact(a,b);a.write_bytes(b'y')
   with self.assertRaises(RuntimeError):r.copy_exact(a,b)
   self.assertEqual(b.read_bytes(),b'x')
 def test_reserve(self):
  rows=[dict(state='UNSENT',guard_usd='9.99')];self.assertFalse(r.affordable(rows));self.assertEqual(r.amounts(rows)[1],r.RESERVE)
 def test_new_429_stop(self):
  with self.assertRaises(RuntimeError):r.gate([dict(state='ATTEMPTED_NO_REPLAY',guard_usd='.1')])
 def test_reuse_drift(self):
  from unittest.mock import patch
  x=r.source()
  with patch.object(d,'scan',return_value=[{}]*144):
   with self.assertRaises(RuntimeError):r.current(None,None,x)
if __name__=='__main__':unittest.main(verbosity=2)
