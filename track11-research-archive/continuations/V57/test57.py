import copy, os, unittest, tempfile, json, zipfile
from types import SimpleNamespace as NS
from pathlib import Path as P
import audit57 as a
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=a.load(P(os.environ['V57_TEST_SOURCE']),a.PIN56)
    def test_actual(self):self.assertEqual(a.report_check(self.r)['total_tokens'],252418)
    def bad(self,fn):
        r=copy.deepcopy(self.r);fn(r)
        with self.assertRaises(RuntimeError):a.report_check(r)
    def test_duplicate(self):self.bad(lambda r:r['attempt_receipts'][1]['normalized_telemetry'].update(response_id=r['attempt_receipts'][0]['normalized_telemetry']['response_id']))
    def test_route(self):self.bad(lambda r:r['attempt_receipts'][0]['normalized_telemetry'].update(reported_provider='other'))
    def test_cost(self):self.bad(lambda r:r['attempt_receipts'][0].update(reported_cost_usd='0'))
    def test_incomplete(self):self.bad(lambda r:r.update(accepted_sip_requests=18))
    def test_no_billing_claim(self):self.bad(lambda r:r.update(billing_complete=True))
    def test_no_repair(self):self.bad(lambda r:r.update(new_repair_posts=1))
    def test_wrong_hash(self):
        with self.assertRaises(RuntimeError):a.load(P(os.environ['V57_TEST_SOURCE']),'0'*64)
    def test_offline(self):
        with self.assertRaises(RuntimeError):a.offline()
    def test_ast_only(self):
        with tempfile.TemporaryDirectory() as d:
            for f in ('run_v6.py','offline20.py','signals35.py'):(P(d)/f).write_text('def score(a, *, b=1):\n raise RuntimeError("DO_NOT_EXECUTE")\n')
            self.assertEqual(a.interfaces(P(d))['run_v6.py']['functions'][0]['keyword_only'],['b'])
    def test_receipt_raw_and_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=P(tmp);folder=root/'request';folder.mkdir();d=root/'01';d.mkdir()
            req=folder/'SIP_REQUEST.json';req.write_bytes(b'{}');x=copy.deepcopy(self.r['attempt_receipts'][0]);x['request_sha256']=a.hf(req)
            spec={'request_sha256':x['request_sha256']};u=x['usage'];obj={'usage':u};raw=d/'RAW_RESPONSE.bin';a.put(raw,obj);x['response_sha256']=a.hf(raw)
            t={'http':200,'response_sha256':a.hf(raw),'request_bytes':req.stat().st_size,'response_bytes':raw.stat().st_size};tr=d/'TRANSPORT.json';a.put(tr,t);x['transport']=t;x['transport_sha256']=a.hf(tr)
            a.put(d/'ATTEMPT_STARTED.json',{'ordinal':1,'request_sha256':x['request_sha256'],'offline_seal_sha256':a.SEAL55,'max_posts':1})
            paths={'a.py','b.py'};acc=d/'ACCEPTED.json';a.put(acc,{**{k:v for k,v in x.items() if k!='accepted_sha256'},'selected_files':sorted(paths)});x['accepted_sha256']=a.hf(acc)
            v=NS(usage=lambda obj:(obj['usage'],a.D(x['reported_cost_usd'])));r6=NS(validate_response=lambda *args:(paths,u));tm=NS(normalized=lambda *args:x['normalized_telemetry']);mp={1:'a.py',2:'b.py'}
            self.assertEqual(a.verify_one(v,r6,None,tm,spec,folder,mp,d,x)['sip_files'],2)
            raw.write_bytes(b'corrupt')
            with self.assertRaises(RuntimeError):a.verify_one(v,r6,None,tm,spec,folder,mp,d,x)
if __name__=='__main__':unittest.main(verbosity=2)
