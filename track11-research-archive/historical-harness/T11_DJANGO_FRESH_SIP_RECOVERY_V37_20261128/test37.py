import unittest,tempfile
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
import run37 as r
import run36 as m
from test36 import Tests as OriginalTests
class RecoveryTests(unittest.TestCase):
 def test_pin(self):self.assertEqual(r.prior()['http_200_count'],4)
 def test_explicit_429(self):r.rejection(b'{"error":{"code":429,"message":"rate limit"}}')
 def test_ambiguous(self):
  for b in (b'{}',b'{"error":{"code":504}}',b'{"error":{"code":429},"usage":{"cost":0}}',b'{"error":{"code":429},"choices":[{}]}'):
   with self.assertRaises(RuntimeError):r.rejection(b)
 def test_copy_no_overwrite(self):
  with tempfile.TemporaryDirectory() as d:
   a=Path(d)/'a';b=Path(d)/'b';a.write_bytes(b'hello');r.verified_copy(a,b,m.hf(a));r.verified_copy(a,b,m.hf(a));b.write_bytes(b'changed')
   with self.assertRaises(RuntimeError):r.verified_copy(a,b,m.hf(a))
 def test_cumulative_guard(self):
  old=r.prior()
  with patch.object(m,'scan',return_value=([],old['unsent'],Decimal('.0165141'),Decimal(0),Decimal('.3998141'))):r.gate(old,None,None,None)
  with patch.object(m,'scan',return_value=([],old['unsent'],Decimal('.59'),Decimal(0),Decimal(0))):
   with self.assertRaises(RuntimeError):r.gate(old,None,None,None)
 def test_no_replay_new_429(self):
  with patch.object(m,'scan',return_value=([{'state':'ATTEMPTED_NO_REPLAY','http':429}],[],Decimal(0),Decimal('.03'),Decimal(0))):
   with self.assertRaises(RuntimeError):r.gate(r.prior(),None,None,None)
 def test_queue_no_expansion(self):
  with patch.object(m,'scan',return_value=([],['fake'],Decimal(0),Decimal(0),Decimal(0))):
   with self.assertRaises(RuntimeError):r.gate(r.prior(),None,None,None)
if __name__=='__main__':unittest.main(verbosity=2)
