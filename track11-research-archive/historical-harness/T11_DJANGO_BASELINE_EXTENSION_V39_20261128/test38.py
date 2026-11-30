import unittest,tempfile,subprocess,sys,os,json,zipfile,contextlib,io
from pathlib import Path
from unittest.mock import patch
import preflight38 as m
import run22 as v
class Tests(unittest.TestCase):
    def test_actual_chain(self):
        a=m.chain();self.assertEqual(sum(x['selected_bytes'] for x in a[37]['selections']),746408);self.assertEqual(a[37]['known_sip_cost_usd'],'0.0744954')
    def test_pin_tamper(self):
        with patch.dict(m.PINS,{37:'0'*64}):
            with self.assertRaises(RuntimeError):m.chain()
    def test_order(self):
        o=m.order();self.assertEqual(len(set(o)),72);self.assertEqual(o[:4],[(m.IDS[0],'QWEN','BM25'),(m.IDS[0],'QWEN','RMCSS'),(m.IDS[0],'CLAUDE','BM25'),(m.IDS[0],'CLAUDE','RMCSS')]);self.assertEqual(o[4],(m.IDS[1],'CLAUDE','RMCSS'))
    def test_metrics_outside(self):
        x=m.fidelity(['a','b'],['a','z']);self.assertEqual((x['tp'],x['fp'],x['fn'],x['f1']),(1,1,1,.5));self.assertFalse(x['full_coverage'])
    def test_empty_eligible(self):
        x=m.fidelity(['a'],[]);self.assertIsNone(x['recall']);self.assertIsNone(x['full_coverage']);a=m.aggregate([x]);self.assertEqual(a['coverage_denominator_nonempty_gold'],0);self.assertIsNone(a['micro_recall'])
    def test_micro_macro(self):
        a=m.aggregate([m.fidelity(['a'],['a']),m.fidelity(['b','c'],['d','e'])]);self.assertEqual(a['micro_recall'],1/3);self.assertEqual(a['macro_recall']['mean'],.5);self.assertEqual(a['full_coverage_tasks'],1)
    def test_size_match(self):
        u=list('abcdef');s=m.sets(list('abcde'),['b'],['a','f'],list('fedcba'),u);self.assertEqual(s['BM25_MATCHED'],['a','b']);self.assertEqual(s['DENSE_MATCHED'],['f','e'])
    def test_missing_universe(self):
        with self.assertRaises(RuntimeError):m.sets(list('abcde'),['b'],['z'],list('fedcba'),list('abcdef'))
    def test_paired(self):
        rows=[{'k':{'RMCSS':{'recall':a},'BM25':{'recall':b}}} for a,b in [(1,0),(0,1),(1,1),(None,0)]];self.assertEqual(m.paired(rows,'k','BM25','recall'),dict(wins=1,losses=1,ties=1,unavailable=1,assigned=4))
    def test_gold_rules(self):
        self.assertEqual(v.gold_paths(b'diff --git a/django/a.py b/django/a.py\ndiff --git a/tests/test_a.py b/tests/test_a.py\n'),['django/a.py'])
        with self.assertRaises(RuntimeError):v.gold_paths(b'diff --git a/old b/new\n')
    def test_isolation(self):
        a=v.docker();self.assertEqual(a[a.index('--network')+1],'none');self.assertEqual(a[a.index('--pull')+1],'never');self.assertIn('OPENROUTER_API_KEY=',a)
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-not-real','GIT_DIR':'bad'}):self.assertNotIn('OPENROUTER_API_KEY',v.env());self.assertNotIn('GIT_DIR',v.env());self.assertEqual(v.env()['GIT_ALLOW_PROTOCOL'],'')
    def test_no_gold_after_failed_prepare(self):
        with tempfile.TemporaryDirectory() as d,patch.object(m,'prepare',side_effect=RuntimeError('STOP_TEST')),patch.object(m,'evaluate') as ev,patch.dict(os.environ,{'OPENROUTER_API_KEY':''}):
            root=Path(d)
            with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(m.run(root,root/'downloads'),38)
            ev.assert_not_called();z=next((root/'downloads').glob('*.zip'));r=json.loads(zipfile.ZipFile(z).read('REPORT.json'));self.assertFalse(r['evaluator_only_gold_read']);self.assertEqual(r['new_model_posts'],0)
    def test_real_git_and_dry(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);repo=root/'repo';repo.mkdir();env=v.env();env['GIT_CONFIG_COUNT']='0'
            def g(*a):subprocess.run(['git','-C',str(repo),*a],env=env,check=True,capture_output=True)
            g('init','-q','--template=');g('config','core.autocrlf','false');g('config','core.hooksPath',str(root/'no-hooks'));(repo/'a.py').write_bytes(b'x = 1\n');g('add','a.py');g('-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','parent');issue=root/'issue.txt';issue.write_bytes(b'Change x to 2.');scope=root/'scope.txt';scope.write_bytes(b'a.py\n');out=root/'out'
            z=subprocess.run([sys.executable,str(m.H/'generate.py'),'--repo',str(repo),'--request',str(issue),'--scope',str(scope),'--out',str(out),'--max-output-tokens','16384','--extra-body-json',str(m.H/'provider.json'),'--dry-run'],capture_output=True,env=env)
            self.assertEqual(z.returncode,0,z.stderr);a=v.read(out/'attempt.json');self.assertEqual(a['posts'],0);self.assertEqual(a['status'],'DRY_RUN_NO_CALL');r=v.read(out/'request.json');c=v.convert(r);self.assertEqual(c['messages'],r['messages']);self.assertEqual(c['model'],v.MODEL);self.assertEqual(a['request_sha256'],v.hf(out/'request.json'));self.assertEqual(v.card(repo,['a.py'],None)[0]['sha256'],v.sha(b'x = 1\n'))
    def test_guard(self):self.assertGreater(m.guard(1000,'CLAUDE'),m.guard(1000,'QWEN'))
if __name__=='__main__':unittest.main(verbosity=2)
