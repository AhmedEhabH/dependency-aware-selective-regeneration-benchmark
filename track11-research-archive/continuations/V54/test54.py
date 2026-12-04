import unittest,tempfile,types,json,zipfile,os
from pathlib import Path as P
from decimal import Decimal as D
from unittest.mock import patch
import acquire54 as v
class Tests(unittest.TestCase):
 def setUp(self):
  self.r=types.SimpleNamespace(MODEL='qwen/qwen3-embedding-8b',PROVIDER='DeepInfra')
  self.s=[{'id':'C0001','kind':'CODE','keys':['a','b'],'local_tokens':200}]
  self.e={'provider_name':'DeepInfra','tag':'deepinfra','status':0,'pricing':{'prompt':'0.00000001','request':'0','completion':'0'},'context_length':32768}
 def data(self,*es):return {'id':self.r.MODEL,'endpoints':list(es)}
 def test_source(self):
  p=P(os.environ['V54_TEST_SOURCE']);self.assertEqual(v.p.hf(p),v.SOURCE)
  with zipfile.ZipFile(p) as z:
   self.assertIsNone(z.testzip());r=json.loads(z.read('REPORT.json'))
  self.assertEqual(r['selection_seal_sha256'],v.SEAL);self.assertEqual(r['private_plan_sha256'],v.PLAN);self.assertEqual(r['embedding_code_requests']+r['embedding_query_requests'],127)
 def test_guard(self):self.assertEqual(v.guard(self.s[0]),D('.00000232'))
 def test_endpoint(self):self.assertEqual(v.endpoint(self.data(self.e),self.r,self.s)['tag'],'deepinfra')
 def test_unavailable(self):
  with self.assertRaisesRegex(RuntimeError,'ENDPOINT_UNAVAILABLE'):v.endpoint(self.data(dict(self.e,status=-5)),self.r,self.s)
 def test_price(self):
  with self.assertRaisesRegex(RuntimeError,'RATE_DRIFT'):v.endpoint(self.data(dict(self.e,pricing={'prompt':'.00000002'})),self.r,self.s)
 def test_context(self):
  with self.assertRaisesRegex(RuntimeError,'CONTEXT_SCREEN'):v.endpoint(self.data(dict(self.e,context_length=100)),self.r,self.s)
 def test_no_fallback(self):
  with self.assertRaisesRegex(RuntimeError,'ENDPOINT_ROUTE'):v.endpoint(self.data(dict(self.e,tag='venice',provider_name='Venice')),self.r,self.s)
  with self.assertRaisesRegex(RuntimeError,'ENDPOINT_ROUTE'):v.endpoint(self.data(self.e,self.e),self.r,self.s)
 def test_existing_dispatch(self):
  with tempfile.TemporaryDirectory() as d:
   with patch.object(v,'get_check') as g:
    with self.assertRaises(FileExistsError):v.execute(P(d),P(d),self.s,self.r,'key',{})
    g.assert_not_called()
 def test_429_lock(self):
  with tempfile.TemporaryDirectory() as d:
   root=P(d);(root/'embedding_requests').mkdir();body=b'{}';(root/'embedding_requests'/'C0001.json').write_bytes(body);s=dict(self.s[0],request_sha256=v.p.sha(body));base=root/'dispatch';self.r.put=v.p.put
   def write(f,b):
    with f.open('xb') as x:x.write(b)
   self.r.write=write;rep={'new_embedding_posts':0,'new_model_posts':0}
   with patch.object(v,'get_check',return_value={}),patch.object(v,'http',return_value=(b'{"error":"limit"}',{'http':429})) as h:
    with self.assertRaisesRegex(RuntimeError,'HTTP_429_NO_REPLAY'):v.execute(root,base,[s],self.r,'secret',rep)
    self.assertEqual(h.call_count,1);self.assertEqual(rep['new_embedding_posts'],1);self.assertTrue((base/'groups'/'C0001'/'ATTEMPT_STARTED.json').exists());self.assertTrue((base/'groups'/'C0001'/'RAW_RESPONSE.bin').exists())
    with self.assertRaises(FileExistsError):v.execute(root,base,[s],self.r,'secret',rep)
    self.assertEqual(h.call_count,1)
if __name__=='__main__':unittest.main(verbosity=2)
