import datetime,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import final429 as x
import test_finish504,test_finish429,test_resume
r=x.r
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.base=Path(self.t.name);(self.base/'requests').mkdir();self.b=b'{"input":["dummy"]}';self.s={'id':'C0166','kind':'CODE','keys':['key'],'local_tokens':12167,'request_sha256':r.sha(self.b)};r.write(self.base/'requests/C0166.json',self.b)
  self.state=([],[],[self.s],[],{f'G{i}':f'groups/G{i}' for i in range(265)},[]);self.entry={'path':x.prior.REL,'status':'429'};self.diag={'observed_utc':'2026-11-26T15:45:22.811083+00:00'}
  with zipfile.ZipFile(x.H/'V19_4_STOP.zip') as z:self.out=json.loads(z.read('REPORT.json'))
  self.p=patch.object(x.prior.previous,'summary',side_effect=lambda state,posts=0:{**self.out,'new_embedding_posts':posts});self.p.start();self.sleep=patch.object(x.time,'sleep');self.sleep.start();self.c=patch.object(x,'cooldown',return_value=0);self.c.start()
 def tearDown(self):self.c.stop();self.sleep.stop();self.p.stop();self.t.cleanup()
 def response(self):return r.canonical({'model':r.MODEL,'provider':r.PROVIDER,'data':[{'index':0,'embedding':[1.0]*4096}],'usage':{'prompt_tokens':12167,'total_tokens':12167,'cost':0.00012167}})
 def runonce(self,report):x.execute(self.base,self.state,self.s,self.entry,self.diag,'dummy-secret',report)
 def snapshot(self,report):return x.snapshot(self.base,self.state,self.s,self.entry,report)
 def test_pins(self):
  for n,h in x.PINS.items():self.assertEqual(r.hf(x.H/n),h)
 def test_preflight_no_dispatch(self):
  with patch.object(x.prev,'dispatch') as send:
   q={};self.assertEqual(self.snapshot(q),'NOT_ATTEMPTED');self.assertEqual(q['known_plus_guarded_remaining_and_reserve_usd'],'0.04258019');self.assertEqual(q['estimated_failed_attempt_reserve_usd'],'0.00103757');send.assert_not_called()
 def test_final_success_no_replay(self):
  with patch.object(x.prev,'dispatch',return_value=(200,self.response(),None)) as send:
   q={};self.runonce(q);self.assertEqual(q['accepted_groups'],266);self.assertEqual(q['accepted_new_code_units'],10068);self.assertEqual(q['known_total_embedding_cost_usd'],'0.04154246');self.assertFalse(q['billing_complete']);self.assertEqual(r.load(self.base/'RECOVERY_ACCEPTED_MAPPING.json')['accepted_group_paths']['C0166'],x.REL)
   with self.assertRaisesRegex(RuntimeError,'NO_REPLAY'):self.runonce({})
   self.assertEqual(send.call_count,1)
 def test_429_no_replay(self):
  with patch.object(x.prev,'dispatch',return_value=(429,b'',{'status':429})) as send:
   with self.assertRaisesRegex(RuntimeError,'HTTP_429'):self.runonce({})
   q={};self.assertEqual(self.snapshot(q),'REJECTED_NO_REPLAY');self.assertIn(x.REL,q['failed_429_attempts']);self.assertEqual(q['new_retry_posts_max'],0)
   with self.assertRaisesRegex(RuntimeError,'NO_REPLAY'):self.runonce({})
   self.assertEqual(send.call_count,1)
 def test_504_no_replay(self):
  with patch.object(x.prev,'dispatch',return_value=(504,b'',{'status':504})) as send:
   with self.assertRaisesRegex(RuntimeError,'HTTP_504'):self.runonce({})
   q={};self.assertEqual(self.snapshot(q),'REJECTED_NO_REPLAY');self.assertIn(x.REL,q['additional_unresolved_attempts'])
   with self.assertRaisesRegex(RuntimeError,'NO_REPLAY'):self.runonce({})
   self.assertEqual(send.call_count,1)
 def test_unknown_no_replay(self):
  with patch.object(x.prev,'dispatch',side_effect=RuntimeError('STOP_NETWORK_AMBIGUOUS_NO_REPLAY')) as send:
   with self.assertRaisesRegex(RuntimeError,'NETWORK_AMBIGUOUS'):self.runonce({})
   q={};self.assertEqual(self.snapshot(q),'UNRESOLVED_NO_REPLAY');self.assertIsNone(q['ledger_sha256'])
   with self.assertRaisesRegex(RuntimeError,'NO_REPLAY'):self.runonce({})
   self.assertEqual(send.call_count,1)
 def test_budget(self):
  with patch.object(x,'CAP',x.Decimal('0')),patch.object(x.prev,'dispatch') as send:
   with self.assertRaisesRegex(RuntimeError,'BUDGET_TOO_LOW'):self.runonce({})
   send.assert_not_called()
 def test_drift(self):
  (self.base/'requests/C0166.json').write_bytes(b'drift')
  with patch.object(x.prev,'dispatch') as send:
   with self.assertRaisesRegex(RuntimeError,'REQUEST_DRIFT'):self.runonce({})
   send.assert_not_called()
 def test_cooldown(self):
  self.c.stop()
  try:
   stamp=datetime.datetime.fromisoformat(self.diag['observed_utc']);self.assertEqual(x.cooldown(self.diag,stamp+datetime.timedelta(seconds=300)),600);self.assertEqual(x.cooldown(self.diag,stamp+datetime.timedelta(seconds=901)),0)
  finally:self.c.start()
 def test_baseline_drift(self):
  with patch.object(x.prior,'baseline',return_value=(self.state,self.s)),patch.object(x.prior,'inspect',return_value=('REJECTED_NO_REPLAY',None,self.entry)):
   with self.assertRaisesRegex(RuntimeError,'V19_5_LEDGER_DRIFT'):x.baseline(self.base,[])
if __name__=='__main__':
 suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromModule(m) for m in (test_resume,test_finish429,test_finish504)]+[unittest.defaultTestLoader.loadTestsFromTestCase(Tests)])
 raise SystemExit(0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1)
