import contextlib, io, os, sys, unittest
from pathlib import Path
from unittest.mock import patch
import dispatch441 as w
v,d,tm=w.load_original(Path(sys.argv.pop(1)))
from test44 import Tests as Base
class BlockTests(Base):
 # Run only this class's tests below; reuse fixture and response writer.
 def invoke_block(self,mode='preflight',ledger=None,price='.04',stop=None,auth=w.AUTH):
  r={'status':'STOP_REVIEW','measured_cooldown_seconds':0};plan=w.reorder(self.plan);original=d.post
  def post(root,prior,e,key):
   with patch.object(d,'post',original):self.response(e,price,429 if len(self.calls)==stop else 200)
  with patch.object(w,'check_claude',return_value={}),patch.object(d,'post',side_effect=post),patch.object(w.time,'sleep') as sleep,contextlib.redirect_stdout(io.StringIO()):
   try:w.run_block(self.root,self.prior,plan,v,d,tm,mode,'fake-key' if mode=='paid' else None,auth,ledger,r)
   except RuntimeError as ex:r['stop']=str(ex)
   r['sleeps']=[x.args[0] for x in sleep.call_args_list]
  return r
 def test_block_actual_plan(self):
  _,p,_=v.source();q=w.reorder(p);self.assertEqual(q[:54],[e for e in p if e['model']=='CLAUDE']);self.assertEqual(q[54:],[e for e in p if e['model']=='QWEN']);self.assertEqual({e['request_sha256'] for e in q},{e['request_sha256'] for e in p})
 def test_block_full(self):
  r=self.invoke_block();self.assertEqual(r['status'],'READY_NOT_AUTHORIZED');self.assertEqual(self.calls,[]);r=self.invoke_block('paid',r['ledger_sha256']);self.assertEqual(r['status'],'V44_1_CLAUDE_54_COMPLETE_QWEN_DEFERRED');self.assertEqual(r['accepted_count'],54);self.assertEqual(r['unsent_count'],54);self.assertEqual(r['sleeps'],[120]+[60]*53);self.assertEqual(len(set(self.calls)),54);self.assertEqual(self.calls,[e['request_sha256'] for e in w.reorder(self.plan)[:54]]);self.assertEqual(self.invoke_block()['accepted_count'],54);self.assertEqual(len(self.calls),54)
 def test_block_budget(self):
  r=self.invoke_block();r=self.invoke_block('paid',r['ledger_sha256'],price='.25');self.assertEqual(r['status'],'BUDGET_PAUSED_NO_POST');self.assertEqual(r['accepted_count'],39);self.assertEqual(r['known_cost_usd'],'9.75')
 def test_block_429(self):
  r=self.invoke_block();r=self.invoke_block('paid',r['ledger_sha256'],stop=2);self.assertEqual(r['stop'],'STOP_HTTP_429_NO_REPLAY');self.assertEqual(r['http_429_count'],1);self.assertEqual(self.invoke_block()['stop'],'STOP_UNRESOLVED_ATTEMPT_NO_REPLAY');self.assertEqual(len(self.calls),3)
 def test_block_resume(self):
  p=w.reorder(self.plan);self.response(p[0]);self.response(p[1]);r=self.invoke_block();r=self.invoke_block('paid',r['ledger_sha256']);self.assertEqual(r['new_attempt_locks'],52);self.assertEqual(len(set(self.calls)),54)
 def test_block_wrong_auth(self):
  r=self.invoke_block();r=self.invoke_block('paid',r['ledger_sha256'],auth='wrong');self.assertEqual(r['stop'],'STOP_AUTH_OR_KEY');self.assertEqual(self.calls,[])
 def test_block_wrong_ledger(self):
  r=self.invoke_block('paid','0'*64);self.assertEqual(r['stop'],'STOP_LEDGER_DRIFT');self.assertEqual(self.calls,[])
 def test_block_qwen_attempt(self):
  self.response(w.reorder(self.plan)[54]);r=self.invoke_block();self.assertEqual(r['stop'],'STOP_ORDER_PREFIX')
 def test_block_endpoint_unavailable(self):
  # Call real function with an unavailable endpoint; mock HTTP, not the gate.
  import types
  class Resp(io.BytesIO):pass
  data={'data':{'id':d.GET_SLUG['CLAUDE'],'endpoints':[{'tag':'claude-on-aws','status':-2}]}};resp=Resp(d.enc(data));resp.status=200
  with patch.object(d,'opener',return_value=types.SimpleNamespace(open=lambda *a,**k:resp)),self.assertRaisesRegex(RuntimeError,'ENDPOINT_UNAVAILABLE'):
   w.check_claude(self.root,w.reorder(self.plan),d,tm)
if __name__=='__main__':
 names=[n for n in dir(BlockTests) if n.startswith('test_block_')];suite=unittest.TestSuite(BlockTests(n) for n in names);result=unittest.TextTestRunner(verbosity=2).run(suite);raise SystemExit(not result.wasSuccessful())
