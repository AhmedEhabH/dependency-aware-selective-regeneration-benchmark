import unittest,tempfile,subprocess,json,os
from pathlib import Path
from unittest.mock import patch
import freeze33 as f
class Tests(unittest.TestCase):
    def test_actual_receipts_and_audits(self):
        r=f.receipts();self.assertEqual(len(f.verify_audits(r[2])),2);self.assertEqual(r[-1]['reviewed_tasks'],0)
    def test_claim_boundary(self):
        p=f.load(f.H/'PROTOCOL_PROPOSAL.json');self.assertFalse(p['confirmatory']);self.assertFalse(p['dispatch_authorized']);self.assertEqual(p['roster']['preservation_n_per_model_arm'],16);self.assertEqual(p['phase1']['repair']['max_repair_calls'],72)
    def trace(self,d):
        allp=['a.py','b.py','c.py','d.py','e.py','f.py']; old=d/'old';folder=d/'full';folder.mkdir();old.write_text('# candidates=6\n'+'\n'.join(allp[:5])+'\n');(folder/'scope.txt').write_text(old.read_text());h=f.sha(('\n'.join(allp)+'\n').encode());f.put(folder/'trace.json',[{'locator':'paths','paths':allp,'sha256':h}]);r={'old_scope_sha256':f.hf(old),'full_scope_sha256':f.hf(folder/'scope.txt'),'trace_sha256':f.hf(folder/'trace.json'),'original_candidate_count':6,'universe_count':6,'reported_candidate_count':6,'requested_k':6,'top5_match':True,'exported_count':5,'nonexported_count':1,'accepted_locators':['paths'],'full_universe_sha256':h};return r,old,folder,allp
    def test_short_export_full_set(self):
        with tempfile.TemporaryDirectory() as d:
            r,o,p,a=self.trace(Path(d));self.assertEqual(f.universe(r,o,p,{'paths'})[0],a)
    def test_anchor(self):
        with tempfile.TemporaryDirectory() as d:
            r,o,p,a=self.trace(Path(d));self.assertEqual(f.universe(r,o,p,set(),set(a))[1],{'paths'})
    def test_trace_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            r,o,p,a=self.trace(Path(d));(p/'trace.json').write_text('[]');self.assertRaises(RuntimeError,f.universe,r,o,p,{'paths'})
    def test_no_rank_invention(self):
        with tempfile.TemporaryDirectory() as d:
            r,o,p,a=self.trace(Path(d));self.assertRaises(RuntimeError,f.universe,r,o,p,{'other'});r['nonexported_count']=0;self.assertRaises(RuntimeError,f.universe,r,o,p,{'paths'})
    def test_git_count_and_dedup(self):
        class Tok:
            def encode(self,u,add_special_tokens=True):return type('Enc',(),{'ids':list(u)})()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);subprocess.run(['git','-c','core.autocrlf=false','init',str(p)],check=True,capture_output=True,env=f.git_env());(p/'a.py').write_bytes(b'abc\n');(p/'b.py').write_bytes(b'abc\n');f.git(p,'add','.');f.git(p,'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-m','fixture');k=f.sha(b'abc\n');files={n:{'blob_sha256':k,'units':[k]} for n in ('a.py','b.py')};counts={};f.count_units(p,files,counts,lambda x:[x],Tok());self.assertEqual(counts,{k:4});f.count_units(p,files,counts,lambda x:[x],Tok());self.assertEqual(counts,{k:4});self.assertRaises(RuntimeError,f.count_units,p,{'a.py':{'blob_sha256':'x','units':[k]}},{},lambda x:[x],Tok())
    def test_analysis_zero_p2p(self):
        import analysis33 as a
        rows=[{'instance_id':i,'status':'GRADED','grade':{'f2p_pass':1,'f2p_total':1,'p2p_pass':0 if i in a.ABSENT else 1,'p2p_total':0 if i in a.ABSENT else 1,'resolved':True}} for i in a.IDS];r=a.summarize(rows);self.assertEqual((r['resolved'],r['p2p_fully_passed'],r['f2p_only_resolved']),(18,16,2));rows[0]['grade']=None;r=a.summarize(rows);self.assertEqual(r['p2p_unknown_grade'],1);self.assertEqual(r['resolved'],17)
    def test_network_block(self):self.assertRaises(RuntimeError,f.no_net)
    def test_no_authorization(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);self.assertEqual(f.main(p,p/'download',''),33);r=f.load(next((p/'audit_results').rglob('REPORT.json')));self.assertFalse(r['dispatch_authorized']);self.assertEqual(r['stop'],'STOP_AUTH_OR_KEY');self.assertEqual(r['independent_human_review'],'NOT_PERFORMED')
if __name__=='__main__':unittest.main(verbosity=2)
