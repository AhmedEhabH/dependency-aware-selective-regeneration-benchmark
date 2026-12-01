import json, os, tempfile, unittest, subprocess, types
from pathlib import Path as P
from unittest.mock import patch
import qualify51 as q

def grades(f=2,p=3):
 return {'PARENT':{'f2p_total':f,'f2p_pass':0,'p2p_total':p,'p2p_pass':p,'resolved':False},'REFERENCE':{'f2p_total':f,'f2p_pass':f,'p2p_total':p,'p2p_pass':p,'resolved':True}}
class Tests(unittest.TestCase):
 def test_source(self):
  r=q.source(P(os.environ['V51_TEST_SOURCE']));self.assertEqual(r['parents_ready'],20);self.assertEqual(r['preservation_applicable_count'],20)
 def test_source_tamper(self):
  with tempfile.TemporaryDirectory() as t:
   p=P(t)/'bad.zip';p.write_bytes(P(os.environ['V51_TEST_SOURCE']).read_bytes()+b'x')
   with self.assertRaisesRegex(RuntimeError,'STOP_PIN'):q.source(p)
 def test_evaluator_pins(self):
  for n,h in {'evaluate.sh':'d6a32afba429949a514fbd4c5bcab8dfa3f8316f04a14ba3d5c42dced6f2eebc','grade22.py':'3d8c205fa37f3292a3292d9b1928d6e9f38ef9750c6e9b2ec51bbd2d85430e31','measure41.sh':'a23c78b2fb89d72120ca9540255ce8839b1686647d452d1d9be4a455b516eac3'}.items():self.assertEqual(q.hf(q.H/n),h)
 def test_qualification(self):
  self.assertTrue(q.qualified(grades(),2,3))
  g=grades();g['PARENT']['f2p_pass']=1;self.assertFalse(q.qualified(g,2,3))
  g=grades();g['PARENT']['p2p_pass']=2;self.assertFalse(q.qualified(g,2,3))
  g=grades();g['REFERENCE'].update(p2p_pass=2,resolved=False);self.assertFalse(q.qualified(g,2,3))
  with self.assertRaisesRegex(RuntimeError,'GRADE_COUNTS'):q.qualified(grades(),3,3)
 def test_isolation(self):
  a=q.docker();self.assertEqual(a[a.index('--network')+1],'none');self.assertEqual(a[a.index('--pull')+1],'never');self.assertTrue(q.mount(P('.'),'/input')[1].endswith(',readonly'))
  with patch.dict(os.environ,{'OPENROUTER_API_KEY':'fake','HF_TOKEN':'fake'}):self.assertNotIn('OPENROUTER_API_KEY',q.env());self.assertNotIn('HF_TOKEN',q.env());self.assertEqual(q.env()['GIT_ALLOW_PROTOCOL'],'')
 def test_parent(self):
  with tempfile.TemporaryDirectory() as t:
   p=P(t);q.git(p,'init','-q');(p/'a').write_text('x\n');q.git(p,'add','a');q.git(p,'-c','user.name=Test','-c','user.email=test@example.invalid','-c','commit.gpgsign=false','commit','-qm','parent');h=q.git(p,'rev-parse','HEAD');tree=q.git(p,'rev-parse','HEAD^{tree}');q.git(p,'checkout','--detach','-q',h);branch=q.git(p,'for-each-ref','--format=%(refname)');q.git(p,'update-ref','-d',branch);q.verify_parent(p,h,tree,1);(p/'a').write_text('y\n')
   with self.assertRaisesRegex(RuntimeError,'PARENT_DIRTY'):q.verify_parent(p,h,tree,1)
 def test_checkpoint(self):
  with tempfile.TemporaryDirectory() as t:
   p=P(t);ident={'f2p_total':2,'p2p_total':3};g=grades();q.put(p/'GRADES.json',g);tim={}
   for m in ('PARENT','REFERENCE','GRADE'):
    f=p/(m+'.log');f.write_text(m);tim[m]={'exit':0,'log_sha256':q.hf(f)}
   r={'status':'CONTROL_QUALIFIED','grades':g,'timings':tim};q.put(p/'CHECKPOINT.json',{'identity':ident,'files':q.files(p),'result':r});self.assertEqual(q.completed(p,ident),r);(p/'PARENT.log').write_text('changed')
   with self.assertRaisesRegex(RuntimeError,'CHECKPOINT_DRIFT'):q.completed(p,ident)
 def test_partial(self):
  with tempfile.TemporaryDirectory() as t:
   with self.assertRaisesRegex(RuntimeError,'PARTIAL_CASE'):q.case(P(t),P(t),{},P(t))
 def test_image(self):
  tag=q.tag('django__django-123');im={'Os':'linux','Architecture':'amd64','Id':'sha256:'+'a'*64,'RepoDigests':[tag.split(':')[0]+'@sha256:'+'b'*64]}
  with patch.object(q,'cmd',side_effect=lambda *a,**kw:types.SimpleNamespace(returncode=0,stdout=json.dumps([im]).encode())):
   self.assertEqual(q.inspect(tag,tag)['id'],im['Id']);im['Architecture']='arm64'
   with self.assertRaisesRegex(RuntimeError,'IMAGE_IDENTITY'):q.inspect(tag,tag)
 def test_run_telemetry(self):
  def simulate(args,stdout,**kw):
   self.assertEqual(args[args.index('--network')+1],'none');stdout.write(b'V41_CGROUP 4096 123000\n');return types.SimpleNamespace(returncode=0)
  with tempfile.TemporaryDirectory() as t,patch.object(q.subprocess,'run',side_effect=simulate):
   r=q.run(P(t),'PARENT',['image','true'],10);self.assertEqual(r['docker_peak_ram_bytes'],4096);self.assertEqual(r['docker_cpu_seconds'],.123);self.assertEqual(r['exit'],0)
if __name__=='__main__':unittest.main(verbosity=2)
