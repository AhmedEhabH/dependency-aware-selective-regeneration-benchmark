import acquire56 as m
import unittest, os, tempfile, json
from types import SimpleNamespace as NS
from unittest.mock import patch
from pathlib import Path as P
from decimal import Decimal as D
class Tests(unittest.TestCase):
 def test_source(self):
  if not os.environ.get('V56_TEST_SOURCE'):self.skipTest('Source path not supplied')
  r=m.load(P(os.environ['V56_TEST_SOURCE']),m.PIN55);self.assertEqual(m.summary(r),m.read(m.H/'V55_SUMMARY.json'))
  r['sip_requests_sealed']=18
  with self.assertRaises(RuntimeError):m.summary(r)
 def test_guard(self):self.assertEqual(m.guard({'prompt_utf8_bytes':100}),D('.0167212'))
 def test_usage(self):
  u={'prompt_tokens':2,'completion_tokens':3,'total_tokens':5,'cost':.0000036};self.assertEqual(m.usage({'usage':u})[1],D('.0000036'))
  for change in ({'total_tokens':6},{'cost':-1},{'prompt_tokens':True}):
   with self.assertRaises(RuntimeError):m.usage({'usage':{**u,**change}})
 def req(self):
  return {'model':'qwen/qwen3-coder','messages':[{'role':'user','content':'abc'}],'temperature':0,'max_tokens':16384,'stream':False,'response_format':{'type':'json_schema','json_schema':{'name':'real_commit_p1_common','strict':True,'schema':{'mock':1}}},'provider':{'order':['deepinfra/turbo'],'allow_fallbacks':False,'require_parameters':True}}
 def spec(self):
  s={'prompt_utf8_bytes':3,'context_screen_tokens':3};s['historical_guard_usd']=str(m.guard(s));return s
 def test_contract(self):m.contract(self.req(),{1:'a.py'},[{'path':'a.py'}],self.spec(),NS(p1_common_schema=lambda n:{'mock':n}))
 def test_no_fallback(self):
  req=self.req();req['provider']['allow_fallbacks']=True
  with self.assertRaises(RuntimeError):m.contract(req,{1:'a.py'},[{'path':'a.py'}],self.spec(),NS(p1_common_schema=lambda n:{'mock':n}))
 def test_map(self):
  with self.assertRaises(RuntimeError):m.contract(self.req(),{2:'a.py'},[{'path':'a.py'}],self.spec(),NS(p1_common_schema=lambda n:{'mock':n}))
 def simulate(self,mode):
  with tempfile.TemporaryDirectory() as tmp:
   root=P(tmp);q=[];sent=[]
   for j in range(19):
    f=root/str(j);f.mkdir();b=json.dumps(self.req()).encode();(f/'SIP_REQUEST.json').write_bytes(b);s=self.spec();s['request_sha256']=m.hf(f/'SIP_REQUEST.json');q.append((s,f,{1:'a.py'}))
   u={'prompt_tokens':2,'completion_tokens':3,'total_tokens':5,'cost':.0000036}
   def http(url,r,tm,key,body):
    sent.append(body);obj={'id':str(len(sent)),'usage':u,'model':'qwen/qwen3-coder','provider':'DeepInfra'};code=200
    if mode=='429':obj={'error':'rate limit'};code=429
    if mode=='schema':obj['bad']=True
    if mode=='price':obj['usage']={**u,'cost':1}
    if mode=='duplicate':obj['id']='1'
    return json.dumps(obj).encode(),{'http':code,'response_wall_seconds':.1}
   def valid(obj,p,mp):
    m.need(not obj.get('bad'),'SIP_SCHEMA_REJECTED');return {'a.py'},obj['usage']
   r=NS(write=lambda p,b:p.write_bytes(b));a=NS(http=http);v6=NS(validate_response=valid);tm=NS(normalized=lambda obj,t:{'input_tokens':obj['usage']['prompt_tokens']});rep={'new_model_posts':0,'new_sip_posts':0,'attempt_receipts':[],'accepted_sip_requests':0,'known_cost_usd':'0','cooldown_seconds':0.};out=root/'out'
   with patch.object(m,'check_endpoint',return_value={'status':0}),patch.object(m,'transport',side_effect=http),patch.object(m.time,'sleep'):
    if mode=='ok':m.execute(out,q,None,a,r,v6,None,tm,'test-secret',rep)
    else:
     with self.assertRaises(RuntimeError):m.execute(out,q,None,a,r,v6,None,tm,'test-secret',rep)
    n=19 if mode=='ok' else 2 if mode=='duplicate' else 1;self.assertEqual(len(sent),n);self.assertEqual(rep['new_model_posts'],n);self.assertTrue((out/'groups'/'01'/'ATTEMPT_STARTED.json').is_file());self.assertTrue((out/'groups'/'01'/'RAW_RESPONSE.bin').is_file());self.assertEqual(sent[0],(q[0][1]/'SIP_REQUEST.json').read_bytes());self.assertEqual(rep['accepted_sip_requests'],19 if mode=='ok' else 1 if mode=='duplicate' else 0)
    if mode=='429':self.assertEqual(rep['unresolved_attempt_guard_usd'],str(m.guard(q[0][0])))
    if mode=='schema':self.assertEqual(rep['known_cost_usd'],'0.0000036')
    with self.assertRaises(FileExistsError):m.execute(out,q,None,a,r,v6,None,tm,'test-secret',rep)
 def test_success(self):self.simulate('ok')
 def test_429_no_replay(self):self.simulate('429')
 def test_schema_no_replay(self):self.simulate('schema')
 def test_price_stop(self):self.simulate('price')
 def test_duplicate(self):self.simulate('duplicate')
if __name__=='__main__':unittest.main(verbosity=2)
