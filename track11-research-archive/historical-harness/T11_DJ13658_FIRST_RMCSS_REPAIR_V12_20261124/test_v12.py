import unittest,tempfile,pathlib,hashlib,json,zipfile
from unittest.mock import patch
import wire,run_v12 as r,generate
class Tests(unittest.TestCase):
    def test_v11_pin(self):
        self.assertEqual(r.sha(r.HERE/'V11_SAFE.zip'),'729071ed1d9555edbe23c784370a51b072dd3895dfe5eddb5881286de9fe728e')
        with zipfile.ZipFile(r.HERE/'V11_SAFE.zip') as z:
            self.assertEqual(z.read('generator_sources/generate.py'),(r.HERE/'generate.py').read_bytes());self.assertEqual(json.loads(z.read('REPORT.json'))['dry_runs']['RMCSS']['request_sha256'],wire.EXPECTED)
    def test_wrong_hash(self):
        with self.assertRaises(AssertionError):wire.validate(b'{}')
    def test_exact_contract(self):
        b=json.dumps({'model':'qwen/qwen3-coder','provider':{'order':['deepinfra/turbo'],'allow_fallbacks':False},'temperature':0,'max_tokens':16384}).encode()
        with patch.object(wire,'EXPECTED',hashlib.sha256(b).hexdigest()):wire.validate(b)
    def test_wrong_route(self):
        b=json.dumps({'model':'wrong','provider':{'order':['deepinfra/turbo'],'allow_fallbacks':False},'temperature':0,'max_tokens':16384}).encode()
        with patch.object(wire,'EXPECTED',hashlib.sha256(b).hexdigest()):
            with self.assertRaises(AssertionError):wire.validate(b)
    def test_exclusive_lock(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'lock';r.put(p,{'x':1});
            with self.assertRaises(FileExistsError):r.put(p,{'x':2})
            self.assertEqual(r.read(p),{'x':1})
    def test_exclusive_wire(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'raw';wire.put(p,b'first');
            with self.assertRaises(FileExistsError):wire.put(p,b'second')
            self.assertEqual(p.read_bytes(),b'first')
    def test_network_none(self):self.assertEqual(r.base()[r.base().index('--network')+1],'none')
    def test_no_redirect(self):self.assertIsNone(wire.NoRedirect().redirect_request(None,None,None,None,None,None))
    def test_original_parser(self):
        blocks,needs,stray=generate.parse_response('@@@ FILE: x.py\n<<<<<<< SEARCH\na\n=======\nb\n>>>>>>> REPLACE\n');self.assertEqual(blocks,[{'path':'x.py','search':['a'],'replace':['b']}])
    def test_parser_invalid(self):
        with self.assertRaises(generate.Stop):generate.parse_response('<<<<<<< SEARCH\n')
if __name__=='__main__':unittest.main(verbosity=2)
