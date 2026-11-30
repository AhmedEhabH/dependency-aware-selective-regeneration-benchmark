import unittest,tempfile,json,zipfile,subprocess,sys,os
from pathlib import Path
from unittest.mock import patch
import plan26 as s
import plan25 as p
import test25 as t
class SymbolTests(unittest.TestCase):
 def test_pinned_result(self):
  p.pin(s.H/'V25_1_SAFE.zip',s.V25_SHA)
  with zipfile.ZipFile(s.H/'V25_1_SAFE.zip') as z:r=json.loads(z.read('REPORT.json'))
  self.assertEqual(p.sha(p.encode({k:v for k,v in r.items() if k not in ('recovery_plan_sha256','wall_seconds')})),s.PLAN_SHA)
  self.assertEqual((len(r['cases']),r['unique_case_payloads'],r['evidence_vs_direct_distinct_cases']),(13,31,0))
 def test_delta(self):
  self.assertEqual(s.delta_terms([{'search':['OldName()'],'replace':['OldName(); NewName(); IssueName()']}],'IssueName'),{'NewName'})
 def test_no_delta(self):self.assertEqual(s.delta_terms([],'hello'),set())
 def test_definitions(self):
  self.assertEqual(s.definitions(b'class Alpha:\n def method(self): pass\nasync def other(): pass\n'),{'Alpha','method','other'})
  self.assertIsNone(s.definitions(b'not valid python !!!'));self.assertIsNone(s.definitions(b'\xff'))
 def test_issue_and_delta(self):
  ix={'django/a.py':{'Alpha'},'django/b.py':{'Beta','NewName'},'django/c.py':{'Alpha','Beta'}}
  a,b,d=s.choose(ix,'Alpha Beta',[{'search':[],'replace':['NewName()']}],[])
  self.assertEqual(a[0][1],'django/c.py');self.assertEqual(b[0][1],'django/b.py');self.assertEqual(d,{'NewName'})
 def test_scope_exclusion_and_tie(self):
  ix={'django/b.py':{'Alpha'},'django/a.py':{'Alpha'}};self.assertEqual(s.rank(ix,{'Alpha'},[])[0][1],'django/a.py');self.assertEqual(s.rank(ix,{'Alpha'},['django/a.py'])[0][1],'django/b.py');self.assertFalse(s.rank(ix,{'Unseen'},[]))
 def test_real_batch_and_source_custody(self):
  with tempfile.TemporaryDirectory() as d:
   with t.Tests().isolated_fixture(Path(d)) as (repo,git,head,tree):
    (repo/'django/b.py').write_bytes(b'class Alpha:\n    pass\n');git('add','.');git('-c','user.name=Test','-c','user.email=test@example.invalid','commit','-m','symbol fixture');head=git('rev-parse','HEAD');tree=git('rev-parse','HEAD^{tree}');pa=p.Parent(repo,head,tree);idx,bad,n=s.make_index(pa);self.assertEqual((n,bad,len(idx)),(3,1,2));self.assertEqual(idx['django/b.py'],{'Alpha'});self.assertEqual(git('status','--porcelain'),'')
 def test_corrupt_batch(self):
  oid='a'*40
  with patch('plan26.subprocess.run',return_value=subprocess.CompletedProcess([],0,f'{oid} blob 1\nx\n'.encode(),b'')):
   with self.assertRaisesRegex(RuntimeError,'STOP_BATCH_OBJECT_DRIFT'):list(s.read_batch(Path('.'),[('django/x.py',oid,1)]))
 def test_seal_direct_identity(self):
  with tempfile.TemporaryDirectory() as d:
   d=Path(d);pa=t.Dummy();rm=['django/a.py'];q=t.qwen('issue',rm,pa);r=p.seal_case(d,'django__django-1','QWEN',{'repair_status':'NO_EDITS','patch_status':'NO_EDITS','request_sha256':'x'},pa,'issue',rm,['django/b.py'],q,'@@@ NEED_FILE: django/b.py | reason',[],['django/b.py']);base=d/'django__django-1'/'QWEN';txt=(base/'feedback_request.txt').read_text();old=r['policies'][2];scope,body=s.validate_slot(base,old,pa,rm,'QWEN',txt);new=s.seal(d/'new','NEW','QWEN',pa,rm,body,txt,scope[-1],'EXPLICIT_REQUEST');self.assertEqual(new['request_sha256'],old['request_sha256']);self.assertEqual(new['scope_sha256'],old['scope_sha256'])
if __name__=='__main__':unittest.main(verbosity=2)
