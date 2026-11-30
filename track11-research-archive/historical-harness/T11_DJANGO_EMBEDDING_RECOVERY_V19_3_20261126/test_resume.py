import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal
import resume19_3 as x
r=x.r
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.base=Path(self.t.name);(self.base/'groups').mkdir();(self.base/'requests').mkdir();self.specs=[]
  for i in range(65,69):
   gid=f'C{i:04d}';b=r.canonical({'input':[gid]});s={'id':gid,'kind':'CODE','keys':[gid],'local_tokens':20,'request_sha256':r.sha(b),'bytes':len(b)};self.specs.append(s);r.write(self.base/'requests'/(gid+'.json'),b)
 def tearDown(self):self.t.cleanup()
 def attempt(self,i,status,rec=False):
  s=self.specs[i];p=self.base/('recovery_429' if rec else 'groups')/(s['id']+('_R1' if rec else ''));p.parent.mkdir(exist_ok=True);p.mkdir();r.put(p/'ATTEMPT_STARTED.json',{'id':s['id'],'request_sha256':s['request_sha256'],'max_posts':1});
  if status is not None:r.put(p/'HTTP_STATUS.json',{'status':status})
  if status==200:
   r.put(p/'RESPONSE_HASH.json',{'sha256':'mock'});r.put(p/'PRIVATE_UNIT_VECTORS.json',{});r.put(p/'ACCEPTED.json',{**s,'usage':{'cost_usd':'0.0000002','prompt_tokens':20},'vectors_file_sha256':r.hf(p/'PRIVATE_UNIT_VECTORS.json')})
 def scan(self):return x.scan(self.base,self.specs,anchor=False)
 def timeout(self,i):
  self.attempt(i,504);p=self.base/'groups'/self.specs[i]['id'];m=r.load(p/'ATTEMPT_STARTED.json');m['status']='POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY';(p/'ATTEMPT_STARTED.json').write_bytes(r.canonical(m));r.put(p/'ERROR_DIAGNOSTIC.json',{'status':504,'error_fields':{'code':'504','message':'Worker upstream fetch timed out after 60000ms'},'body_sha256':'a'*64})
 def test_504_quarantine(self):
  self.timeout(0);self.attempt(1,200);state=self.scan();report=x.summarize(state);self.assertEqual(report['blocked_504_groups'],['C0065']);self.assertEqual(report['deferred_groups'],[]);self.assertEqual(report['unsent_groups'],2);self.assertEqual(report['failed_429_attempts'],[]);self.assertEqual(report['quarantined_504_attempts'],['groups/C0065']);self.assertGreater(Decimal(report['estimated_failed_attempt_reserve_usd']),0)
 def test_504_no_replay(self):
  self.timeout(0);self.attempt(0,429,True)
  with self.assertRaisesRegex(RuntimeError,'REPLAY_AFTER_AMBIGUOUS'):self.scan()
 def test_504_no_diagnostic(self):
  self.timeout(0);(self.base/'groups/C0065/ERROR_DIAGNOSTIC.json').unlink()
  with self.assertRaises(FileNotFoundError):self.scan()
 def test_504_conflict(self):
  self.timeout(0);r.put(self.base/'groups/C0065/ACCEPTED.json',{})
  with self.assertRaisesRegex(RuntimeError,'504_CONFLICT'):self.scan()
 def test_504_resume_only_fresh(self):
  self.timeout(0);self.attempt(1,200);state=self.scan();report={}
  with patch.object(x,'scan',side_effect=lambda b,s:x_scan(b,s,anchor=False)),patch.object(x,'dispatch',return_value=(200,b'{}',None)) as send,patch.object(r,'validate',return_value=([[1]],{'cost_usd':'0.0000002','prompt_tokens':20})),patch.object(x.time,'sleep'):
   x.execute(self.base,self.specs,state,'fake-secret',report)
  self.assertEqual(send.call_count,2);self.assertEqual(report['status'],'UNSENT_COMPLETE_QUARANTINE_REVIEW_REQUIRED');self.assertEqual(report['blocked_504_groups'],['C0065']);self.assertEqual(report['unsent_groups'],0)
 def test_new_504_stop_and_resume(self):
  state=self.scan();report={};diag={'status':504,'error_fields':{'code':'504','message':'Worker upstream fetch timed out after 60000ms'},'body_sha256':'a'*64}
  with patch.object(x,'dispatch',return_value=(504,b'',diag)) as send,patch.object(x.time,'sleep'):
   with self.assertRaisesRegex(RuntimeError,'NEW_504_QUARANTINED'):x.execute(self.base,self.specs,state,'fake-secret',report)
  self.assertEqual(send.call_count,1);self.assertEqual(report['blocked_504_groups'],['C0065']);self.assertEqual(report['unsent_groups'],3);self.assertEqual(x.summarize(self.scan())['next_group'],'C0066')
 def test_504_wrong_message(self):
  self.timeout(0);p=self.base/'groups/C0065/ERROR_DIAGNOSTIC.json';d=r.load(p);d['error_fields']['message']='unclassified';p.write_bytes(r.canonical(d))
  with self.assertRaisesRegex(RuntimeError,'504_DIAGNOSTIC_UNVERIFIED'):self.scan()
 def test_pins(self):
  for n,h in x.PINS.items():self.assertEqual(r.hf(x.H/n),h)
 def test_defer_and_hole(self):
  self.attempt(0,429);self.attempt(0,429,True);self.attempt(1,200);state=self.scan();self.assertEqual([s['id'] for s in state[1]],['C0067','C0068']);self.assertEqual([s['id'] for s in state[2]],['C0065']);self.assertEqual(len(state[3]),2)
 def test_ambiguous(self):
  self.attempt(0,None)
  with self.assertRaisesRegex(RuntimeError,'UNRESOLVED'):self.scan()
 def test_non429(self):
  self.attempt(0,503)
  with self.assertRaisesRegex(RuntimeError,'NON429'):self.scan()
 def test_replay_after_accept(self):
  self.attempt(0,200);self.attempt(0,429,True)
  with self.assertRaisesRegex(RuntimeError,'REPLAY_AFTER_ACCEPT'):self.scan()
 def test_conflict(self):
  self.attempt(0,429);r.put(self.base/'groups/C0065/ACCEPTED.json',{})
  with self.assertRaisesRegex(RuntimeError,'429_CONFLICT'):self.scan()
 def test_429_skips_and_continues(self):
  self.attempt(0,429);self.attempt(0,429,True);state=self.scan();report={}
  with patch.object(x,'scan',side_effect=lambda b,s:x_scan(b,s,anchor=False)),patch.object(x,'dispatch',side_effect=[(429,b'',{'retry_after_sec':90}),(200,b'{}',None),(200,b'{}',None)]) as send,patch.object(r,'validate',return_value=([[1]],{'cost_usd':'0.0000002','prompt_tokens':20})),patch.object(x.time,'sleep') as sleep:
   x.execute(self.base,self.specs,state,'fake-secret',report)
  self.assertEqual(send.call_count,3);self.assertEqual(report['status'],'UNSENT_COMPLETE_QUARANTINE_REVIEW_REQUIRED');self.assertEqual(report['deferred_groups'],['C0065','C0066']);self.assertIn(90,[c.args[0] for c in sleep.call_args_list]);self.assertEqual(report['accepted_groups'],2);self.assertEqual(self.scan()[1],[])
 def test_consecutive_stop(self):
  self.attempt(0,429);state=self.scan();report={}
  with patch.object(x,'dispatch',return_value=(429,b'',{'retry_after_sec':1})) as send,patch.object(x.time,'sleep'):
   with self.assertRaisesRegex(RuntimeError,'CONSECUTIVE'):x.execute(self.base,self.specs,state,'secret',report)
  self.assertEqual(send.call_count,2);self.assertEqual([s['id'] for s in self.scan()[1]],['C0068'])
 def test_unknown_network_no_replay(self):
  state=self.scan()
  with patch.object(x,'dispatch',side_effect=RuntimeError('STOP_NETWORK_AMBIGUOUS_NO_REPLAY')),patch.object(x.time,'sleep'):
   with self.assertRaisesRegex(RuntimeError,'AMBIGUOUS'):x.execute(self.base,self.specs,state,'secret',{})
  with self.assertRaisesRegex(RuntimeError,'UNRESOLVED'):self.scan()
 def test_long_cooldown(self):
  state=self.scan()
  with patch.object(x,'dispatch',return_value=(429,b'',{'retry_after_sec':301})) as send,patch.object(x.time,'sleep'):
   with self.assertRaisesRegex(RuntimeError,'LONG_COOLDOWN'):x.execute(self.base,self.specs,state,'secret',{})
  self.assertEqual(send.call_count,1)
 def test_budget(self):
  with patch.object(x,'CAP',Decimal('0.00000001')),patch.object(x,'dispatch') as send:
   with self.assertRaisesRegex(RuntimeError,'BUDGET'):x.execute(self.base,self.specs,self.scan(),'secret',{})
   send.assert_not_called()
 def test_diagnostic(self):
  b=r.canonical({'error':{'message':'Bearer secret123 and sk-test-abcdefghi','metadata':{'provider_name':'DeepInfra','raw':'secret123'}}});d=x.diagnostic(b,{'Retry-After':'99'},'secret123',429);self.assertEqual(d['retry_after_sec'],99);self.assertNotIn('secret123',str(d));self.assertNotIn('sk-test-abcdefghi',str(d))
 def test_ledger_changes(self):
  a=x.summarize(self.scan())['ledger_sha256'];self.attempt(0,429);b=x.summarize(self.scan())['ledger_sha256'];self.assertNotEqual(a,b)
 def test_no_send_when_deferred_only(self):
  for i in range(4):self.attempt(i,429)
  report=x.summarize(self.scan());x.finish(self.base,self.scan(),report);self.assertEqual(report['status'],'UNSENT_COMPLETE_QUARANTINE_REVIEW_REQUIRED');self.assertIsNone(report['next_group'])
x_scan=x.scan
if __name__=='__main__':unittest.main(verbosity=2)
