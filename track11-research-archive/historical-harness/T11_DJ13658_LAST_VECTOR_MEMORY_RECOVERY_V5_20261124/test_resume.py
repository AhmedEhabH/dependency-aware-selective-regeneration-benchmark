import unittest,tempfile,os,json,zipfile
from pathlib import Path
from unittest.mock import patch
import resume as r
import consolidated as c
import batch02 as b2
class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.g=c.Group('B047_P01','CODE',('a',),47); self.texts={'a':'abc'}
    def fail(self,g,base):
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test'}),patch.object(b2,'safe_transport',return_value=(429,{})):
            with self.assertRaises(RuntimeError):c.post(g,self.texts,'',base/'groups'/g.id)
    def success(self,g,base):
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test'}),patch.object(b2,'safe_transport',return_value=(200,{'model':b2.PROVIDER_ALIAS,'data':[{'index':0,'embedding':[.1]*4096}],'usage':{'prompt_tokens':1,'total_tokens':1,'cost':1e-7}})):
            c.post(g,self.texts,'',base/'groups'/g.id)
    def test_429_deferred_and_recovery_last(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);self.fail(self.g,base); other=c.Group('B048_P01','CODE',('a',),48)
            done,pending,exhausted,failed=r.classify([self.g,other],base)
            self.assertEqual(pending,[other,r.recover(self.g)]);self.assertEqual(failed,[self.g.id]);self.assertFalse(done)
    def test_recovery_accepted_once(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);self.fail(self.g,base);self.success(r.recover(self.g),base)
            self.assertEqual(r.classify([self.g],base)[0],[r.recover(self.g)]);self.assertFalse(r.classify([self.g],base)[1])
    def test_second_429_exhausted(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);self.fail(self.g,base);self.fail(r.recover(self.g),base)
            self.assertEqual(r.classify([self.g],base)[2],[self.g.id]);self.assertFalse(r.classify([self.g],base)[1])
    def test_partial_unknown_blocks(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);(base/'groups'/self.g.id).mkdir(parents=True)
            with self.assertRaises(RuntimeError):r.classify([self.g],base)
    def test_wrong_429_marker_blocks(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);self.fail(self.g,base);p=base/'groups'/self.g.id/'HTTP_STATUS.json';p.write_text('{"status_code":500}')
            with self.assertRaises(RuntimeError):r.classify([self.g],base)
    def test_429_continues_once_and_stops_on_second(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'OPENROUTER_API_KEY':'test'}),patch.object(b2,'safe_transport',return_value=(429,{})) as post,patch.object(r.time,'sleep'):
            base=Path(d);gs=[self.g,c.Group('B048_P01','CODE',('a',),48),c.Group('B049_P01','CODE',('a',),49)]; done=[]
            cost,n,failed,reason=r.execute_groups(gs,self.texts,'',base,done)
            self.assertEqual(n,2);self.assertEqual(post.call_count,2);self.assertEqual(reason,'STOP_TWO_CONSECUTIVE_429');self.assertFalse((base/'groups'/gs[2].id).exists())
    def test_pins_and_budget(self):
        p=c.load(r.HERE/'V2_EVIDENCE_PINS.json');self.assertEqual(sum(n.endswith('/SAFE_RECEIPT.json') for n in p),30);self.assertIn('groups/B047_P01/HTTP_STATUS.json',p);self.assertEqual(r.MAX,92)
if __name__=='__main__':unittest.main(verbosity=2)
