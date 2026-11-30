import unittest,tempfile,json,os
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
import run34 as m
import run19 as r
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.base=Path(self.tmp.name);(self.base/'requests').mkdir();self.specs=[]
  for i in range(2):
   b=r.body_for(['example'+str(i)]);s={'id':f'C{i+1:04d}','kind':'CODE','keys':[r.sha(('example'+str(i)).encode())],'local_tokens':10,'request_sha256':r.sha(b),'bytes':len(b)};self.specs.append(s);r.write(self.base/'requests'/(s['id']+'.json'),b)
  self.report={'new_embedding_posts':0};self.calls=0
 def tearDown(self):self.tmp.cleanup()
 def transport(self,b,key):
  self.calls+=1;return 200,r.canonical({'model':r.MODEL,'provider':r.PROVIDER,'data':[{'index':0,'embedding':[1.0]*4096}],'usage':{'prompt_tokens':10,'total_tokens':10,'cost':0.0000001}})
 def runpaid(self,fn=None,cap='0.10'):
  m.execute(self.base,self.base,{'requests':self.specs},Decimal(cap),'synthetic-test-key',self.report,transport=fn or self.transport,sleep=lambda _:None)
 def test_real_chain(self):self.assertEqual(m.chain()[0]['code_calls'],186)
 def test_complete_no_repeat(self):
  self.runpaid();self.assertEqual(self.calls,2);self.assertEqual(self.report['accepted_groups'],2);self.runpaid();self.assertEqual(self.calls,2)
 def test_budget(self):
  with self.assertRaisesRegex(RuntimeError,'BUDGET_ESTIMATE'):self.runpaid(cap='0.00000001')
  self.assertEqual(self.calls,0)
 def test_max_budget(self):
  with self.assertRaisesRegex(RuntimeError,'CAP'):self.runpaid(cap='0.11')
  self.assertEqual(self.calls,0)
 def test_http_no_replay(self):
  def fail(*a):self.calls+=1;return 429,b''
  with self.assertRaisesRegex(RuntimeError,'HTTP_429'):self.runpaid(fail)
  with self.assertRaisesRegex(RuntimeError,'UNRESOLVED'):self.runpaid()
  self.assertEqual(self.calls,1)
 def test_ambiguous_no_replay(self):
  def fail(*a):self.calls+=1;raise TimeoutError()
  with self.assertRaises(TimeoutError):self.runpaid(fail)
  with self.assertRaisesRegex(RuntimeError,'UNRESOLVED'):self.runpaid()
  self.assertEqual(self.calls,1)
 def test_request_drift(self):
  (self.base/'requests'/'C0001.json').write_bytes(b'changed')
  with self.assertRaisesRegex(RuntimeError,'REQUEST_OR_SECRET_DRIFT'):self.runpaid()
  self.assertEqual(self.calls,0)
 def test_receipt_tamper(self):
  self.runpaid();(self.base/'groups'/'C0001'/'PRIVATE_UNIT_VECTORS.json').write_bytes(b'{}')
  with self.assertRaisesRegex(RuntimeError,'UNRESOLVED'):self.runpaid()
  self.assertEqual(self.calls,2)
 def test_cache_row(self):
  f=self.base/'v.json';k='a'*64;r.put(f,{'unit_hashes':[k],'vectors':[[1]*4096]});p={'cached_unit_sources':{k:{'vector_file':str(f),'vector_sha256':r.hf(f),'row':0}}};self.assertEqual(m.verify_cache(p),1);p['cached_unit_sources'][k]['row']=1
  with self.assertRaisesRegex(RuntimeError,'CACHE_ROW'):m.verify_cache(p)
 def test_bad_vector(self):self.assertFalse(m.valid_vector([0]*4096));self.assertFalse(m.valid_vector([float('nan')]*4096))
 def test_secret_response(self):
  with self.assertRaisesRegex(RuntimeError,'SECRET_RESPONSE'):self.runpaid(lambda *a:(200,b'synthetic-test-key'))
  self.assertFalse((self.base/'groups'/'C0001'/'RAW_RESPONSE.bin').exists())
 def test_partial_preserved(self):
  def fail(b,k):
   if self.calls==1:self.calls+=1;return 504,b''
   return self.transport(b,k)
  with self.assertRaisesRegex(RuntimeError,'HTTP_504'):self.runpaid(fail)
  with self.assertRaisesRegex(RuntimeError,'UNRESOLVED'):m.collect(self.base,self.specs,self.report)
  self.assertEqual(self.report['accepted_groups'],1);self.assertEqual(self.report['unresolved_or_invalid_groups'],['C0002'])
if __name__=='__main__':unittest.main(verbosity=2)
