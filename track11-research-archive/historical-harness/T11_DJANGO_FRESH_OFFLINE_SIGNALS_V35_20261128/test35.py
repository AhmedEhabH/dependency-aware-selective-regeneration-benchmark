import json, tempfile, unittest, socket
from pathlib import Path
from unittest.mock import patch
import signals35 as s
r=s.r
class Tests(unittest.TestCase):
    def test_actual_receipts(self):
        a=s.final_report();self.assertEqual(a['accepted_groups'],204);self.assertEqual(len(s.v34.chain()[3]['cohort_ids']),18);self.assertEqual(s.p31.receipts()[2]['control_qualified_tasks'],18)
    def test_classifier(self):
        m=s.v6.load_model(s.H/'deployment_artifact.json');self.assertEqual(m['threshold'],.2)
    def test_anchor(self):
        self.assertEqual(r.hf(s.H/'ANCHOR_UNIVERSE.csv'),s.v6.UNIVERSE_SHA);self.assertEqual(r.hf(s.H/'FROZEN_REQUEST.txt'),s.v6.REQ_SHA)
    def test_offline(self):
        with patch.object(socket.socket,'connect',s.o.no_net):
            with socket.socket() as sock:
                with self.assertRaisesRegex(RuntimeError,'STOP_OFFLINE_NETWORK'):sock.connect(('127.0.0.1',1))
    def fixture(self,base):
        v=[1.0]*4096;f=base/'cache.json';r.put(f,{'unit_hashes':['a'],'vectors':[v]});plan={'cached_unit_sources':{'a':{'vector_file':str(f),'vector_sha256':r.hf(f),'row':0}},'missing_unit_utf8_lengths':{'b':2},'maps':{'task':{}}};specs=[];ex=[]
        for gid,kind,key in [('C0001','CODE','b'),('Q01','QUERY','task')]:
            d=base/'groups'/gid;d.mkdir(parents=True);sp={'id':gid,'kind':kind,'keys':[key],'local_tokens':10,'request_sha256':'x','bytes':3};raw=r.canonical({'model':r.MODEL,'provider':r.PROVIDER,'data':[{'index':0,'embedding':v}],'usage':{'prompt_tokens':10,'total_tokens':10,'cost':0.0000001}});r.write(d/'RAW_RESPONSE.bin',raw);r.put(d/'HTTP_STATUS.json',{'status':200});r.put(d/'ATTEMPT_STARTED.json',{'id':gid,'request_sha256':'x','protocol_sha256':s.v34.PROTOCOL,'max_posts':1});vf=d/'PRIVATE_UNIT_VECTORS.json';r.put(vf,{'unit_hashes':[key],'vectors':[v]});_,u=r.validate(raw,sp);a={**sp,'usage':u,'vectors_file_sha256':r.hf(vf),'response_sha256':r.sha(raw)};r.put(d/'ACCEPTED.json',a);specs.append(sp);ex.append({k:a[k] for k in ('id','kind','usage','vectors_file_sha256','response_sha256')})
        return plan,specs,ex
    def test_matrix(self):
        with tempfile.TemporaryDirectory() as t:
            b=Path(t);p,sp,ex=self.fixture(b);m,i,q=s.matrix(p,b,sp,ex);self.assertEqual(m.shape,(2,4096));self.assertAlmostEqual(float((m[0]**2).sum()),1);self.assertEqual(set(q),{'task'})
    def test_tampered_raw(self):
        with tempfile.TemporaryDirectory() as t:
            b=Path(t);p,sp,ex=self.fixture(b);f=b/'groups'/'C0001'/'RAW_RESPONSE.bin';f.write_bytes(f.read_bytes()+b' ')
            with self.assertRaisesRegex(RuntimeError,'STOP_RECEIPT_DRIFT'):s.matrix(p,b,sp,ex)
    def test_tampered_export_receipt(self):
        with tempfile.TemporaryDirectory() as t:
            b=Path(t);p,sp,ex=self.fixture(b);ex[0]['response_sha256']='wrong'
            with self.assertRaisesRegex(RuntimeError,'STOP_V34_RECEIPT_MISMATCH'):s.matrix(p,b,sp,ex)
    def test_cache_drift(self):
        with tempfile.TemporaryDirectory() as t:
            b=Path(t);p,sp,ex=self.fixture(b);p['cached_unit_sources']['a']['vector_sha256']='wrong'
            with self.assertRaisesRegex(RuntimeError,'STOP_CACHE_HASH'):s.matrix(p,b,sp,ex)
    def test_missing_group(self):
        with tempfile.TemporaryDirectory() as t:
            b=Path(t);p,sp,ex=self.fixture(b);(b/'groups'/'Q01').rename(b/'hold')
            with self.assertRaisesRegex(RuntimeError,'STOP_GROUP_SET'):s.matrix(p,b,sp,ex)
    def test_inventory(self):
        with tempfile.TemporaryDirectory() as t:
            b=Path(t);(b/'inventories').mkdir();f=b/'inventories'/'task.json';inv={'files':{'a':{'units':['x']}},'query':{}};r.put(f,{'inventory':inv});prev={'inventory_sha256':r.hf(f),'candidate_files':1,'unique_code_units':1};s.verify_inventory(b,{'instance_id':'task'},prev,inv)
            with self.assertRaisesRegex(RuntimeError,'STOP_INVENTORY_COVERAGE'):s.verify_inventory(b,{'instance_id':'task'},prev,{'files':{}})
if __name__=='__main__':unittest.main(verbosity=2)
