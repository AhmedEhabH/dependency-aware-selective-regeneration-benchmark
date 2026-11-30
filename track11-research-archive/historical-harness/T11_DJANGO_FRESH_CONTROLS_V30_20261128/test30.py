import unittest,tempfile,subprocess,os,json,hashlib,types,shutil
from unittest.mock import patch
import qualify30 as q
P=q.P

def sample(f=1,p=5):
 return {'PARENT':{'f2p_pass':0,'f2p_total':f,'p2p_pass':p,'p2p_total':p,'resolved':False},'REFERENCE':{'f2p_pass':f,'f2p_total':f,'p2p_pass':p,'p2p_total':p,'resolved':True}}
class Tests(unittest.TestCase):
 def test_receipt(self):
  r,raw=q.receipt();self.assertEqual(len(r['tasks']),18);self.assertEqual(r['qualified_tasks'],0);self.assertEqual([t['instance_id'] for t in r['tasks']],q.IDS);self.assertEqual(r['withheld_ids'],['django__django-11490','django__django-16263'])
 def test_pinned_original_evaluator(self):
  self.assertEqual(q.hf(q.H/'evaluate.sh'), 'd6a32afba429949a514fbd4c5bcab8dfa3f8316f04a14ba3d5c42dced6f2eebc');self.assertEqual(q.hf(q.H/'grade22.py'),'3d8c205fa37f3292a3292d9b1928d6e9f38ef9750c6e9b2ec51bbd2d85430e31')
 def test_qualified(self):self.assertTrue(q.qualified(sample(),1,5))
 def test_parent_failure_required(self):
  g=sample();g['PARENT']['f2p_pass']=1;self.assertFalse(q.qualified(g,1,5))
 def test_parent_preservation(self):
  g=sample();g['PARENT']['p2p_pass']=4;self.assertFalse(q.qualified(g,1,5))
 def test_reference_regression(self):
  g=sample();g['REFERENCE']['p2p_pass']=4;self.assertFalse(q.qualified(g,1,5))
 def test_reference_must_resolve(self):
  g=sample();g['REFERENCE']['resolved']=False;self.assertFalse(q.qualified(g,1,5))
 def test_zero_f2p_not_qualified(self):self.assertFalse(q.qualified(sample(0),0,5))
 def test_test_count_drift(self):self.assertFalse(q.qualified(sample(),2,5))
 def test_network_and_secret_env(self):
  a=q.docker();self.assertEqual(a[a.index('--network')+1],'none');self.assertEqual(a[a.index('--pull')+1],'never');self.assertIn('OPENROUTER_API_KEY=',a)
  with patch.dict(os.environ,{'OPENROUTER_API_KEY':'fake','HF_TOKEN':'fake','PYTHONOPTIMIZE':'1'}):
   e=q.env();self.assertNotIn('OPENROUTER_API_KEY',e);self.assertNotIn('HF_TOKEN',e);self.assertNotIn('PYTHONOPTIMIZE',e)
 def test_image_pin(self):
  t=q.expected_image(q.IDS[0]);im={'Os':'linux','Architecture':'amd64','Id':'sha256:'+'a'*64,'RepoDigests':[t.split(':')[0]+'@sha256:'+'b'*64]}
  with patch.object(q,'cmd',return_value=types.SimpleNamespace(returncode=0,stdout=json.dumps([im]).encode())):
   self.assertEqual(q.inspect_image(t,t)['id'],im['Id']);im['Architecture']='arm64'
  with patch.object(q,'cmd',return_value=types.SimpleNamespace(returncode=0,stdout=json.dumps([im]).encode())):
   with self.assertRaisesRegex(RuntimeError,'IMAGE_IDENTITY'):q.inspect_image(t,t)
 def test_disk_guard(self):
  with tempfile.TemporaryDirectory() as tmp,patch.object(q.shutil,'disk_usage',return_value=types.SimpleNamespace(free=20*q.GIB)),patch.object(q,'cmd',return_value=types.SimpleNamespace(stdout=b'overlay 99999999 10000 1000 1% /\n')):
   with self.assertRaisesRegex(RuntimeError,'LOW_DOCKER_DISK'):q.space(P(tmp))
 def test_checkpoint_drift(self):
  with tempfile.TemporaryDirectory() as tmp:
   d=P(tmp);ident={'f2p_total':1,'p2p_total':5};g=sample();q.put(d/'GRADES.json',g);tim={}
   for m in ('PARENT','REFERENCE'):
    p=d/(m+'.log');p.write_bytes(m.encode());tim[m]={'exit':0,'log_sha256':q.hf(p)}
   rec={'status':'CONTROL_QUALIFIED','controls':{'grades':g,'timings':tim}};q.put(d/'CHECKPOINT.json',{'identity':ident,'files':q.files_hash(d),'result':rec});self.assertEqual(q.validate_checkpoint(d,ident),rec);(d/'PARENT.log').write_bytes(b'drift')
   with self.assertRaisesRegex(RuntimeError,'CHECKPOINT_DRIFT'):q.validate_checkpoint(d,ident)
 def test_real_parent(self):
  with tempfile.TemporaryDirectory() as tmp:
   d=P(tmp);q.git(d,'init','-q');q.git(d,'config','core.autocrlf','false');(d/'a.py').write_bytes(b'x=1\n');q.git(d,'add','a.py');q.git(d,'-c','user.name=Test','-c','user.email=test@example.invalid','-c','commit.gpgsign=false','commit','-m','parent');parent=q.git(d,'rev-parse','HEAD');tree=q.git(d,'rev-parse','HEAD^{tree}');q.verify_parent(d,parent,tree,1);(d/'a.py').write_bytes(b'x=2\n');
   with self.assertRaisesRegex(RuntimeError,'PARENT_DIRTY'):q.verify_parent(d,parent,tree,1)
 def test_control_command_and_log(self):
  with tempfile.TemporaryDirectory() as tmp:
   d=P(tmp);ev=d/'ev';ev.mkdir();(ev/'eval.sh').write_bytes(b'echo ok');p=d/'empty.diff';p.write_bytes(b'');im={'id':'sha256:'+'a'*64}
   with patch.object(q,'cmd',return_value=types.SimpleNamespace(stdout=b'V13_EVAL_SCRIPT_STARTED\n',stderr=b'other',returncode=0)) as cmd:
    r=q.run_control(d,ev,'parent','tree',im,'PARENT',p,d);a=cmd.call_args.args[0];self.assertIn(im['id'],a);self.assertIn('none',a);self.assertIn('never',a);self.assertTrue(all('readonly' in a[i+1] for i,x in enumerate(a) if x=='--mount'));self.assertEqual(r['log_sha256'],q.hf(d/'PARENT.log'));self.assertTrue((d/'PARENT_STARTED.json').is_file())
 def test_review_not_admission(self):
  i={'instance_id':q.IDS[0],'eval_hashes':{'row.json':'x'}};r=q.review_template(i,{'status':'CONTROL_QUALIFIED'},P('ev'),P('controls'));self.assertEqual(r['review_status'],'PENDING_INDEPENDENT_REVIEW');self.assertIsNone(r['decision'])
if __name__=='__main__':unittest.main(verbosity=2)
