import unittest,tempfile,io,json,types,urllib.error
from pathlib import Path as P
from unittest.mock import patch
import dispatch62 as d
class FakeResponse(io.BytesIO):
    def __init__(self,body,status=200):super().__init__(body);self.status=status;self.headers={}
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.base=P(self.temp.name)/'source';self.root=P(self.temp.name)/'result';self.root.mkdir();self.entries=[]
        for j in range(1,20):
            for a in d.order(j):
                e={'ordinal':j,'arm':a,'effective_arm':'SOFT' if a=='ADAPTIVE_COMPACT' else a,'venice_byte_guard_usd':'0.08'};p=d.request_path(self.base,e);p.parent.mkdir(parents=True);raw=d.enc({'test':j,'arm':e['effective_arm']});p.write_bytes(raw);e['request_sha256']=d.sha(raw);self.entries.append(e)
        self.e=self.entries[0]
    def body(self,i=1,finish='stop',cost=0.01):return d.enc({'model':d.MODEL,'provider':'Venice','id':'fixture-'+str(i),'choices':[{'finish_reason':finish,'message':{'content':'@@@ NEED_FILE: a.py | needed'}}],'usage':{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120,'cost':cost,'prompt_tokens_details':{'cached_tokens':0},'completion_tokens_details':{'reasoning_tokens':0}}})
    def mock(self,e=None,i=1,body=None,status=200):
        e=e or self.e;resp=FakeResponse(body if body is not None else self.body(i),status)
        def opened(req,**kw):self.assertEqual(req.get_method(),'POST');self.assertEqual(req.full_url,d.POST);self.assertEqual(req.data,d.request_path(self.base,e).read_bytes());return resp
        with patch.object(d,'opener',return_value=types.SimpleNamespace(open=opened)):return d.send(self.root,self.base,e,'fixture-key','fixture-session')
    def test_actual_report(self):
        r=d.load_report();self.assertEqual(sum(len(t['assignments']) for t in r['tasks']),95);self.assertEqual([(t['ordinal'],a['arm']) for t in r['tasks'] for a in t['assignments']],[(j,a) for j in range(1,20) for a in d.order(j)]);self.assertEqual(sum(d.D(a['historical_byte_guard_usd']) for t in r['tasks'] for a in t['assignments']),d.D('7.8259334'))
    def test_all_95_mock_receipts(self):
        for n,e in enumerate(self.entries,1):self.mock(e,n)
        rows,b=d.scan(self.root,self.entries);self.assertFalse(b);self.assertEqual(d.totals(rows)[0],d.D('.95'));self.assertEqual(d.summary(d.totals(rows)[2])['ALL']['accepted'],95);self.assertEqual(len({x['receipt']['response_id'] for x in rows}),95)
    def test_prefix_resume(self):
        self.mock();rows,b=d.scan(self.root,self.entries);self.assertFalse(b);self.assertEqual(len(d.totals(rows)[2]),1);self.mock(self.entries[1],2);rows,b=d.scan(self.root,self.entries);self.assertFalse(b);self.assertEqual(len(d.totals(rows)[2]),2)
    def test_no_replay(self):
        self.mock();self.assertRaises(FileExistsError,self.mock)
    def test_429(self):
        self.assertRaises(RuntimeError,self.mock,status=429,body=b'{"error":{"code":429}}');rows,b=d.scan(self.root,self.entries);self.assertTrue(b);self.assertEqual(d.totals(rows)[1],d.D('.08'));self.assertEqual(d.read(d.slot(self.root,self.e)/'TRANSPORT.json')['http'],429)
    def test_transport_unknown(self):
        with patch.object(d,'opener',return_value=types.SimpleNamespace(open=lambda *a,**k: (_ for _ in ()).throw(TimeoutError()))):self.assertRaises(RuntimeError,d.send,self.root,self.base,self.e,'fixture-key','s')
        rows,b=d.scan(self.root,self.entries);self.assertTrue(b);self.assertEqual(rows[0]['state'],'UNRESOLVED')
    def test_interrupted_lock(self):
        d.slot(self.root,self.e).mkdir(parents=True);rows,b=d.scan(self.root,self.entries);self.assertTrue(b);self.assertEqual(rows[0]['state'],'UNRESOLVED')
    def test_duplicate_id(self):
        self.mock();self.mock(self.entries[1],1);rows,b=d.scan(self.root,self.entries);self.assertTrue(b);self.assertEqual(rows[1]['state'],'UNRESOLVED')
    def test_raw_tamper(self):
        self.mock();(d.slot(self.root,self.e)/'RAW_RESPONSE.bin').write_bytes(b'bad');self.assertTrue(d.scan(self.root,self.entries)[1])
    def test_request_tamper(self):
        d.request_path(self.base,self.e).write_bytes(b'bad');self.assertRaises(RuntimeError,self.mock);self.assertFalse(d.slot(self.root,self.e).exists())
    def test_length_terminal(self):
        self.assertEqual(self.mock(body=self.body(finish='length'))['finish_reason'],'length');self.assertFalse(d.scan(self.root,self.entries)[1])
    def test_cost_anomaly(self):self.assertTrue(self.mock(body=self.body(cost=.10))['cost_above_guard'])
    def test_budget(self):self.assertTrue(d.budget_ok(d.D('9.92'),d.D('0'),self.e));self.assertFalse(d.budget_ok(d.D('9.93'),d.D('0'),self.e));self.assertFalse(d.budget_ok(d.D('9.90'),d.D('.03'),self.e))
    def test_unknown_usage_preserved(self):
        x=json.loads(self.body());del x['usage']['prompt_tokens_details'];del x['usage']['completion_tokens_details'];a=self.mock(body=d.enc(x));self.assertIsNone(a['cached_input_tokens']);self.assertIsNone(a['reasoning_tokens']);self.assertIsNone(d.summary([a])['ALL']['reasoning_tokens_reported_sum'])
    def test_model_route_drift(self):
        x=json.loads(self.body());x['provider']='wrong';self.assertRaises(RuntimeError,self.mock,body=d.enc(x));self.assertTrue(d.scan(self.root,self.entries)[1])
    def test_invalid_usage(self):
        x=json.loads(self.body());x['usage']['total_tokens']=42;self.assertRaises(RuntimeError,self.mock,body=d.enc(x));self.assertTrue(d.scan(self.root,self.entries)[1])
    def test_public_redaction(self):
        self.mock();rows,b=d.scan(self.root,self.entries);p=d.report_rows(rows);self.assertNotIn('response_id',p[0]['receipt']);self.assertNotIn('request_sha256',p[0]['receipt']);self.assertNotIn('fixture-key',json.dumps(p))
    def test_lock(self):
        with d.lock(self.root):
            with self.assertRaises(RuntimeError):
                with d.lock(self.root):pass
    def test_no_redirect(self):self.assertIsNone(d.NoRedirect().redirect_request(None,None,302,None,None,None))
    def test_route_only(self):
        q={'model':d.MODEL,'provider':{'order':['deepinfra/turbo'],'allow_fallbacks':False},'temperature':0,'max_tokens':16384,'messages':[{'role':'user','content':'unchanged'}]};x=d.amend(q);self.assertEqual(x['provider'],{'order':['venice/fp8'],'allow_fallbacks':False});self.assertEqual({k:v for k,v in x.items() if k!='provider'},{k:v for k,v in q.items() if k!='provider'});self.assertEqual(q['provider']['order'],['deepinfra/turbo'])
    def test_reseal_95_synthetic(self):
        r=d.load_report();old=self.root/'old';dest=self.root/'new';es=[]
        for t in r['tasks']:
            for a in t['assignments']:
                e=dict(a);f=d.request_path(old,e);f.parent.mkdir(parents=True);q={'model':d.MODEL,'provider':{'order':['deepinfra/turbo'],'allow_fallbacks':False},'temperature':0,'max_tokens':16384,'messages':[{'role':'user','content':str(e['ordinal'])+e['effective_arm']}]};f.write_bytes(d.enc(q));pol=f.with_name('POLICY.json');pol.write_bytes(d.enc({'fixture':True}));e.update(request_sha256=d.hf(f),policy_sha256=d.hf(pol));es.append(e)
        new=d.reseal(old,es,dest);self.assertEqual(len(new),95);self.assertEqual(new,d.reseal(old,es,dest));self.assertEqual(d.read(d.request_path(old,es[0]))['provider']['order'],['deepinfra/turbo']);self.assertEqual(d.read(d.request_path(dest,new[0]))['provider']['order'],['venice/fp8']);d.request_path(dest,new[0]).write_bytes(b'drift');self.assertRaises(RuntimeError,d.reseal,old,es,dest)
    def test_new_cost(self):
        es=[a for t in d.load_report()['tasks'] for a in t['assignments']];self.assertEqual(sum(d.D(a['prompt_utf8_bytes']+1024)*d.IN+d.D(d.MAXOUT)*d.OUT for a in es),d.D('9.64908230'));self.assertEqual(sum(d.D(a['proxy_input_tokens'])*d.IN+d.D(d.MAXOUT)*d.OUT for a in es),d.D('3.82052040'))
    def endpoint_fixture(self):return {'id':d.MODEL,'endpoints':[{'tag':d.ROUTE,'status':0,'provider_name':'Venice','quantization':'fp8','pricing':{'prompt':'0.00000035','completion':'0.0000015','input_cache_read':'0.00000004','discount':0},'context_length':256000,'max_completion_tokens':65536,'supported_parameters':['temperature','max_tokens']}]}
    def test_endpoint(self):self.assertEqual(d.endpoint_check(self.endpoint_fixture(),211664)['route'],'venice/fp8')
    def test_endpoint_unavailable(self):
        x=self.endpoint_fixture();x['endpoints'][0]['status']=-2;self.assertRaises(RuntimeError,d.endpoint_check,x,211664)
    def test_endpoint_context(self):self.assertRaises(RuntimeError,d.endpoint_check,self.endpoint_fixture(),250000)
    def test_endpoint_rate(self):
        x=self.endpoint_fixture();x['endpoints'][0]['pricing']['prompt']='0.00000036';self.assertRaises(RuntimeError,d.endpoint_check,x,211664)
    def test_old_report_reject_paid(self):
        import zipfile
        x={'status':'STOP_REVIEW','stop':'STOP_ENDPOINT_UNAVAILABLE','source_v60_sha256':d.PIN,'final_request_seal_sha256':d.SEAL,'accepted_requests':0,'unresolved':0,'cumulative_attempt_slots':0,'session_new_model_posts_started':1,'unsent':95,'known_cost_usd':'0','unknown_reserve_usd':'0','assignments':[{'state':'UNSENT','receipt':None} for _ in range(95)]};p=self.root/'old.zip'
        with zipfile.ZipFile(p,'w') as z:z.writestr('REPORT.json',d.enc(x))
        self.assertRaises(RuntimeError,d.old_report,p,d.hf(p))
if __name__=='__main__':unittest.main(verbosity=2)
