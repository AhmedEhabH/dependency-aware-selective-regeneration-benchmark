import unittest,tempfile,types,io,json,decimal
from unittest.mock import patch
import dispatch40 as d
from pathlib import Path
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.prior=self.root/'prior';self.e={'instance_id':'django__django-1','model':'QWEN','arm':'BM25','guard_usd':'0.1','context_screen_prompt_tokens':1000};self.q={'model':'qwen/qwen3-coder','provider':{'order':['deepinfra/turbo'],'allow_fallbacks':False},'temperature':0,'max_tokens':16384,'usage':{'include':True},'messages':[{'role':'system','content':'s'},{'role':'user','content':'u'}]};p=d.reqpath(self.prior,self.e);p.parent.mkdir(parents=True);p.write_bytes(d.enc(self.q));self.e['request_sha256']=d.hf(p);self.body={'model':'qwen/qwen3-coder','provider':'DeepInfra','id':'test','choices':[{'finish_reason':'stop','message':{'content':'test'}}],'usage':{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120,'cost':.00005,'prompt_tokens_details':{'cached_tokens':0},'completion_tokens_details':{'reasoning_tokens':0}}}
 def test_real_report(self):
  r=d.source();self.assertEqual(len(d.expected_order([x['instance_id'] for x in r['tasks']])),144);self.assertEqual(sum(d.guard(t['requests'][a]['prompt_utf8_bytes'],m) for t in r['tasks'] for a in d.ARMS for m in d.MODELS),d.D('26.5314540'))
 def test_unsent(self):self.assertEqual(d.scan(self.root,[self.e])[0]['state'],'UNSENT')
 def mockpost(self,body=None,code=200):
  body=self.body if body is None else body
  class Resp(io.BytesIO):pass
  x=Resp(d.enc(body));x.status=code;x.headers={};o=types.SimpleNamespace(open=lambda *a,**k:x)
  with patch.object(d,'opener',return_value=o):d.post(self.root,self.prior,self.e,'fake-secret')
  return d.scan(self.root,[self.e])[0]
 def test_accepted(self):
  r=self.mockpost();self.assertTrue(d.accepted(r));self.assertEqual(r['normalized_telemetry']['cached_input_tokens'],0);self.assertIsNone(r['normalized_telemetry']['cache_write_tokens']);d.gate([r]);self.assertEqual(d.totals([r])[0],d.D('.00005'))
 def test_no_replay(self):
  self.mockpost()
  with self.assertRaises(FileExistsError):d.post(self.root,self.prior,self.e,'fake-secret')
 def test_429(self):
  r=self.mockpost({'error':{'code':429}},429);self.assertEqual(r['transport']['http'],429);self.assertEqual(d.totals([r])[1],d.D('.1'))
  with self.assertRaises(RuntimeError):d.gate([r])
 def test_unknown(self):
  o=types.SimpleNamespace(open=lambda *a,**k: (_ for _ in ()).throw(TimeoutError()))
  with patch.object(d,'opener',return_value=o):d.post(self.root,self.prior,self.e,'fake-secret')
  r=d.scan(self.root,[self.e])[0];self.assertIsNone(r['transport']['http']);self.assertFalse(d.accepted(r))
  with self.assertRaises(RuntimeError):d.gate([r])
 def test_raw_drift(self):
  self.mockpost();(d.loc(self.root,self.e)/'RAW_RESPONSE.bin').write_text('bad')
  with self.assertRaises(RuntimeError):d.scan(self.root,[self.e])
 def test_wire_drift(self):
  d.reqpath(self.prior,self.e).write_text('bad')
  with self.assertRaises(RuntimeError):d.post(self.root,self.prior,self.e,'fake-secret')
  self.assertFalse(d.loc(self.root,self.e).exists())
 def test_bad_usage(self):
  self.body['usage']['total_tokens']=0;r=self.mockpost();self.assertFalse(d.accepted(r))
 def test_route_drift(self):
  self.body['provider']='OTHER';r=self.mockpost();self.assertFalse(d.accepted(r));self.assertEqual(d.totals([r])[0],d.D('.00005'))
 def test_budget(self):
  with self.assertRaises(RuntimeError):d.gate([dict(self.e,state='UNSENT',guard_usd='31')])
 def test_endpoint(self):
  ep={'tag':'deepinfra/turbo','status':0,'pricing':{'prompt':'.0000003','completion':'.000001'},'supported_parameters':['max_tokens'],'context_length':262144,'max_completion_tokens':65536};x={'id':'qwen/qwen3-coder','endpoints':[ep]};self.assertTrue(d.endpoint_check(x,'QWEN',[self.e])['context_screen_only']);ep['context_length']=100
  with self.assertRaises(RuntimeError):d.endpoint_check(x,'QWEN',[self.e])
  ep['context_length']=262144;ep['pricing']['prompt']='.000001'
  with self.assertRaises(RuntimeError):d.endpoint_check(x,'QWEN',[self.e])
 def test_secret(self):
  r=self.mockpost({'error':'fake-secret'},429);self.assertIsNone(r['transport']['http']);self.assertFalse((d.loc(self.root,self.e)/'RAW_RESPONSE.bin').exists())
 def test_fallback(self):
  self.q['provider']['allow_fallbacks']=True
  with self.assertRaises(RuntimeError):d.validate(d.enc(self.q),'QWEN')
 def test_no_redirect(self):self.assertIsNone(d.NoRedirect().redirect_request(None,None,None,None,None,None))
if __name__=='__main__':unittest.main(verbosity=2)
