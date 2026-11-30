import unittest,tempfile,pathlib,json,zipfile,os
from unittest.mock import patch
import contract as c,run14 as r,wire14 as w,generate
class Tests(unittest.TestCase):
    def old(self):return {'model':'qwen/qwen3-coder','provider':{'order':['deepinfra/turbo'],'allow_fallbacks':False},'temperature':0,'max_tokens':16384,'usage':{'include':True},'messages':[{'role':'system','content':'s'},{'role':'user','content':'u'}]}
    def test_convert(self):
        a=self.old();b=c.convert(a);self.assertEqual({k:v for k,v in a.items() if k not in ('model','provider')},{k:v for k,v in b.items() if k not in ('model','provider')});c.validate(b)
    def test_bad_route(self):
        b=c.convert(self.old());b['provider']={'order':['other'],'allow_fallbacks':True}
        with self.assertRaises(AssertionError):c.validate(b)
    def test_price_cap(self):self.assertEqual(c.PROVIDER['max_price'],{'prompt':2,'completion':10})
    def test_pins(self):
        self.assertEqual(r.sha(r.HERE/'V11_SAFE.zip'),r.V11);self.assertEqual(r.sha(r.HERE/'V13_SAFE.zip'),r.V13);self.assertEqual(r.sha(r.HERE/'generate.py'),r.GEN)
        with zipfile.ZipFile(r.HERE/'V13_SAFE.zip') as z:self.assertTrue(json.loads(z.read('REPORT.json'))['fresh_controls_valid'])
    def test_exclusive(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'lock';r.put(p,b'x')
            with self.assertRaises(FileExistsError):r.put(p,b'y')
            self.assertEqual(p.read_bytes(),b'x')
    def test_drift(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'s';r.ensure(p,b'x')
            with self.assertRaises(RuntimeError):r.ensure(p,b'y')
    def test_no_redirect(self):self.assertIsNone(w.NoRedirect().redirect_request(None,None,None,None,None,None))
    def test_no_network_eval(self):self.assertEqual(r.base()[r.base().index('--network')+1],'none')
    def test_arms(self):self.assertEqual(c.ARMS,('BM25','RMCSS','GOLD'))
    def test_parser(self):
        b,_,_=generate.parse_response('@@@ FILE: x.py\n<<<<<<< SEARCH\na\n=======\nb\n>>>>>>> REPLACE\n');self.assertEqual(b[0]['replace'],['b'])
    def test_seal_required(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(RuntimeError,'STOP_SEAL_AUTH_MISSING'):r.dispatch(None,pathlib.Path(d),None)
    def test_lock_blocks_unknown_before_new_calls(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);seal={}
            for a in c.ARMS:
                q=p/a;(q/'sealed').mkdir(parents=True);(q/'sealed'/'request.json').write_bytes(c.encode(c.convert(self.old())));(q/'scope.txt').write_text('x.py\n');seal[a]={'request_sha256':r.sha(q/'sealed'/'request.json'),'scope_sha256':r.sha(q/'scope.txt')}
            (p/'SEAL.json').write_bytes(c.encode(seal));(p/'BM25'/'ATTEMPT_LOCK.json').write_text('{}')
            with patch.dict(os.environ,{'OPENROUTER_API_KEY':'synthetic-test'}),patch.object(r,'wire_cmd') as post:
                with self.assertRaises(Exception):r.dispatch(None,p,r.sha(p/'SEAL.json'))
                post.assert_not_called()
if __name__=='__main__':unittest.main(verbosity=2)
