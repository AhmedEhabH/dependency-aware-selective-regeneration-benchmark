import copy, json, os, socket, tempfile, types, unittest
from pathlib import Path as P
from decimal import Decimal as D
from unittest.mock import patch
import preflight60 as p
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  k=P(os.environ.get('V60_V59_KIT',str(p.H.parent/p.V59)))
  cls.v=p.import_pinned('test_original59',k/'preflight59.py',p.RENDER59)
  cls.v.manifest(k,p.MAN59)
  f=P(os.environ.get('V60_V58_REPORT',str(p.H.parent/'T11_V58_RQ3_FROZEN_SCORING_SAFE_RESULT_12b80a22d5ed.zip')))
  cls.r58=cls.v.load(f);cls.v.check_report(cls.r58)
 def setUp(self):
  self.policy={'read':['a.py','b.py'],'write':['a.py'],'guidance':['a.py']};self.q,self.ctx=self.v.render('fix issue',{'a.py':'old\n','b.py':'old\n'},self.policy)
  self.endpoint={'id':p.MODEL,'endpoints':[{'tag':p.ROUTE,'status':0,'pricing':{'prompt':'0.0000003','completion':'0.000001'},'context_length':262144,'max_completion_tokens':65536,'supported_parameters':['max_tokens','temperature']}]}
 def test_original_v58(self):self.assertEqual(len(self.r58['tasks']),19)
 def test_amend(self):
  n=p.amend_request(self.q,self.v);self.assertIn('@@@ NEED_FILE: relative/path.py | one-line reason\n',n['messages'][0]['content']);self.assertNotIn('report NEED_FILE: relative/path.py;',n['messages'][0]['content']);self.assertEqual(n['messages'][1],self.q['messages'][1]);self.assertNotEqual(n,self.q);self.assertEqual({k:x for k,x in n.items() if k!='messages'},{k:x for k,x in self.q.items() if k!='messages'})
 def test_no_mutation(self):
  old=copy.deepcopy(self.q);p.amend_request(self.q,self.v);self.assertEqual(old,self.q)
 def test_drift(self):
  self.q['messages'][0]['content']+=' drift';self.assertRaisesRegex(RuntimeError,'STOP_ORIGINAL_MESSAGES',p.amend_request,self.q,self.v)
 def test_route(self):
  self.q['provider']['allow_fallbacks']=True;self.assertRaisesRegex(RuntimeError,'STOP_REQUEST_CONFIG',p.amend_request,self.q,self.v)
 def test_duplicate_marker(self):self.assertRaisesRegex(RuntimeError,'STOP_OLD_SYSTEM_CONTRACT',p.amend,self.v.SYSTEM+self.v.SYSTEM)
 def test_log_aggregate(self):
  r=p.EXPECTED;self.assertEqual(sum(a['requests'] for a in r['by_arm'].values()),95);self.assertEqual(sum(a['proxy_input_tokens'] for a in r['by_arm'].values()),4243529);self.assertEqual(sum(D(a['historical_byte_guard_usd']) for a in r['by_arm'].values()),D('7.8240809'))
 def test_price(self):
  n=sum(len(m['content'].encode()) for m in self.q['messages']);e={'proxy_input_tokens':12,'prompt_utf8_bytes':n,'context_screen_prompt_tokens':min(n+1024,2072),'context_screen_pass':True,'historical_proxy_input_usd':str(12*p.IN),'historical_proxy_plus_max_output_usd':str(12*p.IN+p.MAXOUT*p.OUT),'historical_byte_guard_usd':str((n+1024)*p.IN+p.MAXOUT*p.OUT)};p.check_old_metrics(e,self.q);e['historical_byte_guard_usd']='0';self.assertRaisesRegex(RuntimeError,'STOP_OLD_PRICE',p.check_old_metrics,e,self.q)
 def test_endpoint(self):self.assertEqual(p.endpoint_check(self.endpoint,211630)['route'],p.ROUTE)
 def test_endpoint_price(self):
  self.endpoint['endpoints'][0]['pricing']['prompt']='0.0000004';self.assertRaisesRegex(RuntimeError,'STOP_ENDPOINT_RATE',p.endpoint_check,self.endpoint,211630)
 def test_endpoint_context(self):
  self.endpoint['endpoints'][0]['context_length']=200000;self.assertRaisesRegex(RuntimeError,'STOP_ENDPOINT_CONTEXT',p.endpoint_check,self.endpoint,211630)
 def test_endpoint_unavailable(self):
  self.endpoint['endpoints'][0]['status']=1;self.assertRaisesRegex(RuntimeError,'STOP_ENDPOINT_UNAVAILABLE',p.endpoint_check,self.endpoint,211630)
 def test_endpoint_parameters(self):
  self.endpoint['endpoints'][0]['supported_parameters']=['max_tokens'];self.assertRaisesRegex(RuntimeError,'STOP_ENDPOINT_PARAMETERS',p.endpoint_check,self.endpoint,211630)
 def test_gate_atomic(self):
  fake=types.SimpleNamespace(parse_response=lambda _:([{'path':'a.py'},{'path':'b.py'}],[],0));r=p.gate(fake,'fixture',{'a.py'});self.assertEqual(r['status'],'SCOPE_DENIAL');self.assertEqual(r['blocks'],[]);self.assertEqual(r['denied'],['b.py'])
 def test_gate_allow(self):
  fake=types.SimpleNamespace(parse_response=lambda _:([{'path':'a.py'}],[{'path':'b.py','reason':'needed'}],0));r=p.gate(fake,'fixture',{'a.py'});self.assertEqual(r['status'],'AUTHORIZED_BLOCKS_ONLY');self.assertEqual(len(r['need_files']),1)
 def test_offline(self):self.assertRaisesRegex(RuntimeError,'STOP_OFFLINE_NETWORK',p.no_net)
 def test_exclusive(self):
  with tempfile.TemporaryDirectory() as d:
   f=P(d)/'x';p.write(f,b'first');self.assertRaises(FileExistsError,p.write,f,b'next');self.assertEqual(f.read_bytes(),b'first')
 def test_adaptive_same_bytes(self):
  for arm in ('HARD_COMPACT','SOFT'):
   policy=self.policy if arm=='HARD_COMPACT' else {'read':['a.py','b.py'],'write':['a.py','b.py'],'guidance':['a.py']};q,_=self.v.render('fix issue',{'a.py':'old\n','b.py':'old\n'},policy);self.assertEqual(p.enc(p.amend_request(q,self.v)),p.enc(p.amend_request(copy.deepcopy(q),self.v)))
if __name__=='__main__':unittest.main(verbosity=2)
