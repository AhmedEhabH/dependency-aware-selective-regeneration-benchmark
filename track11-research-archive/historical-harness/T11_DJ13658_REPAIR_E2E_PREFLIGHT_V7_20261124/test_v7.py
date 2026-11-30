import unittest,tempfile,json
from pathlib import Path
import preflight_v7 as v
class Tests(unittest.TestCase):
    def test_frozen(self):
        b,r,u=v.frozen();self.assertEqual((len(b),len(r),len(u)),(5,2,801));self.assertTrue(set(r)<=set(b))
    def test_scope(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'x.py').write_bytes(b'abc');u={'x.py':{'sha256':v.sha(p/'x.py'),'bytes':'3'}};c=v.scope_card(['x.py'],u,p);self.assertEqual(c['source_bytes'],3)
            (p/'x.py').write_bytes(b'bad');self.assertRaises(RuntimeError,v.scope_card,['x.py'],u,p)
    def test_request_redaction(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'request.json';p.write_text(json.dumps({'messages':[{'role':'user','content':'PRIVATE'}],'model':'qwen/qwen3-coder'}));self.assertNotIn('PRIVATE',str(v.request_meta(p)))
    def test_discovery(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);o=p/'out';o.mkdir();(p/'scripts').mkdir();(p/'scripts'/'eval.py').write_text('# swebench');(p/'scripts'/'tasks').mkdir();(p/'scripts'/'tasks'/'hidden.py').write_text('# swebench');r=v.discover(p,o);self.assertEqual(len(r),1);self.assertTrue(r[0]['exported'])
if __name__=='__main__':unittest.main(verbosity=2)
