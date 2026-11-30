import contextlib, io, json, os, tempfile, types, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
import dispatch44 as v
import dispatch40 as d

class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.base=Path(self.tmp.name);self.root=self.base/'root';self.root.mkdir();self.prior=self.base/'prior';self.plan=[];self.calls=[]
  for i in range(v.N):
   e={'instance_id':f'django__django-{i//6}','model':d.MODELS[(i//3)%2],'policy':v.POL[i%3],'arm':v.POL[i%3],'guard_usd':'0.3','context_screen_prompt_tokens':1000};m=e['model'];q={'model':d.ROUTES[m][0],'provider':{'order':['deepinfra/turbo'],'allow_fallbacks':False} if m=='QWEN' else d.ct.PROVIDER,'temperature':0,'max_tokens':d.MAXOUT,'usage':{'include':True},'messages':[{'role':'system','content':'s'},{'role':'user','content':str(i)}]};raw=d.enc(q);e.update(request_sha256=d.sha(raw),request_bytes=len(raw));f=d.reqpath(self.prior,e);f.parent.mkdir(parents=True);f.write_bytes(raw);self.plan.append(e)
 def response(self,e,price='.04',code=200):
  self.calls.append(e['request_sha256']);x={'error':{'code':429}} if code==429 else {'id':'gen-'+e['request_sha256'],'model':d.ROUTES[e['model']][0],'provider':'DeepInfra' if e['model']=='QWEN' else 'Claude Platform on AWS','choices':[{'finish_reason':'stop','message':{'content':'edit'}}],'usage':{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120,'cost':float(price),'prompt_tokens_details':{'cached_tokens':0},'completion_tokens_details':{'reasoning_tokens':0}}}
  class Resp(io.BytesIO):pass
  resp=Resp(d.enc(x));resp.status=code;resp.headers={'Retry-After':'120'} if code==429 else {}
  with patch.object(d,'opener',return_value=types.SimpleNamespace(open=lambda *a,**k:resp)):d.post(self.root,self.prior,e,'fake-key')
 def invoke(self,mode='preflight',ledger=None,price='.04',stop=None):
  r={'status':'STOP_REVIEW','measured_cooldown_seconds':0};a=types.SimpleNamespace(wp2=self.base,mode=mode,auth=v.AUTH,ledger=ledger);original=d.post
  def post(root,prior,e,key):
   with patch.object(d,'post',original):self.response(e,price,429 if len(self.calls)==stop else 200)
  with patch.dict(os.environ,{'OPENROUTER_API_KEY':'fake-key'} if mode=='paid' else {},clear=True),patch.object(v,'inputs',return_value=(self.prior,self.plan)),patch.object(d,'get_routes',return_value=[]),patch.object(d,'post',side_effect=post),patch.object(v.time,'sleep') as sleep,contextlib.redirect_stdout(io.StringIO()):
   try:v.execute(a,r,self.root)
   except RuntimeError as ex:r['stop']=str(ex)
   r['sleeps']=[x.args[0] for x in sleep.call_args_list]
  return r
 def test_actual_source(self):
  r,p,s=v.source();self.assertEqual(len(p),108);self.assertEqual(d.sha(d.enc(p)),v.PLAN);self.assertEqual(d.sha(d.enc(s)),v.SEAL);self.assertEqual(sum(d.D(e['guard_usd']) for e in p),d.D('33.5045786'))
 def test_source_tamper(self):
  with patch.object(v,'PIN','0'*64),self.assertRaisesRegex(RuntimeError,'PIN_V43'):v.source()
 def test_full_simulated_dispatch(self):
  r=self.invoke();self.assertEqual(r['status'],'READY_NOT_AUTHORIZED');self.assertEqual(len(self.calls),0);r=self.invoke('paid',r['ledger_sha256']);self.assertEqual(r['status'],'V44_108_POLICY_RESPONSES_COMPLETE_EXPLORATORY_ONLY');self.assertEqual(r['accepted_count'],108);self.assertEqual(r['new_attempt_locks'],108);self.assertEqual(r['known_cost_usd'],'4.32');self.assertEqual(r['sleeps'],[120]+[60]*107);self.assertEqual(len(set(self.calls)),108);r=self.invoke();self.assertEqual(r['accepted_count'],108);self.assertEqual(len(self.calls),108)
 def test_budget_pause(self):
  r=self.invoke();r=self.invoke('paid',r['ledger_sha256'],price='.25');self.assertEqual(r['status'],'BUDGET_PAUSED_NO_POST');self.assertEqual(r['accepted_count'],39);self.assertEqual(r['known_cost_usd'],'9.75');self.assertEqual(r['unsent_count'],69);r=self.invoke();self.assertEqual(r['status'],'BUDGET_PAUSED_NO_POST');self.assertEqual(len(self.calls),39)
 def test_rate_limit_stop_no_replay(self):
  r=self.invoke();r=self.invoke('paid',r['ledger_sha256'],stop=2);self.assertEqual(r['stop'],'STOP_HTTP_429_NO_REPLAY');self.assertEqual(r['accepted_count'],2);self.assertEqual(r['http_429_count'],1);self.assertEqual(r['unknown_cost_reserve_estimate_usd'],'0.3');self.assertEqual(r['rate_limit_receipts'][0]['headers']['Retry-After'],'120');r=self.invoke();self.assertEqual(r['stop'],'STOP_UNRESOLVED_ATTEMPT_NO_REPLAY');self.assertEqual(len(self.calls),3)
 def test_resume_prefix(self):
  self.response(self.plan[0]);self.response(self.plan[1]);r=self.invoke();self.assertEqual(r['accepted_count'],2);r=self.invoke('paid',r['ledger_sha256']);self.assertEqual(r['new_attempt_locks'],106);self.assertEqual(len(set(self.calls)),108)
 def test_ledger_mismatch(self):
  r=self.invoke('paid','0'*64);self.assertEqual(r['stop'],'STOP_LEDGER_DRIFT');self.assertEqual(self.calls,[])
 def test_unknown_lock(self):
  e=self.plan[0];p=d.loc(self.root,e);p.mkdir(parents=True);d.put(p/'LOCK.json',e);r=self.invoke();self.assertEqual(r['stop'],'STOP_UNRESOLVED_ATTEMPT_NO_REPLAY');self.assertEqual(self.calls,[])
 def test_nonprefix(self):
  self.response(self.plan[1]);r=self.invoke();self.assertEqual(r['stop'],'STOP_ORDER_PREFIX')
 def test_receipt_tamper(self):
  self.response(self.plan[0]);p=d.loc(self.root,self.plan[0])/'RAW_RESPONSE.bin';p.write_bytes(b'bad');with_error=False
  try:v.scan(self.root,self.plan)
  except RuntimeError:with_error=True
  self.assertTrue(with_error)
 def test_unknown_attempt(self):
  (self.root/'attempts'/'unknown'/'QWEN'/'SOFT').mkdir(parents=True);self.assertRaisesRegex(RuntimeError,'UNKNOWN_ATTEMPT',v.scan,self.root,self.plan)
 def test_os_lock_reusable(self):
  with v.process_lock(self.root):
   with self.assertRaisesRegex(RuntimeError,'CONCURRENT_PROCESS'):
    with v.process_lock(self.root):pass
  self.assertTrue((self.root/'PROCESS.guard').exists())
  with v.process_lock(self.root):pass
 def test_duplicate_response_id(self):
  self.response(self.plan[0]);self.response(self.plan[1]);rows=v.scan(self.root,self.plan);rows[1]['normalized_telemetry']['response_id']=rows[0]['normalized_telemetry']['response_id'];self.assertRaisesRegex(RuntimeError,'DUPLICATE_RESPONSE_ID',v.gate,rows)
 def test_no_auth(self):
  a=types.SimpleNamespace(wp2=self.base,mode='paid',auth='wrong',ledger='x')
  with patch.dict(os.environ,{'OPENROUTER_API_KEY':'fake-key'},clear=True),self.assertRaisesRegex(RuntimeError,'AUTH_OR_KEY'):v.execute(a,{},self.root)
 def test_endpoint_checks(self):
  for m in d.MODELS:
   ep={'tag':d.ROUTES[m][1],'name':d.ROUTES[m][0],'status':0,'pricing':{'prompt':str(d.RATES[m][0]),'completion':str(d.RATES[m][1])},'supported_parameters':['max_tokens'],'context_length':262144,'max_completion_tokens':65536};obj={'id':d.GET_SLUG[m],'endpoints':[ep]};self.assertTrue(d.endpoint_check(obj,m,self.plan)['context_screen_only']);ep['context_length']=100;self.assertRaisesRegex(RuntimeError,'CONTEXT_SCREEN',d.endpoint_check,obj,m,self.plan)
if __name__=='__main__':unittest.main(verbosity=2)
