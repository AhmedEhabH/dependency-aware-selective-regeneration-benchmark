import unittest, tempfile, subprocess, pathlib, json, os
from unittest.mock import patch
import policy43 as p

class Tests(unittest.TestCase):
 def setUp(self):
  self.c=['a.py','b.py','c.py'];self.s=['b.py'];self.scopes={'BM25':['a.py','b.py'],'DENSE_K5':['c.py','b.py'],'SIP':['c.py'],'RMCSS':['b.py']};self.common=p.body('fix a bug',[(x,'old\n') for x in self.c]);self.edit='@@@ FILE: a.py\n<<<<<<< SEARCH\nold\n=======\nnew\n>>>>>>> REPLACE\n'
 def test_source_chain(self):
  a,_=p.q.receipt();b=p.d.source();c=p.read35();self.assertEqual([t['instance_id'] for t in a['tasks']],p.q.IDS);self.assertEqual([t['instance_id'] for t in b['tasks']],p.q.IDS);self.assertEqual(list(c),p.q.IDS)
 def test_frozen_parser(self):p.d.pin(p.H/'generate.py',p.v.PINS['generate.py'])
 def test_pool(self):self.assertEqual(p.pool(self.scopes),(self.c,self.s))
 def test_no_tests(self):
  self.scopes['SIP']=['tests/test_example.py'];self.assertRaises(RuntimeError,p.pool,self.scopes)
 def test_same_context(self):
  for pol in p.POL:
   x=p.messages(pol,self.common,self.s);self.assertEqual(x[1]['content'].split('## Policy\n')[0],self.common);self.assertEqual(x[0]['content'],p.SYSTEM)
  self.assertNotIn('Preferred files',p.messages('NATIVE_LIKE',self.common,self.s)[1]['content']);self.assertIn('b.py\nWrite policy',p.messages('SOFT',self.common,self.s)[1]['content'])
 def test_policies(self):
  for pol in ('NATIVE_LIKE','SOFT'):self.assertEqual(p.authorize_blocks(self.edit,pol,self.c,self.s)['status'],'AUTHORIZED_BLOCKS_ONLY')
  r=p.authorize_blocks(self.edit,'HARD',self.c,self.s);self.assertEqual(r['status'],'SCOPE_DENIAL');self.assertEqual(r['blocks'],[]);self.assertEqual(r['denied'],['a.py'])
 def test_denial_atomic(self):
  r=p.authorize_blocks(self.edit.replace('a.py','b.py')+self.edit,'HARD',self.c,self.s);self.assertEqual(r['blocks'],[]);self.assertEqual(r['status'],'SCOPE_DENIAL')
 def test_outside_pool(self):
  for pol in p.POL:self.assertEqual(p.authorize_blocks(self.edit.replace('a.py','other.py'),pol,self.c,self.s)['status'],'SCOPE_DENIAL')
 def test_need_file(self):
  r=p.authorize_blocks('@@@ NEED_FILE: outside.py | needed\n','HARD',self.c,self.s);self.assertEqual(r['status'],'NO_EDITS');self.assertEqual(r['need_files'][0]['path'],'outside.py')
 def test_bad_path(self):self.assertRaises(p.g.Stop,p.authorize_blocks,self.edit.replace('a.py','../outside.py'),'SOFT',self.c,self.s)
 def test_invalid_format(self):self.assertRaises(p.g.Stop,p.authorize_blocks,self.edit.replace('>>>>>>> REPLACE',''),'HARD',self.c,self.s)
 def test_order(self):
  order=p.order(p.q.IDS);self.assertEqual(len(order),108);self.assertEqual(len(set(order)),108)
  for i in p.q.IDS:self.assertEqual(sum(x[0]==i for x in order),6)
 def test_payload(self):
  for pol in p.POL:
   msg=p.messages(pol,self.common,self.s)
   for m in p.d.MODELS:p.d.validate(p.d.enc(p.payload(m,msg)),m)
 def test_real_git_exact_edit(self):
  with tempfile.TemporaryDirectory() as tmp:
   repo=pathlib.Path(tmp)/'repo';repo.mkdir()
   def git(*args):return subprocess.run(['git','-C',str(repo),*args],check=True,capture_output=True).stdout
   git('init');git('config','user.email','fixture@example.invalid');git('config','user.name','Fixture');git('config','core.autocrlf','false')
   for name in self.c:(repo/name).write_bytes(b'old\n')
   git('add','.');git('commit','-m','fixture');head=git('rev-parse','HEAD');tracked=p.g.head_files(str(repo))
   for pol in ('NATIVE_LIKE','SOFT'):
    r=p.authorize_blocks(self.edit,pol,self.c,self.s);changes,denied,applied=p.g.apply_blocks(r['blocks'],set(p.permitted(pol,self.c,self.s)),tracked,str(repo),False);self.assertEqual(changes,{'a.py':b'new\n'});self.assertFalse(denied)
    with tempfile.TemporaryDirectory() as scratch:
     diff,tree=p.g.build_patch(str(repo),changes,tracked,scratch);self.assertIn(b'diff --git a/a.py b/a.py',diff)
   r=p.authorize_blocks(self.edit.replace('a.py','b.py'),'HARD',self.c,self.s);changes,denied,applied=p.g.apply_blocks(r['blocks'],set(self.s),tracked,str(repo),False);self.assertEqual(changes,{'b.py':b'new\n'});self.assertFalse(denied)
   self.assertEqual(git('rev-parse','HEAD'),head);self.assertEqual(git('status','--porcelain'),b'');self.assertEqual((repo/'a.py').read_bytes(),b'old\n')
 def test_no_network(self):self.assertRaisesRegex(RuntimeError,'STOP_NETWORK',p.no_net)
if __name__=='__main__':unittest.main(verbosity=2)
