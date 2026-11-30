import unittest,tempfile,os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import recover_v5 as v
import consolidated as c
import batch02 as b
class Tests(unittest.TestCase):
 def test_prior_receipt(self):
  s=c.load(v.HERE/'V4_HANDOFF_SUMMARY.json');self.assertEqual(s['accepted_code_units'],8693);self.assertEqual(s['blocked'],[{'id':v.OLD,'reason':'PRIOR_V4_429_NO_REPLAY'}]);self.assertEqual(len(c.load(v.HERE/'V4_EVIDENCE_PINS.json')),60)
 def test_diag_no_raw_message(self):
  try:raise ModuleNotFoundError('private secret here',name='pydantic')
  except Exception as e:d=v.diag(e)
  self.assertEqual(d['missing_module'],'pydantic');self.assertNotIn('private secret',str(d));self.assertEqual(d['error_type'],'ModuleNotFoundError')
 def test_locks_cleanup(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'a';q=Path(d)/'b'
   with self.assertRaises(ValueError):
    with v.locks(p,q):
     self.assertTrue((p/'SESSION.lock').exists());raise ValueError()
   self.assertFalse((p/'SESSION.lock').exists());self.assertFalse((q/'SESSION.lock').exists())
 def test_locks_no_remove_foreign(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'a';q=Path(d)/'b';q.mkdir();(q/'SESSION.lock').write_text('other')
   with self.assertRaises(FileExistsError):
    with v.locks(p,q):pass
   self.assertFalse((p/'SESSION.lock').exists());self.assertEqual((q/'SESSION.lock').read_text(),'other')
 def fake(self,d,recovered=False,blocked=False):
  p=Path(d);g=c.Group(v.NEW,'CODE',(v.KEY,),132)
  return ({v.KEY:'x'},'query',[],p/'old',p/'v4',p/'v5',[],g,6842,recovered,blocked)
 def test_one_post_and_authorization(self):
  with tempfile.TemporaryDirectory() as d,patch.object(v,'classify',return_value=self.fake(d)),patch.object(v.f,'post_group') as post,patch.dict(os.environ,{'OPENROUTER_API_KEY':'synthetic'}):
   with self.assertRaises(RuntimeError):v.paid(SimpleNamespace(authorized='wrong'))
   post.assert_not_called();v.paid(SimpleNamespace(authorized=v.AUTH));self.assertEqual(post.call_count,1);self.assertEqual(post.call_args.args[0].id,v.NEW)
 def test_no_repeat_or_unknown(self):
  with tempfile.TemporaryDirectory() as d,patch.object(v.f,'post_group') as post,patch.dict(os.environ,{'OPENROUTER_API_KEY':'synthetic'}):
   for recovered,blocked in [(True,False),(False,True)]:
    with patch.object(v,'classify',return_value=self.fake(d,recovered,blocked)):
     with self.assertRaises(RuntimeError):v.paid(SimpleNamespace(authorized=v.AUTH))
   post.assert_not_called()
 def test_offline_key_guard(self):
  with patch.dict(os.environ,{'OPENROUTER_API_KEY':'synthetic'}),patch.object(v,'classify') as classify:
   with self.assertRaises(RuntimeError):v.offline(None)
   classify.assert_not_called()
if __name__=='__main__':unittest.main(verbosity=2)
