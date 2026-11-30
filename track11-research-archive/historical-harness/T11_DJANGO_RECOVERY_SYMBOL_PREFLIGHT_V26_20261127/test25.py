import json, pathlib, subprocess, tempfile, unittest, collections, os
from decimal import Decimal
from contextlib import contextmanager
from unittest.mock import patch
import plan25 as p
import generate as g
class Dummy:
 def __init__(self):self.files={'django/a.py':1,'django/b.py':1,'django/c.py':1,'django/d/__init__.py':1,'django/huge.py':1,'tests/test_x.py':1,'django/outside.py':1}
 def admissible(self,path,scope):return p.pathsafe(path) and path in self.files and path not in scope and path!='django/huge.py'
 def blob(self,path):return ('# '+path+'\n').encode()
def qwen(issue,paths,pa):return {'model':'qwen/qwen3-coder','provider':{'order':['deepinfra/turbo'],'allow_fallbacks':False},'temperature':0,'max_tokens':16384,'usage':{'include':True},'messages':[{'role':'system','content':g.SYSTEM_PROMPT},{'role':'user','content':g.build_prompt(issue,[(x,pa.blob(x).decode()) for x in paths],[])}]}
class Tests(unittest.TestCase):
 def test_pins(self):
  for n,h in p.PINS.items():p.pin(p.H/n,h)
  self.assertEqual(p.report('V24_1_SAFE.zip')['parser_replays_verified'],60)
 def test_denom(self):
  r=p.report('V23_SAFE.zip');a=[x for x in r['tasks'] if x['arm']=='RMCSS'];self.assertEqual((len(a),sum(x['resolved'] for x in a),sum(x['need_file_count']>0 for x in a)),(20,7,7))
 def test_path(self):
  for x in ('../a','/a','C:/a','django/.git/config','tests/a.py','django/tests/a.py','django/test_a.py','django/a_tests.py','django/conftest.py','django//a'):
   self.assertFalse(p.pathsafe(x),x)
  self.assertTrue(p.pathsafe('django/core/a.py'))
 def test_static_order(self):
  a=p.choose(['django/a.py'],['django/a.py','django/huge.py','django/c.py','django/b.py'],[],[],Dummy());self.assertEqual(a['STATIC_BM25_EXPANSION'],'django/c.py');self.assertIsNone(a['GUIDED_RETRY'])
 def test_direct_outside_universe(self):
  a=p.choose(['django/a.py'],['django/b.py'],['django/outside.py'],[],Dummy());self.assertEqual(a['DIRECT_CAPPED_ADMIT'],'django/outside.py');self.assertEqual(a['EVIDENCE_IMPORT_FALLBACK'],a['DIRECT_CAPPED_ADMIT'])
 def test_new_import(self):
  blocks=[{'search':['import django.b'],'replace':['import django.b','from django.d import x']}];a=p.choose(['django/a.py'],['django/b.py'],[],blocks,Dummy());self.assertIsNone(a['DIRECT_CAPPED_ADMIT']);self.assertEqual(a['EVIDENCE_IMPORT_FALLBACK'],'django/d/__init__.py')
 def test_unchanged_import(self):self.assertEqual(p.import_candidates([{'search':['import django.b'],'replace':['import django.b']}],Dummy().files),[])
 def test_ambiguous_import(self):self.assertEqual(p.import_candidates([{'search':[],'replace':['import django.b']}],{'django/b.py':1,'django/b/__init__.py':1}),[])
 def test_needs_priority(self):
  a=p.choose(['django/a.py'],['django/b.py'],['../bad','django/huge.py','django/c.py'],[{'search':[],'replace':['import django.b']}],Dummy());self.assertEqual(a['DIRECT_CAPPED_ADMIT'],'django/c.py');self.assertEqual(a['EVIDENCE_IMPORT_FALLBACK'],'django/c.py')
 def test_no_evidence(self):
  a=p.choose(['django/a.py'],['django/a.py'],[],[],Dummy());self.assertTrue(all(x is None for x in a.values()))
 def test_feedback(self):
  t={'repair_status':'UNRESOLVED','patch_status':'PATCH_READY','grade':{'f2p_pass':0,'f2p_total':1,'p2p_pass':2,'p2p_total':2,'gold_path':'FORBIDDEN'}};s=p.feedback('issue','reply',t);self.assertIn('reply',s);self.assertNotIn('FORBIDDEN',s);self.assertNotIn('gold_path',s);self.assertNotIn('f2p_pass',s);self.assertNotIn('UNRESOLVED',s);self.assertIn('PATCH_READY',s)
 def test_seal_and_equivalence(self):
  with tempfile.TemporaryDirectory() as d:
   d=pathlib.Path(d);pa=Dummy();q=qwen('issue',['django/a.py'],pa);t={'repair_status':'NO_EDITS','patch_status':'NO_EDITS','request_sha256':'x'};r=p.seal_case(d,'django__django-1','QWEN',t,pa,'issue',['django/a.py'],['django/b.py'],q,'@@@ NEED_FILE: django/b.py | reason',[],['django/b.py']);self.assertEqual(len(r['policies']),4);self.assertEqual(sorted(map(len,r['identical_payload_groups'])),[1,3]);self.assertEqual(r['policies'][2]['request_sha256'],r['policies'][3]['request_sha256']);self.assertTrue(all(x['added_file_count']<=1 and x['added_bytes']<=p.CAP for x in r['policies']));self.assertEqual(p.hf(d/'django__django-1'/'QWEN'/'feedback_request.txt'),r['feedback_sha256'])
 def test_guard(self):self.assertGreater(p.guard(100,'CLAUDE'),p.guard(100,'QWEN'));self.assertGreater(p.guard(1000,'QWEN'),p.guard(100,'QWEN'))
 def test_socket_guard(self):
  with self.assertRaisesRegex(RuntimeError,'STOP_NETWORK_DISABLED'):p.block_net('socket.connect',())
 @contextmanager
 def isolated_fixture(self, d, *, crlf=False, override=True):
  # Reproduce Windows autocrlf independently of the machine's Git configuration.
  # All writes and configuration changes are restricted to a temporary fixture.
  repo=d/'repo';repo.mkdir();(repo/'django').mkdir();template=d/'empty_template';template.mkdir();hooks=d/'empty_hooks';hooks.mkdir();glob=d/'git_global';glob.write_bytes(b'[core]\n\tautocrlf = true\n')
  env={k:v for k,v in os.environ.items() if not k.upper().startswith('GIT_') and not any(x in k.upper() for x in ('API_KEY','TOKEN','SECRET','PASSWORD'))}
  env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=str(glob),GIT_TERMINAL_PROMPT='0',GIT_ALLOW_PROTOCOL='',GIT_NO_REPLACE_OBJECTS='1',GIT_NO_LAZY_FETCH='1')
  with patch.dict(os.environ,env,clear=True):
   def git(*args):return subprocess.check_output(['git','-C',str(repo),*args],stderr=subprocess.STDOUT).decode().strip()
   git('init','--template='+str(template));git('config','core.hooksPath',str(hooks));git('config','commit.gpgsign','false')
   if override:git('config','core.autocrlf','false')
   newline=b'\r\n' if crlf else b'\n'
   (repo/'django/a.py').write_bytes(b'value = 1'+newline);(repo/'django/b.py').write_bytes(b'value = 2'+newline);(repo/'django/huge.py').write_bytes(b'x'*(p.CAP+1));(repo/'django/binary.py').write_bytes(b'\x00abc')
   git('add','.');git('-c','user.name=Test','-c','user.email=test@example.invalid','commit','-m','parent');parent=git('rev-parse','HEAD');tree=git('rev-parse','HEAD^{tree}')
   yield repo,git,parent,tree
 def test_real_parent_and_dry(self):
  with tempfile.TemporaryDirectory() as d:
   d=pathlib.Path(d)
   with self.isolated_fixture(d) as (repo,git,parent,tree):
    pa=p.Parent(repo,parent,tree);self.assertTrue(pa.admissible('django/b.py',['django/a.py']));self.assertFalse(pa.admissible('django/huge.py',[]));self.assertFalse(pa.admissible('django/binary.py',[]));q=qwen('issue',['django/a.py'],pa);t={'repair_status':'NO_EDITS','patch_status':'NO_EDITS','request_sha256':'x'};r=p.seal_case(d,'django__django-1','QWEN',t,pa,'issue',['django/a.py'],['django/b.py'],q,'@@@ NEED_FILE: django/b.py | reason',[],['django/b.py']);base=d/'django__django-1'/'QWEN';slot=base/'DIRECT_CAPPED_ADMIT';cfg=d/'provider.json';cfg.write_text(json.dumps({'provider':q['provider'],'usage':q['usage']}));out=d/'dry';proc=subprocess.run([os.sys.executable,str(p.H/'generate.py'),'--repo',str(repo),'--request',str(base/'feedback_request.txt'),'--scope',str(slot/'scope.txt'),'--out',str(out),'--model',q['model'],'--max-output-tokens','16384','--max-prompt-chars','800000','--extra-body-json',str(cfg),'--dry-run'],capture_output=True,env=dict(os.environ));self.assertEqual(proc.returncode,0,proc.stderr);self.assertEqual((out/'request.json').read_bytes(),(slot/'request.json').read_bytes());self.assertEqual(git('status','--porcelain'),'')
 def test_crlf_reproduces_old_custody_failure(self):
  with tempfile.TemporaryDirectory() as d:
   with self.isolated_fixture(pathlib.Path(d),crlf=True,override=False) as (repo,git,parent,tree):
    self.assertEqual(git('status','--porcelain'),'');self.assertEqual(p.git(repo,'cat-file','blob','HEAD:django/a.py'),b'value = 1\n')
    with self.assertRaisesRegex(RuntimeError,'STOP_PARENT_CUSTODY_DIRTY'):p.Parent(repo,parent,tree)
 def test_dirty_parent_still_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   with self.isolated_fixture(pathlib.Path(d)) as (repo,git,parent,tree):
    (repo/'django/a.py').write_bytes(b'value = 123456\n')
    with self.assertRaisesRegex(RuntimeError,'STOP_PARENT_CUSTODY_DIRTY'):p.Parent(repo,parent,tree)
 def test_remote_parent_still_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   with self.isolated_fixture(pathlib.Path(d)) as (repo,git,parent,tree):
    git('remote','add','origin','https://example.invalid/repo.git')
    with self.assertRaisesRegex(RuntimeError,'STOP_PARENT_CUSTODY_REMOTE'):p.Parent(repo,parent,tree)
 def test_alternates_parent_still_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   with self.isolated_fixture(pathlib.Path(d)) as (repo,git,parent,tree):
    # Empty alternates file: valid Git status, but custody forbids its existence.
    a=repo/'.git'/'objects'/'info'/'alternates';a.parent.mkdir(exist_ok=True);a.write_bytes(b'')
    with self.assertRaisesRegex(RuntimeError,'STOP_PARENT_CUSTODY_ALTERNATES'):p.Parent(repo,parent,tree)
if __name__=='__main__':unittest.main(verbosity=2)
