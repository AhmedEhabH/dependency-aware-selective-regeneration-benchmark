import unittest,tempfile,json,os,sys
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
import run19 as r
class Tests(unittest.TestCase):
 def spec(self):return {'id':'C0001','kind':'CODE','keys':['a','b'],'local_tokens':20,'request_sha256':'x'}
 def raw(self):return {'model':r.MODEL,'data':[{'index':i,'embedding':[float(i+1)]*4096} for i in (1,0)],'usage':{'prompt_tokens':20,'total_tokens':20,'cost':.0000002}}
 def test_pins(self):
  self.assertEqual(r.hf(r.H/'ROSTER.json'),r.RS);self.assertEqual(r.receipt('V18_2_SAFE.zip','ef3876a6bf9383a3653ac53eb5900f04b63eb071707a2bad6bca88c850d4696d')['unique_missing_code_units'],10068)
 def test_batches(self):self.assertEqual(r.split_batches([['a','b','c']],{'a':20000,'b':20000,'c':1},{'a':1,'b':1,'c':1}),[['a'],['b','c']])
 def test_context(self):
  with self.assertRaisesRegex(RuntimeError,'UNIT_CONTEXT_LIMIT'):r.split_batches([['a']],{'a':32761},{'a':1})
 def test_body(self):
  p=json.loads(r.body_for(['x']));self.assertEqual(p,{'model':r.MODEL,'provider':{'order':[r.PROVIDER],'allow_fallbacks':False},'encoding_format':'float','input':['x']})
 def test_response(self):
  v,u=r.validate(r.canonical(self.raw()),self.spec());self.assertEqual(v[0][0],1);self.assertEqual(u['cost_usd'],'2E-7')
 def test_wrong_route(self):
  x=self.raw();x['provider']='other'
  with self.assertRaisesRegex(RuntimeError,'RESPONSE_PROVIDER'):r.validate(r.canonical(x),self.spec())
 def test_bad_index(self):
  x=self.raw();x['data'][0]['index']=0
  with self.assertRaisesRegex(RuntimeError,'VECTOR_CONTRACT'):r.validate(r.canonical(x),self.spec())
 def test_price_drift(self):
  x=self.raw();x['usage']['cost']=.001
  with self.assertRaisesRegex(RuntimeError,'BILLED_RATE_DRIFT'):r.validate(r.canonical(x),self.spec())
 def test_missing_usage(self):
  x=self.raw();del x['usage']['cost']
  with self.assertRaisesRegex(RuntimeError,'USAGE_UNKNOWN'):r.validate(r.canonical(x),self.spec())
 def test_unresolved(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp);(p/'groups'/'C0001').mkdir(parents=True)
   with self.assertRaisesRegex(RuntimeError,'PRIOR_UNRESOLVED'):r.retained(p,self.spec())
 def test_redirect(self):self.assertIsNone(r.NoRedirect().redirect_request(None,None,None,None,None,None))
 def test_budget_no_dispatch(self):
  with tempfile.TemporaryDirectory() as tmp,patch.object(r,'dispatch') as d:
   with self.assertRaisesRegex(RuntimeError,'BUDGET_TOO_LOW'):r.paid(Path(tmp),{'requests':[self.spec()]},Decimal('0.00000001'),'fake',{})
   d.assert_not_called()
 def test_paths(self):
  self.assertTrue(r.safe_path('django/a.py'));self.assertFalse(r.safe_path('../a.py'));self.assertFalse(r.safe_path('C:/a.py'))
if __name__=='__main__':unittest.main(verbosity=2)
