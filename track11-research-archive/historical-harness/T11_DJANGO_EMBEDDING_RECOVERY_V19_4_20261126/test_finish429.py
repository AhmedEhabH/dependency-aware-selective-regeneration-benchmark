import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal
import finish429 as x
import test_resume
r=x.r

class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.base=Path(self.t.name);(self.base/'groups').mkdir();(self.base/'requests').mkdir();self.specs=[]
  for gid in ['C0065','C0078','C0079','C0173','C0184']:
   b=r.canonical({'input':[gid]});s={'id':gid,'kind':'CODE','keys':[gid],'local_tokens':20,'request_sha256':r.sha(b),'bytes':len(b)};self.specs.append(s);r.write(self.base/'requests'/(gid+'.json'),b);self.attempt(s,429)
  self.attempt(self.specs[0],429,'R1')
 def tearDown(self):self.t.cleanup()
 def attempt(self,s,status,suffix=None):
  d=self.base/('recovery_429' if suffix else 'groups')/(s['id']+('_'+suffix if suffix else ''));d.parent.mkdir(exist_ok=True);d.mkdir();r.put(d/'ATTEMPT_STARTED.json',{'id':s['id'],'request_sha256':s['request_sha256'],'max_posts':1,'status':'POST_MAY_HAVE_BEEN_SENT_NEVER_REPLAY'});r.put(d/'HTTP_STATUS.json',{'status':status});return d
 def scan(self):return x.prev.scan(self.base,self.specs,anchor=False)
 def test_queue_exact(self):
  self.assertEqual([p for s,p in x.queue_for(self.scan())],['recovery_429/C0065_R2','recovery_429/C0078_R1','recovery_429/C0079_R1','recovery_429/C0173_R1','recovery_429/C0184_R1'])
 def test_429_exhaustion_persisted(self):
  self.attempt(self.specs[0],429,'R2');self.attempt(self.specs[1],429,'R1');self.assertEqual(len(x.queue_for(self.scan())),3)
 def test_504_excluded(self):
  s={'id':'C0166'};state=([],[],[s],[],{},[{'path':'groups/C0166','status':'504'}]);self.assertEqual(x.queue_for(state),[])
 def test_accepted_excluded(self):
  state=([],[],[],[],{},[]);self.assertEqual(x.queue_for(state),[])
 def test_unapproved_prior(self):
  s=self.specs[1];state=([],[],[s],[],{},[{'path':'groups/C0078','status':'504'}]);
  with self.assertRaisesRegex(RuntimeError,'NOT_EXPLICIT_429'):x.queue_for(state)
 def test_dispatch_exact_five(self):
  report={}
  with patch.object(x,'scan',side_effect=lambda b,s:self.scan()),patch.object(x.prev,'dispatch',return_value=(200,b'{}',None)) as send,patch.object(r,'validate',return_value=([[1]],{'cost_usd':'0.0000002','prompt_tokens':20})),patch.object(x.time,'sleep'):
   x.execute(self.base,self.specs,self.scan(),'fake-key',report)
  self.assertEqual(send.call_count,5);self.assertEqual(report['accepted_groups'],5);self.assertEqual(x.queue_for(self.scan()),[])
 def test_429_then_success_no_replay(self):
  with patch.object(x,'scan',side_effect=lambda b,s:self.scan()),patch.object(x.prev,'dispatch',side_effect=[(429,b'',{'retry_after_sec':1})]+[(200,b'{}',None)]*4) as send,patch.object(r,'validate',return_value=([[1]],{'cost_usd':'0.0000002','prompt_tokens':20})),patch.object(x.time,'sleep'):
   x.execute(self.base,self.specs,self.scan(),'fake-key',{})
  self.assertEqual(send.call_count,5);self.assertEqual(x.queue_for(self.scan()),[])
 def test_budget_no_send(self):
  with patch.object(x,'CAP',Decimal('0')),patch.object(x.prev,'dispatch') as send:
   with self.assertRaisesRegex(RuntimeError,'BUDGET_TOO_LOW'):x.execute(self.base,self.specs,self.scan(),'fake-key',{})
   send.assert_not_called()
 def test_baseline_rejects_partial(self):
  with self.assertRaisesRegex(RuntimeError,'BASELINE_LEDGER_DRIFT'):x.verify_baseline(self.scan(),self.specs)
 def test_new_504_stops_no_replay(self):
  diag={'status':504,'error_fields':{'code':'504','message':'Worker upstream fetch timed out after 60000ms'},'body_sha256':'a'*64}
  with patch.object(x,'scan',side_effect=lambda b,s:self.scan()),patch.object(x.prev,'dispatch',return_value=(504,b'',diag)) as send,patch.object(x.time,'sleep'):
   with self.assertRaisesRegex(RuntimeError,'NEW_504_QUARANTINED'):x.execute(self.base,self.specs,self.scan(),'fake-key',{})
  self.assertEqual(send.call_count,1);self.assertNotIn('C0065',[s['id'] for s,p in x.queue_for(self.scan())]);self.assertEqual(len(x.queue_for(self.scan())),4)
 def test_pins(self):
  for n,h in x.PINS.items():self.assertEqual(r.hf(x.H/n),h)

if __name__=='__main__':
 suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromModule(test_resume),unittest.defaultTestLoader.loadTestsFromTestCase(Tests)])
 result=unittest.TextTestRunner(verbosity=2).run(suite)
 raise SystemExit(0 if result.wasSuccessful() else 1)
