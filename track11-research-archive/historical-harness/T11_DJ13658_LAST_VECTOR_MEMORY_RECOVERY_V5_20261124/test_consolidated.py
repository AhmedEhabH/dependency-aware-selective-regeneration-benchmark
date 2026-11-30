import unittest, tempfile, json, os, subprocess, sys
from pathlib import Path
from unittest.mock import patch
import consolidated as c
import batch02 as b2
import history_worker as h
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _,sizes=b2.load_expected_csvs(c.HERE)
        cls.texts={k:'x'*n for k,n in sizes.items()}
        cls.groups,cls.deferred=c.build_plan(cls.texts,'query')
    def test_manifest(self):b2.require_files();c.old_series.legacy()
    def test_exact_counts(self):
        self.assertEqual(len(self.groups),122);self.assertEqual(len(self.deferred),8)
        self.assertEqual(sum(len(g.keys) for g in self.groups if g.kind=='CODE'),7662)
    def test_no_lost_units(self):
        normal=[k for g in self.groups if g.kind=='CODE' for k in g.keys];skip=[x['unit_sha256'] for x in self.deferred]
        self.assertEqual(sorted(normal+skip),sorted(self.texts)[1024:]);self.assertEqual(len(set(normal+skip)),7670)
    def test_recovery_last(self):self.assertEqual(c.keyhash(self.groups[-2].keys),b2.OLD_BATCH_SHA);self.assertEqual(self.groups[-1].kind,'ISSUE_QUERY')
    def test_all_bounds(self):
        for g in self.groups:
            s=[len(x.encode()) for x in c.inputs(g,self.texts,'query')];self.assertLessEqual(max(s),32768);self.assertLessEqual(sum(s),120000);self.assertLessEqual(len(s),64)
    def test_final_partial(self):self.assertEqual(len(self.groups[-3].keys),54)
    def test_pin_count(self):self.assertEqual(len(c.load(c.HERE/'PRIOR_RECEIPT_PINS.json')),15)
    def test_success_and_resume(self):
        g=c.Group('X','CODE',('a',),17)
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-only'}),patch.object(b2,'safe_transport',return_value=(200,{'model':b2.PROVIDER_ALIAS,'data':[{'index':0,'embedding':[0.1]*4096}],'usage':{'prompt_tokens':1,'total_tokens':1,'cost':1e-7}})) as mock:
            out=Path(d)/'g';self.assertFalse(c.retained(g,out));self.assertEqual(c.post(g,{'a':'abc'},'',out),1e-7);self.assertTrue(c.retained(g,out));self.assertEqual(mock.call_count,1)
            with self.assertRaises(FileExistsError):c.post(g,{'a':'abc'},'',out)
            self.assertEqual(mock.call_count,1)
    def test_http_stop(self):
        g=c.Group('Y','CODE',('a',),17)
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-only'}),patch.object(b2,'safe_transport',return_value=(429,{})) as mock:
            out=Path(d)/'g'
            with self.assertRaises(RuntimeError):c.post(g,{'a':'abc'},'',out)
            self.assertEqual(mock.call_count,1)
            with self.assertRaises(RuntimeError):c.retained(g,out)
    def test_bad_identity(self):
        g=c.Group('Z','CODE',('a',),17)
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-only'}),patch.object(b2,'safe_transport',return_value=(200,{'model':'wrong','data':[{'index':0,'embedding':[0.1]*4096}],'usage':{'cost':0.01}})):
            out=Path(d)/'g'
            with self.assertRaises(RuntimeError):c.post(g,{'a':'abc'},'',out)
            self.assertTrue((out/'PRIVATE_QUARANTINE_VECTORS.json').is_file());self.assertFalse((out/'SAFE_RECEIPT.json').exists())
    def test_no_private_export(self):self.assertTrue(all('PRIVATE' not in n for n in c.SAFE));self.assertNotIn('PRIVATE_PARENT_HISTORY.json',c.SAFE)
    def test_synthetic_history(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);subprocess.run(['git','init','-q',d],check=True);subprocess.run(['git','-C',d,'config','user.name','Test'],check=True);subprocess.run(['git','-C',d,'config','user.email','test@example.invalid'],check=True)
            (r/'a.py').write_text('x=1');subprocess.run(['git','-C',d,'add','.'],check=True);subprocess.run(['git','-C',d,'commit','-qm','parent'],check=True);parent=h.git(r,'rev-parse','HEAD').strip()
            (r/'a.py').write_text('x=2');subprocess.run(['git','-C',d,'commit','-qam','future'],check=True)
            commits,task=h.index_parent(r,parent,{'a.py'});self.assertEqual(set(commits),{parent});self.assertEqual(task.history_change_count,{'a.py':1})
if __name__=='__main__':unittest.main(verbosity=2)
