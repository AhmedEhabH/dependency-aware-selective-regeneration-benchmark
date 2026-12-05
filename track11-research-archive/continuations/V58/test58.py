import unittest,os,zipfile,copy,hashlib,ast,tempfile,socket
from pathlib import Path as P
from unittest.mock import patch
import score58 as s
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=s.load(P(os.environ['V58_TEST_REPORT']),s.PIN57)
        with zipfile.ZipFile(P(os.environ['V58_TEST_SOURCE'])) as z:
            cls.sources={n:z.read(n) for n in z.namelist()}
    def test_actual_v57(self):s.check57(self.r)
    def test_actual_sources(self):
        self.assertEqual({n:hashlib.sha256(b).hexdigest() for n,b in self.sources.items()},s.SOURCE)
        tree=ast.parse(self.sources['run_v6.py']);f=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='score');self.assertEqual([x.arg for x in f.args.args],['mods','th','paths','rows','ep','top1','sparse','model'])
    def test_drift(self):
        r=copy.deepcopy(self.r);r['selector_interfaces']['run_v6.py']['sha256']='0'*64
        with self.assertRaises(RuntimeError):s.check57(r)
    def test_incomplete(self):
        r=copy.deepcopy(self.r);r['raw_receipts_verified']=18
        with self.assertRaises(RuntimeError):s.check57(r)
    def test_no_authorization(self):
        r=copy.deepcopy(self.r);r['dispatch_authorized']=True
        with self.assertRaises(RuntimeError):s.check57(r)
    def test_hard_boundary(self):
        a=s.scopes(list('abcdefghi'),list('abcde'),list('efghi'),['a'],list('abc'));self.assertEqual(a['adaptive_route'],'HARD_COMPACT');self.assertEqual(a['policies']['ADAPTIVE_COMPACT'],a['policies']['HARD_COMPACT'])
    def test_soft_boundary(self):
        a=s.scopes(list('abcdefghi'),list('abcde'),list('efghi'),['a'],list('ab'));self.assertEqual(a['adaptive_route'],'SOFT');self.assertEqual(a['policies']['ADAPTIVE_COMPACT'],a['policies']['SOFT'])
    def test_five_arms(self):
        a=s.scopes(list('abcdefghi'),list('abcde'),list('efghi'),['a'],list('abc'));p=a['policies'];self.assertEqual(set(p),set(s.ARMS));self.assertEqual(p['NATIVE_LIKE']['guidance'],[]);self.assertEqual(p['SOFT']['read'],p['HARD_COMMON']['read']);self.assertEqual(p['HARD_COMMON']['write'],p['HARD_COMPACT']['write']);self.assertEqual(p['HARD_COMPACT']['read'],a['S'])
    def test_empty_scope(self):
        with self.assertRaises(RuntimeError):s.scopes(list('abcdefghi'),list('abcde'),list('efghi'),['a'],[])
    def test_illegal_scope(self):
        with self.assertRaises(RuntimeError):s.scopes(list('abcdefghi'),list('abcde'),list('efghi'),['a'],['z'])
    def test_duplicate(self):
        with self.assertRaises(RuntimeError):s.scopes(list('abcdefghi'),list('abcde'),list('efghi'),['a'],['a','a'])
    def test_offline(self):
        with patch.object(socket.socket,'connect',s.no_net),self.assertRaises(RuntimeError):
            with socket.socket() as x:x.connect(('127.0.0.1',1))
    def test_history_reconstruction(self):
        from types import SimpleNamespace
        class Hist:
            def n_production_changing_commits(self):return len(self.commits)
        with tempfile.TemporaryDirectory() as tmp:
            p=P(tmp);files={'DENSE_RANKS.json':[{'path':'a','dense_rank':1,'dense_file_score':.3,'units':1},{'path':'b','dense_rank':2,'dense_file_score':None,'units':0}], 'EPISODIC_SIGNALS.json':{},'COCHANGE_TOP1.json':{},'FILE_HISTORY_COUNTS.json':{'a':1,'b':0},'PRIVATE_PARENT_HISTORY.json':[{'sha':'1','subject':'s','body':'','paths':['a','a','other']}]}
            for n,x in files.items():s.put(p/n,x)
            t={'files':2,'dense_top1':'a','episode_files':0,'cochange_top1_files':0,'production_changing_commits':1,'parent':'parent'};mods={'history':SimpleNamespace(TaskHistory=Hist,CommitRecord=lambda *x:x)};paths,rows,ep,top,th=s.read_signals(p,{1:'a',2:'b'},t,mods);self.assertEqual(th.history_change_count,{'a':1,'b':0});self.assertEqual(paths,['a','b'])
if __name__=='__main__':unittest.main(verbosity=2)
