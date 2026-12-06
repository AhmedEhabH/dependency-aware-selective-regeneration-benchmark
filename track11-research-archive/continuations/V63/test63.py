import unittest,tempfile,io,types,json,urllib.error,contextlib
from pathlib import Path as P
from unittest.mock import patch
import dispatch63 as c
import dispatch62 as d
from test62 import FakeResponse
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.p=P(self.tmp.name);self.key='sk-or-v1-'+'a'*64
    def test_key_format(self):
        self.assertTrue(c.key_format(self.key));self.assertFalse(c.key_format(self.key*2));self.assertFalse(c.key_format(self.key+' '));self.assertFalse(c.key_format(''));self.assertFalse(c.key_format('abc'))
    def test_pinned_report(self):
        r=c.previous_report();self.assertEqual(r['unresolved'],1);self.assertEqual(r['assignments'][0]['arm'],'ADAPTIVE_COMPACT')
    def test_exact_raw(self):self.assertEqual(d.sha(b'{"error":{"message":"User not found.","code":401}}'),c.OLD_RAW)
    def test_key_valid(self):
        def opened(q,**k):
            self.assertEqual(q.full_url,c.KEY_URL);self.assertEqual(q.get_method(),'GET');self.assertEqual(q.get_header('Authorization'),'Bearer '+self.key);return FakeResponse(b'{"data":{"limit_remaining":20,"label":"secret"}}')
        with patch.object(d,'opener',return_value=types.SimpleNamespace(open=opened)):c.auth_check(self.key,self.p,d.D('9.81034240'))
        x=(self.p/'KEY_VALIDATION.json').read_text();self.assertNotIn('secret',x);self.assertNotIn(self.key,x);self.assertTrue(json.loads(x)['valid'])
    def test_key_bad(self):
        def opened(q,**k):raise urllib.error.HTTPError(q.full_url,401,'Unauthorized',{},None)
        with patch.object(d,'opener',return_value=types.SimpleNamespace(open=opened)):
            with self.assertRaisesRegex(RuntimeError,'STOP_KEY_HTTP_401'):c.auth_check(self.key,self.p,d.D(1))
        self.assertEqual(d.read(self.p/'KEY_VALIDATION.json')['http'],401)
    def test_key_limit(self):
        with patch.object(d,'opener',return_value=types.SimpleNamespace(open=lambda *a,**k:FakeResponse(b'{"data":{"limit_remaining":1}}'))):
            with self.assertRaisesRegex(RuntimeError,'STOP_KEY_LIMIT_INSUFFICIENT'):c.auth_check(self.key,self.p,d.D('9.8'))
    def test_key_duplicate_no_network(self):
        with patch.object(d,'opener') as o:
            with self.assertRaisesRegex(RuntimeError,'STOP_KEY_FORMAT'):c.auth_check(self.key*2,self.p,d.D(1))
            o.assert_not_called()
    def test_old_guard(self):
        r=d.load_report();total=sum(d.D(a['prompt_utf8_bytes']+1024)*d.IN+d.D(d.MAXOUT)*d.OUT for t in r['tasks'] for a in t['assignments']);self.assertEqual(total+c.RESERVE,d.D('9.81034240'));self.assertLess(total+c.RESERVE,d.CAP)
    def fixture(self):
        root=self.p/'root';root.mkdir();base=self.p/'source';es=[]
        for j in range(1,20):
            for arm in d.order(j):
                e={'ordinal':j,'arm':arm,'effective_arm':arm,'venice_byte_guard_usd':'0.08'};p=d.request_path(base,e);p.parent.mkdir(parents=True);p.write_bytes(d.enc({'fixture':j,'arm':arm}));e['request_sha256']=d.hf(p);es.append(e)
        return root,base,es
    def run_fixture(self,stdin,fail_auth=False,fail_send=False):
        root,base,es=self.fixture();counter=[]
        def opened(q,**k):
            self.assertEqual(q.get_header('Authorization'),'Bearer '+self.key)
            if q.full_url==c.KEY_URL:
                if fail_auth:raise urllib.error.HTTPError(q.full_url,401,'Unauthorized',{},None)
                return FakeResponse(b'{"data":{"limit_remaining":20}}')
            self.assertEqual(q.full_url,d.POST);counter.append(q.data)
            if fail_send:return FakeResponse(b'{"error":{"message":"User not found.","code":401}}',401)
            return FakeResponse(d.enc({'model':d.MODEL,'provider':'Venice','id':f'fixture-{len(counter)}','choices':[{'finish_reason':'stop','message':{'content':'fixture'}}],'usage':{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120,'cost':0.01}}))
        with patch.object(d,'opener',return_value=types.SimpleNamespace(open=opened)),patch.object(d,'get_endpoint',return_value={'route':d.ROUTE}) as ep,patch.object(c.sys,'stdin',io.StringIO(stdin)),patch.object(c.time,'sleep'),contextlib.redirect_stdout(io.StringIO()):
            rc=c.run(self.p,self.p,root,base,es,None,types.SimpleNamespace(resources=lambda:{}),{'total':{'max_proxy_screen_prompt_tokens':211664}},{'fixture':True})
            if fail_auth:ep.assert_not_called()
        with zipfile.ZipFile(next(self.p.glob('*SAFE_RESULT*.zip'))) as z:r=json.loads(z.read('REPORT.json'))
        return rc,r,counter,root,base,es
    def test_all_95_with_reserve(self):
        rc,r,calls,*_=self.run_fixture(c.AUTH+'\n'+self.key+'\n');self.assertEqual(rc,0);self.assertEqual(len(calls),95);self.assertEqual(r['accepted_requests'],95);self.assertEqual(r['cumulative_attempt_slots_including_v62'],96);self.assertEqual(r['unknown_reserve_usd'],str(c.RESERVE));self.assertEqual(r['known_cost_usd'],'0.95')
    def test_invalid_key_no_post(self):
        rc,r,calls,*_=self.run_fixture(c.AUTH+'\n'+self.key+'\n',fail_auth=True);self.assertEqual(rc,63);self.assertEqual(r['stop'],'STOP_KEY_HTTP_401');self.assertEqual(calls,[]);self.assertEqual(r['v63_attempt_slots'],0)
    def test_declined_no_post(self):
        rc,r,calls,*_=self.run_fixture('\n');self.assertEqual(rc,63);self.assertEqual(r['status'],'V63_NOT_AUTHORIZED_NO_POST');self.assertEqual(calls,[])
    def test_new_401_no_replay(self):
        rc,r,calls,root,base,es=self.run_fixture(c.AUTH+'\n'+self.key+'\n',fail_send=True);self.assertEqual(rc,63);self.assertEqual(len(calls),1);self.assertEqual(r['unresolved'],1);self.assertTrue(d.scan(root,es)[1]);self.assertEqual(d.D(r['unknown_reserve_usd']),c.RESERVE+d.D('.08'))
import zipfile
if __name__=='__main__':unittest.main(verbosity=2)
