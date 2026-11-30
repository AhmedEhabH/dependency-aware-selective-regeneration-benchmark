import contextlib,hashlib,io,json,pathlib,tempfile,unittest,zipfile
from unittest.mock import patch
import prep29 as p
class Tests(unittest.TestCase):
 def test_pins(self):
  v,q,r,b=p.pins();self.assertEqual(v['flagged_count'],2);self.assertEqual(len(q['provisional_queue']),20)
 def test_fixed_roster(self):
  v,q,r,b=p.pins();x=p.proposed(r,q);self.assertEqual(len(x['tasks']),18);self.assertEqual(x['original_queue'],q['provisional_queue']);self.assertEqual(x['tasks'],[t for t in q['provisional_queue'] if t['instance_id'] not in p.WITHHOLD]);self.assertEqual(x['status'],'PREPARATION_ONLY_NOT_ASSIGNED')
 def test_public_input_pin(self):
  with tempfile.TemporaryDirectory() as t:
   root=pathlib.Path(t);d=root/'a';d.mkdir();data=b'issue\n';(d/'request.txt').write_bytes(data);row={'instance_id':'a','issue_sha256':hashlib.sha256(data).hexdigest()};p.verify_public(root,[row]);(d/'request.txt').write_bytes(b'drift');self.assertRaises(RuntimeError,p.verify_public,root,[row])
 def test_public_no_extra_artifacts(self):
  with tempfile.TemporaryDirectory() as t:
   root=pathlib.Path(t);d=root/'a';d.mkdir();(d/'request.txt').write_bytes(b'a');(d/'gold.diff').write_bytes(b'');self.assertRaises(RuntimeError,p.verify_public,root,[{'instance_id':'a','issue_sha256':hashlib.sha256(b'a').hexdigest()}])
 def test_checked_run(self):
  self.assertEqual(p.checked_run({'run':'123456abcdef'}),'123456abcdef');self.assertRaises(RuntimeError,p.checked_run,{'run':'../../other'})
 def test_local_evidence_and_drift(self):
  v,q,r,b=p.pins()
  with tempfile.TemporaryDirectory() as t:
   wp=pathlib.Path(t);d=wp/'audit_results'/'T11_DJANGO_FRESH_COHORT_REVIEW_V28_20261127'/'d9bd81a88ea5';d.mkdir(parents=True)
   with zipfile.ZipFile(p.H/'V28_SAFE.zip') as z:(d/'REPORT.json').write_bytes(z.read('REPORT.json'))
   ev={'matches':[{'ids':[i],'kind':'PATH_NAME','location':'some/path'} for i in p.WITHHOLD],'flagged_ids':sorted(p.WITHHOLD),'queue_sha256':p.Q,'gaps':[{}]*v['gap_count']};p.put(d/'PRIVATE_FOCUSED_EVIDENCE.json',ev);p.put(d/'OWNER_REVIEW_TEMPLATE.json',{});p.put(d/'QUEUE_COPY_NOT_ASSIGNED.json',{'candidates':q['provisional_queue']})
   with patch.multiple(p,E=p.sha(d/'PRIVATE_FOCUSED_EVIDENCE.json'),O=p.sha(d/'OWNER_REVIEW_TEMPLATE.json'),Q=p.sha(d/'QUEUE_COPY_NOT_ASSIGNED.json')):
    # Evidence stores the historical queue hash; emulate its sealed equivalent for the fixture.
    ev['queue_sha256']=p.Q;(d/'PRIVATE_FOCUSED_EVIDENCE.json').unlink();p.put(d/'PRIVATE_FOCUSED_EVIDENCE.json',ev)
    with patch.object(p,'E',p.sha(d/'PRIVATE_FOCUSED_EVIDENCE.json')):
     with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(p.review(wp,v,q)['matches'],2)
     (d/'OWNER_REVIEW_TEMPLATE.json').write_bytes(b'changed');self.assertRaises(RuntimeError,p.review,wp,v,q)
 def test_real_local_parent(self):
  with tempfile.TemporaryDirectory() as t:
   wp=pathlib.Path(t);old=wp/'audit_results'/'T11_DJ13658_PARENT_HISTORY_V2_20261124'/'parent_history.git';old.mkdir(parents=True);p.b.git(old,'init','-q');p.b.git(old,'config','core.autocrlf','false');(old/'a.py').write_bytes(b'print(1)\n');p.b.git(old,'add','.');p.b.git(old,'-c','user.name=test','-c','user.email=test@example.invalid','commit','-qm','parent');base=p.b.gout(old,'rev-parse','HEAD');d=wp/'new';d.mkdir();result=p.prepare_parent(wp,d,base);self.assertEqual(result['source'],'LOCAL_PARENT_ANCESTRY');self.assertEqual(p.b.parent(wp,d,base),result);(d/'repo'/'a.py').write_bytes(b'dirty\n');self.assertRaises(RuntimeError,p.b.parent,wp,d,base)
 def test_acquire_explicit_bridge_and_no_key(self):
  with tempfile.TemporaryDirectory() as t:
   root=pathlib.Path(t)
   with patch.object(p.b,'cmd') as c:p.acquire(root,root/'roster','public29.py',root/'out');args=c.call_args.args[0];self.assertIn('bridge',args);self.assertIn('--pull',args);self.assertIn('never',args);self.assertNotIn('OPENROUTER_API_KEY',args)
if __name__=='__main__':unittest.main(verbosity=2)
