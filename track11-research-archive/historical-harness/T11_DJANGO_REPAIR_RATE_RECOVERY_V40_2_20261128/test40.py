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
class RollingTests(unittest.TestCase):
 def unsent(self,g):return {'state':'UNSENT','guard_usd':g}
 def done(self,c):return {'state':'ATTEMPTED_NO_REPLAY','guard_usd':'1','known_cost_usd':c,'route_verified':True,'price_guard_pass':True,'response_contract_ok':True}
 def test_full_guard_not_reserved(self):
  r=d.source();rows=[self.unsent(str(d.guard(t['requests'][a]['prompt_utf8_bytes'],m))) for t in r['tasks'] for a in d.ARMS for m in d.MODELS];self.assertGreater(sum(d.totals(rows)),d.BUDGET);d.gate(rows);self.assertTrue(d.affordable(rows))
 def test_next_only_no_skipping(self):
  rows=[self.done('9.8'),self.unsent('.3'),self.unsent('.01')];d.gate(rows,False);self.assertFalse(d.affordable(rows));self.assertEqual(d.next_guard(rows),d.D('.3'))
  with self.assertRaises(RuntimeError):d.gate(rows)
 def test_exact_boundary(self):
  rows=[self.done('9.8'),self.unsent('.2')];d.gate(rows);self.assertTrue(d.affordable(rows))
 def test_observed_over_budget(self):
  with self.assertRaisesRegex(RuntimeError,'OBSERVED_OR_RESERVED_BUDGET_EXCEEDED'):d.gate([self.done('10.01')],False)
 def test_unknown_blocks_even_if_affordable(self):
  rows=[{'state':'LOCKED_UNKNOWN_NO_REPLAY','guard_usd':'.1'},self.unsent('.1')];self.assertTrue(d.affordable(rows))
  with self.assertRaisesRegex(RuntimeError,'UNRESOLVED'):d.gate(rows,False)
 def test_budget_pause_then_no_replay(self):
  rows=[self.done('9.9'),self.unsent('.2')];self.assertFalse(d.affordable(rows));self.assertEqual(d.totals(rows)[0],d.D('9.9'))
 def test_same_original_lineage(self):self.assertEqual(d.NAME,'T11_DJANGO_FRESH_REPAIR_DISPATCH_V40_20261128');self.assertEqual(d.BUDGET,d.D('10'))
class MainRollingTests(unittest.TestCase):
 def test_main_pause_and_preflight(self):
  import contextlib,os,zipfile
  with tempfile.TemporaryDirectory() as tmp:
   base=Path(tmp);dl=base/'out';plan=[{'instance_id':f'django__django-{j}','model':'QWEN','arm':'BM25','guard_usd':'1','request_sha256':str(j)} for j in range(144)];done=[]
   def scan(root,p):
    return [dict(e,state='ATTEMPTED_NO_REPLAY',known_cost_usd='0.7',route_verified=True,price_guard_pass=True,response_contract_ok=True) if e in done else dict(e,state='UNSENT') for e in p]
   def post(root,prior,e,key):
    self.assertNotIn(e,done);done.append(e)
   def invoke(mode,ledger=None):
    a=types.SimpleNamespace(wp2=base,download=dl,mode=mode,auth=d.AUTH,ledger=ledger)
    with patch.dict(os.environ,{'OPENROUTER_API_KEY':'fake-secret'} if mode=='paid' else {},clear=True),contextlib.redirect_stdout(io.StringIO()) as out:
     code=d.main(a)
    line=next(x for x in out.getvalue().splitlines() if x.startswith('SAFE_RESULT='));z=Path(line.split(' SHA256=')[0].split('=',1)[1])
    with zipfile.ZipFile(z) as f:r=json.loads(f.read('REPORT.json'))
    return code,r,out.getvalue()
   with patch.object(d,'inputs',return_value=(base,plan,'mock')),patch.object(d,'scan',side_effect=scan),patch.object(d,'post',side_effect=post),patch.object(d,'get_routes',return_value=[]),patch.object(d.time,'sleep'):
    code,r,_=invoke('preflight');self.assertEqual(code,0);self.assertEqual(r['status'],'READY_NOT_AUTHORIZED');self.assertEqual(len(done),0)
    code,r,_=invoke('paid',r['ledger_sha256']);self.assertEqual(code,0);self.assertEqual(r['status'],'BUDGET_PAUSED_NO_POST');self.assertEqual(len(done),13);self.assertEqual(r['known_cost_usd'],'9.1');self.assertEqual(r['unsent_count'],131)
    code,r,out=invoke('preflight');self.assertEqual(code,0);self.assertEqual(r['status'],'BUDGET_PAUSED_NO_POST');self.assertIn('DISPATCH_READY=NO',out);self.assertEqual(len(done),13)
if __name__=='__main__':unittest.main(verbosity=2)
