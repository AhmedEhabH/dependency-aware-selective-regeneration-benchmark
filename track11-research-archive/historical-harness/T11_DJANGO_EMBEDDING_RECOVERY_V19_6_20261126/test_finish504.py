import json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import finish504 as x
import test_finish429,test_resume
r=x.r
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.base=Path(self.t.name);(self.base/'requests').mkdir();self.b=b'{"input":["dummy"]}';self.s={'id':'C0166','kind':'CODE','keys':['key'],'local_tokens':12167,'request_sha256':r.sha(self.b)};r.write(self.base/'requests/C0166.json',self.b)
  self.state=([],[],[self.s],[],{f'G{i}':f'groups/G{i}' for i in range(265)},[])
  with zipfile.ZipFile(x.H/'V19_4_STOP.zip') as z:self.out=json.loads(z.read('REPORT.json'))
  self.p=patch.object(x.previous,'summary',side_effect=lambda state,posts=0:{**self.out,'new_embedding_posts':posts});self.p.start()
  self.sleep=patch.object(x.time,'sleep');self.sleep.start()
 def tearDown(self):self.sleep.stop();self.p.stop();self.t.cleanup()
 def response(self):return r.canonical({'model':r.MODEL,'provider':r.PROVIDER,'data':[{'index':0,'embedding':[1.0]*4096}],'usage':{'prompt_tokens':12167,'total_tokens':12167,'cost':0.00012167}})
 def test_pins(self):
  for n,h in x.PINS.items():self.assertEqual(r.hf(x.H/n),h)
 def test_preflight_no_send(self):
  with patch.object(x.prev,'dispatch') as send:
   report={};self.assertEqual(x.snapshot(self.base,self.state,self.s,report),'NOT_ATTEMPTED');self.assertEqual(report['new_retry_posts_max'],1);send.assert_not_called()
 def test_single_success_no_replay(self):
  with patch.object(x.prev,'dispatch',return_value=(200,self.response(),None)) as send:
   report={};x.execute(self.base,self.state,self.s,'dummy-secret',report);self.assertEqual(report['accepted_new_code_units'],10068);self.assertEqual(report['new_embedding_posts'],1);self.assertEqual(report['known_total_embedding_cost_usd'],'0.04154246');self.assertFalse(report['billing_complete']);self.assertEqual(r.load(self.base/'RECOVERY_ACCEPTED_MAPPING.json')['accepted_group_paths']['C0166'],x.REL)
   with self.assertRaisesRegex(RuntimeError,'NO_REPLAY'):x.execute(self.base,self.state,self.s,'dummy-secret',{})
   self.assertEqual(send.call_count,1)
 def test_504_no_replay(self):
  with patch.object(x.prev,'dispatch',return_value=(504,b'',{'status':504})) as send:
   with self.assertRaisesRegex(RuntimeError,'HTTP_504'):x.execute(self.base,self.state,self.s,'dummy-secret',{})
   self.assertEqual(x.snapshot(self.base,self.state,self.s,{}),'REJECTED_NO_REPLAY')
   with self.assertRaisesRegex(RuntimeError,'NO_REPLAY'):x.execute(self.base,self.state,self.s,'dummy-secret',{})
   self.assertEqual(send.call_count,1)
 def test_network_unknown_no_replay(self):
  with patch.object(x.prev,'dispatch',side_effect=RuntimeError('STOP_NETWORK_AMBIGUOUS_NO_REPLAY')) as send:
   with self.assertRaisesRegex(RuntimeError,'NETWORK_AMBIGUOUS'):x.execute(self.base,self.state,self.s,'dummy-secret',{})
   self.assertEqual(x.snapshot(self.base,self.state,self.s,{}),'UNRESOLVED_NO_REPLAY')
   with self.assertRaisesRegex(RuntimeError,'NO_REPLAY'):x.execute(self.base,self.state,self.s,'dummy-secret',{})
   self.assertEqual(send.call_count,1)
 def test_budget(self):
  with patch.object(x,'CAP',x.Decimal('0')),patch.object(x.prev,'dispatch') as send:
   with self.assertRaisesRegex(RuntimeError,'BUDGET_TOO_LOW'):x.execute(self.base,self.state,self.s,'dummy-secret',{})
   send.assert_not_called()
 def test_request_drift(self):
  (self.base/'requests/C0166.json').write_bytes(b'drift')
  with patch.object(x.prev,'dispatch') as send:
   with self.assertRaisesRegex(RuntimeError,'REQUEST_DRIFT'):x.execute(self.base,self.state,self.s,'dummy-secret',{})
   send.assert_not_called()
 def test_baseline_drift(self):
  with patch.object(x.previous,'scan',return_value=self.state),patch.object(x.previous,'summary',return_value={**self.out,'ledger_sha256':'bad'}):
   with self.assertRaisesRegex(RuntimeError,'BASELINE_DRIFT'):x.baseline(self.base,[])
 def test_malformed_vector_no_replay(self):
  with patch.object(x.prev,'dispatch',return_value=(200,b'{}',None)) as send:
   with self.assertRaisesRegex(RuntimeError,'RESPONSE_MODEL'):x.execute(self.base,self.state,self.s,'dummy-secret',{})
   self.assertEqual(x.snapshot(self.base,self.state,self.s,{}),'UNRESOLVED_NO_REPLAY');self.assertEqual(send.call_count,1)
if __name__=='__main__':
 suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromModule(test_resume),unittest.defaultTestLoader.loadTestsFromModule(test_finish429),unittest.defaultTestLoader.loadTestsFromTestCase(Tests)])
 raise SystemExit(0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1)
