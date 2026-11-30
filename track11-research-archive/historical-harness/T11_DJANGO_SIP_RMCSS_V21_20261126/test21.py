import unittest,tempfile,json,os
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch,MagicMock
import run21 as m
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'input';self.out=Path(self.tmp.name)/'out';self.out.mkdir();self.i='django__django-11740';self.tasks=[{'instance_id':self.i}];self.p=self.root/self.i/'SIP_REQUEST.json';m.put(self.p,{'hello':'test'})
 def tearDown(self):self.tmp.cleanup()
 def req(self):return {'model':m.v6.MODEL,'messages':[{'role':'user','content':'x'}],'temperature':0,'max_tokens':16384,'stream':False,'response_format':{'type':'json_schema','json_schema':{'strict':True}},'provider':{'order':[m.v6.ROUTE],'allow_fallbacks':False,'require_parameters':True}}
 def body(self):return {'model':m.v6.MODEL,'provider':'DeepInfra','usage':{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120,'cost':0.00005}}
 def locked(self):
  d=self.out/self.i;m.put(d/'ATTEMPT_STARTED.json',{'instance_id':self.i,'request_sha256':m.hf(self.p),'max_posts':1});return d
 def accepted(self,body=None,status=200):
  d=self.locked();raw=m.canonical(body or self.body());m.write(d/'RAW_RESPONSE.bin',raw);m.put(d/'HTTP_STATUS.json',{'status':status,'response_sha256':m.sha(raw),'response_bytes':len(raw)});return d
 def test_pins(self):
  r=m.pinned_zip(m.H/'V20_SAFE.zip',m.V20,'REPORT.json');self.assertEqual(r['sip_requests_sealed'],10);self.assertEqual(m.hf(m.H/'ROSTER.json'),m.ROSTER);self.assertEqual(m.v6.load_model(m.H/'deployment_artifact.json')['threshold'],.2);m.pinned_zip(m.H/'V6_SAFE.zip',m.V6,'SIP_RESULT.json')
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
