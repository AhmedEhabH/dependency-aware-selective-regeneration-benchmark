import unittest,tempfile,json,os
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch,MagicMock
import run36 as m
import telemetry36 as tm
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'input';self.out=Path(self.tmp.name)/'out';self.out.mkdir();self.i='django__django-11740';self.tasks=[{'instance_id':self.i}];self.p=self.root/self.i/'SIP_REQUEST.json';m.put(self.p,{'hello':'test'});m.EXPECTED_REQUESTS[self.i]=m.hf(self.p)
 def tearDown(self):self.tmp.cleanup()
 def req(self):return {'model':m.v6.MODEL,'messages':[{'role':'user','content':'x'}],'temperature':0,'max_tokens':16384,'stream':False,'response_format':{'type':'json_schema','json_schema':{'strict':True}},'provider':{'order':[m.v6.ROUTE],'allow_fallbacks':False,'require_parameters':True}}
 def body(self):return {'model':m.v6.MODEL,'provider':'DeepInfra','usage':{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120,'cost':0.00005}}
 def locked(self):
  d=self.out/self.i;m.put(d/'ATTEMPT_STARTED.json',{'instance_id':self.i,'request_sha256':m.hf(self.p),'max_posts':1});return d
 def accepted(self,body=None,status=200):
  d=self.locked();raw=m.canonical(body or self.body());m.write(d/'RAW_RESPONSE.bin',raw);m.put(d/'HTTP_STATUS.json',{'status':status,'response_sha256':m.sha(raw),'response_bytes':len(raw)});return d
 def test_pins(self):
  r,p=m.chain();self.assertEqual(r['sip_requests_sealed'],18);self.assertEqual(len(p['cohort_ids']),18);self.assertEqual(m.v6.load_model(m.H/'deployment_artifact.json')['threshold'],.2)
 def test_missing_telemetry(self):
  x=tm.normalized(self.body(),{});self.assertIsNone(x['cached_input_tokens']);self.assertIsNone(x['provider_ttft_seconds']);self.assertIsNone(x['reasoning_tokens'])
 def test_token_subsets(self):
  b=self.body();b['usage']['prompt_tokens_details']={'cached_tokens':60};b['usage']['completion_tokens_details']={'reasoning_tokens':5};x=tm.normalized(b,{'response_wall_seconds':2});self.assertEqual(x['uncached_input_tokens'],40);self.assertEqual(x['output_tokens'],20);self.assertEqual(x['reasoning_tokens'],5);self.assertEqual(x['effective_output_tokens_per_response_second'],10)
 def test_partial_aggregate(self):
  a=tm.aggregate([{'normalized_telemetry':tm.normalized(self.body(),{})},{}]);self.assertEqual(a['input_tokens']['n_observed'],1);self.assertEqual(a['input_tokens']['n_assigned'],2);self.assertIsNone(a['cached_input_tokens']['sum_observed'])
 def test_unknown_blocks_other_posts(self):
  self.locked();r,q,k,rv,p=m.scan(self.root,self.out,self.tasks)
  with self.assertRaises(RuntimeError):m.budget_gate(r,k,rv,p)
 def test_request_drift_before_post(self):
  self.p.write_bytes(b'drift')
  with patch.object(m.urllib.request,'build_opener') as fake:
   with self.assertRaises(RuntimeError):m.dispatch(self.p,self.out/self.i,self.i,'FAKE_TEST_KEY')
   fake.assert_not_called()
 def test_header_allowlist(self):
  self.assertEqual(tm.safe_headers({'Server-Timing':'x;dur=2','Set-Cookie':'secret','Authorization':'secret'}),{'Server-Timing':'x;dur=2'})
 def test_backfill_missing_timing(self):
  receipt={'accepted_groups':204,'status':'FRESH_EMBEDDINGS_COMPLETE_EXPLORATORY_ONLY_BILLING_PENDING','accepted_usage_receipts':[{'id':'C0001','kind':'CODE','usage':{'prompt_tokens':100,'total_tokens':100},'response_sha256':'abc'}]}
  with patch.object(m,'pinned_zip',return_value=receipt):
   v=m.embedding_telemetry(self.root,self.out)
  self.assertEqual(v['unavailable_count'],1);self.assertIsNone(v['summary']['ALL']['sum_observed'])
 def test_contract(self):m.contract(self.req(),{1:'a.py'},1)
 def test_fallback(self):
  r=self.req();r['provider']['allow_fallbacks']=True
  with self.assertRaises(RuntimeError):m.contract(r,{1:'a.py'},1)
 def test_map(self):
  with self.assertRaises(RuntimeError):m.contract(self.req(),{2:'a.py'},1)
 def test_unsent(self):
  r,q,k,rv,p=m.scan(self.root,self.out,self.tasks);self.assertEqual(q,[self.i]);self.assertEqual(k,0);self.assertGreater(p,0)
 def test_unknown_no_replay(self):
  self.locked();r,q,k,rv,p=m.scan(self.root,self.out,self.tasks);self.assertEqual(q,[]);self.assertGreater(rv,0);self.assertEqual(p,0)
 def test_accepted_no_replay(self):
  self.accepted();r,q,k,rv,p=m.scan(self.root,self.out,self.tasks);self.assertEqual(q,[]);self.assertEqual(k,Decimal('0.00005'));self.assertEqual(rv,0);self.assertTrue(r[0]['price_guard_pass'])
 def test_error_reserve(self):
  self.accepted({'error':'busy'},429);r,q,k,rv,p=m.scan(self.root,self.out,self.tasks);self.assertEqual(q,[]);self.assertGreater(rv,0)
 def test_raw_drift(self):
  d=self.accepted();(d/'RAW_RESPONSE.bin').write_text('bad')
  with self.assertRaises(RuntimeError):m.scan(self.root,self.out,self.tasks)
 def test_orphan(self):
  (self.out/self.i).mkdir()
  with self.assertRaises(RuntimeError):m.scan(self.root,self.out,self.tasks)
 def test_budget(self):
  with self.assertRaises(RuntimeError):m.budget_gate([],Decimal(0),Decimal(0),Decimal(1))
 def test_price_drift(self):
  b=self.body();b['usage']['cost']=1;self.accepted(b);r,q,k,rv,p=m.scan(self.root,self.out,self.tasks)
  with self.assertRaises(RuntimeError):m.budget_gate(r,k,rv,p)
 def test_bad_usage(self):
  b=self.body();b['usage']['total_tokens']=1
  with self.assertRaises(RuntimeError):m.usage(b)
 def test_dispatch_mock(self):
  resp=MagicMock();resp.__enter__.return_value=resp;resp.status=200;resp.read.return_value=m.canonical(self.body());op=MagicMock();op.open.return_value=resp
  with patch.object(m.urllib.request,'build_opener',return_value=op):m.dispatch(self.p,self.out/self.i,self.i,'FAKE_TEST_KEY')
  self.assertEqual(op.open.call_count,1);self.assertEqual(m.scan(self.root,self.out,self.tasks)[1],[])
  with patch.object(m.urllib.request,'build_opener') as fake:
   with self.assertRaises(FileExistsError):m.dispatch(self.p,self.out/self.i,self.i,'FAKE_TEST_KEY')
   fake.assert_not_called()
 def test_transport_unknown(self):
  op=MagicMock();op.open.side_effect=TimeoutError()
  with patch.object(m.urllib.request,'build_opener',return_value=op):
   with self.assertRaises(TimeoutError):m.dispatch(self.p,self.out/self.i,self.i,'FAKE_TEST_KEY')
  self.assertEqual(m.scan(self.root,self.out,self.tasks)[1],[])
 def test_no_redirect(self):self.assertIsNone(m.NoRedirect().redirect_request(None,None,302,'',{},'https://example.com'))
if __name__=='__main__':unittest.main(verbosity=2)
