import unittest,tempfile,json,os,zipfile
from pathlib import Path
from unittest.mock import patch
import run23 as m
class Tests(unittest.TestCase):
 def sample(self,model='QWEN'):
  q=dict(model='qwen/qwen3-coder',temperature=0,max_tokens=16384,usage={'include':True},provider={'order':['deepinfra/turbo'],'allow_fallbacks':False},messages=[{'role':'system','content':'s'},{'role':'user','content':'u'}]);return m.encode(q if model=='QWEN' else m.convert(q))
 def entry(self,raw,i='django__django-1',model='QWEN',arm='BM25'):
  return dict(instance_id=i,arm=arm,model=model,request_sha256=m.v.sha(raw),scope_sha256='x',scope_count=1,prompt_bytes=2,guard_usd=str(m.guard(2,model)))
 def test_pins(self):
  for n in ('V17_SAFE.zip','V21_SAFE.zip','ROSTER.json','generate.py','provider.json'):m.pin(m.H/n,m.v.PINS[n])
  m.pin(m.H/'V22_SAFE.zip',m.V22);r=m.v.reportzip('V22_SAFE.zip');self.assertEqual(r['qualified_tasks'],10);self.assertEqual(r['final_seal_sha256'],m.FINAL);self.assertEqual(r['nonoracle_requests_sealed']+r['oracle_requests_sealed'],60)
 def test_contract(self):
  for model in m.RATES:m.validate_request(self.sample(model),model)
  q=json.loads(self.sample());q['provider']['allow_fallbacks']=True
  with self.assertRaises(RuntimeError):m.validate_request(m.encode(q),'QWEN')
 def test_budget(self):
  e=self.entry(self.sample());rows=[dict(e,state='UNSENT')];m.budget_gate(rows,m.D('1'))
  with self.assertRaises(RuntimeError):m.budget_gate(rows,m.D('.000001'))
 def test_price_route(self):
  x={'model':'qwen/qwen3-coder','provider':'DeepInfra','usage':{'prompt_tokens':100,'completion_tokens':10,'total_tokens':110,'cost':.00004}};u=m.usage(x,'QWEN');self.assertTrue(m.price_ok(u,'QWEN'));self.assertTrue(m.route(x,'QWEN'));self.assertFalse(m.route(dict(x,provider='Other'),'QWEN'));self.assertFalse(m.price_ok(dict(u,cost=100),'QWEN'))
  with self.assertRaises(RuntimeError):m.usage(dict(x,usage=dict(u,total_tokens=0)),'QWEN')
 def test_no_replay_locked(self):
  raw=self.sample();e=self.entry(raw)
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);d=m.location(p,e);d.mkdir(parents=True);m.put(d/'LOCK.json',e);rows=m.scan(p,[e]);self.assertEqual(rows[0]['state'],'LOCKED_UNKNOWN_NO_REPLAY')
   with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-only'}),patch.object(m,'dispatch_one') as send:
    self.assertEqual(m.dispatch(p,[e],p,p,m.D('1'),m.v.sha(m.encode(rows))),(0,None));send.assert_not_called()
 def test_orphan(self):
  e=self.entry(self.sample())
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);m.location(p,e).mkdir(parents=True)
   with self.assertRaises(RuntimeError):m.scan(p,[e])
 def test_dispatch_success_and_no_replay(self):
  raw=self.sample();e=self.entry(raw);body=m.encode({'model':'qwen/qwen3-coder','provider':'DeepInfra','usage':{'prompt_tokens':100,'completion_tokens':10,'total_tokens':110,'cost':.00004}})
  class Response:
   status=200
   def __enter__(self):return self
   def __exit__(self,*a):pass
   def read(self):return body
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);src=m.source(p,p,e)/'QWEN';src.mkdir(parents=True);(src/'request.json').write_bytes(raw);rows=m.scan(p,[e])
   with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-only'}),patch('urllib.request.build_opener') as op,patch('time.sleep'):
    op.return_value.open.return_value=Response();self.assertEqual(m.dispatch(p,[e],p,p,m.D('1'),m.v.sha(m.encode(rows))),(1,None));op.return_value.open.assert_called_once();self.assertTrue((m.location(p,e)/'LOCK.json').exists());rows=m.scan(p,[e]);self.assertTrue(rows[0]['route_verified']);self.assertEqual(m.totals(rows)[0],m.D('.00004'))
    os.environ['OPENROUTER_API_KEY']='test-only';self.assertEqual(m.dispatch(p,[e],p,p,m.D('1'),m.v.sha(m.encode(rows))),(0,None));op.return_value.open.assert_called_once()
 def test_unknown_transport(self):
  raw=self.sample();e=self.entry(raw)
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);d=m.location(p,e)
   with patch('urllib.request.build_opener') as op:
    op.return_value.open.side_effect=TimeoutError();t=m.dispatch_one(d,e,raw,'test-only');self.assertIsNone(t['http']);self.assertEqual(m.scan(p,[e])[0]['state'],'ATTEMPTED_NO_REPLAY');self.assertEqual(m.totals(m.scan(p,[e]))[1],m.D(e['guard_usd']))
 def test_ledger_drift(self):
  with tempfile.TemporaryDirectory() as td,patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-only'}),patch.object(m,'dispatch_one') as send:
   p=Path(td)
   with self.assertRaises(RuntimeError):m.dispatch(p,[self.entry(self.sample())],p,p,m.D('1'),'bad')
   send.assert_not_called()
 def test_duplicate_payload_separate_arms(self):
  raw=self.sample();a=self.entry(raw);b=self.entry(raw,arm='GOLD');self.assertNotEqual(m.location(Path('x'),a),m.location(Path('x'),b))
 def test_offline(self):
  a=m.v.docker();self.assertEqual(a[a.index('--network')+1],'none');self.assertIn('OPENROUTER_API_KEY=',a)
 def test_summary_denominator(self):
  e=dict(self.entry(self.sample()),state='UNSENT');self.assertEqual(m.summary([e])['QWEN']['BM25']['assigned'],10);self.assertEqual(m.summary([e])['QWEN']['BM25']['resolved'],0)
if __name__=='__main__':unittest.main(verbosity=2)
