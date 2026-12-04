import copy, json, os, tempfile, unittest
from pathlib import Path
import prepare55 as v
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.r=v.load(Path(os.environ['V55_TEST_SOURCE']),v.PIN54)
 def test_summary(self):
  s=v.summary(self.r);self.assertEqual(s,json.loads((v.H/'V54_SUMMARY.json').read_bytes()));self.assertEqual(s['total']['input_tokens'],1286304);self.assertEqual(s['total']['cost_usd'],'0.01286304')
 def test_source_tamper(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'bad.zip';p.write_bytes(Path(os.environ['V55_TEST_SOURCE']).read_bytes()+b'x')
   with self.assertRaisesRegex(RuntimeError,'STOP_SOURCE_PIN'):v.load(p,v.PIN54)
 def test_duplicate(self):
  r=copy.deepcopy(self.r);r['accepted_usage_receipts'][1]['normalized_telemetry']['response_id']=r['accepted_usage_receipts'][0]['normalized_telemetry']['response_id']
  with self.assertRaisesRegex(RuntimeError,'STOP_DUPLICATE_RESPONSE'):v.summary(r)
 def test_usage_join(self):
  r=copy.deepcopy(self.r);r['accepted_usage_receipts'][0]['usage']['prompt_tokens']+=1
  with self.assertRaisesRegex(RuntimeError,'STOP_USAGE_JOIN'):v.summary(r)
 def test_cost(self):
  r=copy.deepcopy(self.r);r['known_cost_usd']='0.01'
  with self.assertRaisesRegex(RuntimeError,'STOP_TOTALS'):v.summary(r)
 def data(self):return {'id':'qwen/qwen3-coder','endpoints':[{'tag':'deepinfra/turbo','status':0,'pricing':{'prompt':'0.0000003','completion':'0.000001'},'context_length':262144,'max_completion_tokens':65536,'supported_parameters':['max_tokens','temperature','response_format']}]}
 def test_endpoint(self):self.assertEqual(v.endpoint(self.data(),[{'context_screen_tokens':100000}])['tag'],'deepinfra/turbo')
 def test_unavailable(self):
  d=self.data();d['endpoints'][0]['status']=-5
  with self.assertRaisesRegex(RuntimeError,'STOP_SIP_ENDPOINT_UNAVAILABLE'):v.endpoint(d,[{'context_screen_tokens':100}])
 def test_no_fallback(self):
  d=self.data();d['endpoints'][0]['tag']='venice/fp8'
  with self.assertRaisesRegex(RuntimeError,'STOP_SIP_ROUTE'):v.endpoint(d,[{'context_screen_tokens':100}])
 def test_rate(self):
  d=self.data();d['endpoints'][0]['pricing']['prompt']='0.00000031'
  with self.assertRaisesRegex(RuntimeError,'STOP_SIP_RATE'):v.endpoint(d,[{'context_screen_tokens':100}])
 def test_context(self):
  with self.assertRaisesRegex(RuntimeError,'STOP_SIP_CONTEXT'):v.endpoint(self.data(),[{'context_screen_tokens':260000}])
 def test_parameters(self):
  d=self.data();d['endpoints'][0]['supported_parameters'].remove('response_format')
  with self.assertRaisesRegex(RuntimeError,'STOP_SIP_PARAMETERS'):v.endpoint(d,[{'context_screen_tokens':100}])
if __name__=='__main__':unittest.main(verbosity=2)
