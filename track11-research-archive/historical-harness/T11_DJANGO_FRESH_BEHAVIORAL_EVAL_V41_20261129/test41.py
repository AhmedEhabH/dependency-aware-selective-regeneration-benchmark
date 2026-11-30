import contextlib,io,json,os,subprocess,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import eval41 as e
class Tests(unittest.TestCase):
 def test_real_final(self):
  r=e.source();self.assertEqual(r['accepted_count'],144);self.assertEqual(r['known_cost_usd'],'4.8370357');self.assertEqual(len(e.d.expected_order(e.q.IDS)),144)
 def test_chain(self):
  self.assertEqual(e.b.chain()[30]['control_qualified_tasks'],18);self.assertEqual(e.r.source()['accepted_count'],125)
 def test_coverage(self):
  c=e.e39.coverage(e.e39.source());self.assertEqual(c['counts']['RMCSS'],{'ZERO':5,'PARTIAL':4,'FULL':9,'UNDEFINED':0});self.assertEqual(c['outside_universe_total'],2)
 def test_source_tamper(self):
  with patch.object(e,'PIN','0'*64):
   with self.assertRaises(RuntimeError):e.source()
 def test_checkpoint(self):
  with tempfile.TemporaryDirectory() as p:
   d=Path(p);(d/'test.log').write_text('original');x={'repair_status':'NO_EDITS'};e.seal(d,{'a':1},x);self.assertEqual(e.completed(d,{'a':1}),x)
   (d/'test.log').write_text('changed')
   with self.assertRaises(RuntimeError):e.completed(d,{'a':1})
 def test_nonterminal(self):
  with tempfile.TemporaryDirectory() as p:
   with self.assertRaises(RuntimeError):e.seal(Path(p),{}, {'repair_status':'INFRA'})
 def test_grade(self):
  c={'identity':{'f2p_total':2,'p2p_total':3}};g={'f2p_pass':2,'f2p_total':2,'p2p_pass':3,'p2p_total':3,'resolved':True};self.assertEqual(e.grade_check(g,c),g)
  for key,val in [('p2p_pass',2),('p2p_total',4),('resolved',False)]:
   with self.assertRaises(RuntimeError):e.grade_check(dict(g,**{key:val}),c)
 def test_zero_p2p(self):
  c={'identity':{'f2p_total':1,'p2p_total':0}};g={'f2p_pass':1,'f2p_total':1,'p2p_pass':0,'p2p_total':0,'resolved':True};self.assertEqual(e.grade_check(g,c),g)
 def test_summary(self):
  r=[{'model':'QWEN','arm':'BM25','grade':None,'resolved':False,'repair_status':'NO_EDITS','coverage':{'coverage_class':'FULL'},'repair_telemetry':{'total_tokens':1,'cost_usd':0.01}}];s=e.summarize(r)['QWEN']['BM25'];self.assertIsNone(s['assigned_success_rate']);self.assertEqual(s['coverage_association']['FULL']['success_rate'],0);self.assertIsNone(s['coverage_association']['ZERO']['success_rate'])
 def test_isolation(self):
  a=e.v.docker();self.assertEqual(a[a.index('--network')+1],'none');self.assertEqual(a[a.index('--pull')+1],'never');self.assertIn('OPENROUTER_API_KEY=',a)
 def test_stop_before_eval(self):
  with tempfile.TemporaryDirectory() as p,patch.object(e,'verified_inputs',side_effect=RuntimeError('STOP_MOCK')),patch.object(e,'evaluate_one') as eval,patch.dict(os.environ,{'OPENROUTER_API_KEY':''}):
   root=Path(p);a=type('Args',(),{'wp2':root,'download':root/'downloads'})()
   with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(e.main(a),41)
   eval.assert_not_called();r=json.loads(zipfile.ZipFile(next(a.download.glob('*.zip'))).read('REPORT.json'));self.assertEqual(r['new_model_posts'],0);self.assertEqual(r['terminal_count'],0)
 def test_real_stub_patch(self):
  with tempfile.TemporaryDirectory() as p:
   root=Path(p);repo=root/'repo';repo.mkdir();env=e.v.env();env['GIT_CONFIG_COUNT']='0'
   def g(*a):return subprocess.run(['git','-C',str(repo),*a],check=True,capture_output=True,env=env)
   g('init','-q','--template=');g('config','core.autocrlf','false');(repo/'a.py').write_bytes(b'x = 1\n');g('add','a.py');g('-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','parent')
   issue=root/'issue.txt';issue.write_bytes(b'Change x to 2.');scope=root/'scope.txt';scope.write_bytes(b'a.py\n');stub=root/'reply.txt';stub.write_bytes(b'@@@ FILE: a.py\n<<<<<<< SEARCH\nx = 1\n=======\nx = 2\n>>>>>>> REPLACE\n')
   def run(out,args):return subprocess.run([sys.executable,str(e.H/'generate.py'),'--repo',str(repo),'--request',str(issue),'--scope',str(scope),'--out',str(out),'--max-output-tokens','16384','--extra-body-json',str(e.H/'provider.json'),*args],env=env,capture_output=True)
   dry=root/'dry';z=run(dry,['--dry-run']);self.assertEqual(z.returncode,0,z.stderr);out=root/'out';z=run(out,['--stub-response',str(stub),'--expect-request-sha256',e.hf(dry/'request.json')]);self.assertEqual(z.returncode,0,z.stdout+z.stderr);r=e.read(out/'attempt.json');self.assertEqual(r['status'],'PATCH_READY');self.assertEqual(r['posts'],0);self.assertEqual(r['files_changed'],['a.py']);self.assertEqual((repo/'a.py').read_bytes(),b'x = 1\n');self.assertIn(b'+x = 2',(out/'patch.diff').read_bytes())
if __name__=='__main__':unittest.main(verbosity=2)
