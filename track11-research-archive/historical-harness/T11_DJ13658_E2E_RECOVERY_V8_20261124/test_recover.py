import unittest, tempfile
from pathlib import Path
from recover import receipt_identity,scan,TASK,IMAGE
class Tests(unittest.TestCase):
 def test_task_row(self):
  self.assertEqual(receipt_identity([{'instance_id':TASK,'id':'sha256:'+'a'*64},{'instance_id':'other','id':'sha256:'+'b'*64}]),(['sha256:'+'a'*64],[]))
 def test_task_map(self):
  self.assertEqual(receipt_identity({TASK:{'repo_digest':IMAGE.removesuffix(':latest')+'@sha256:'+'c'*64}}),([],[IMAGE.removesuffix(':latest')+'@sha256:'+'c'*64]))
 def test_ambiguous(self):
  self.assertEqual(len(receipt_identity({TASK:{'id':'sha256:'+'a'*64,'other':'sha256:'+'b'*64}})[0]),2)
 def test_scope(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d); lane=root/'swe_lane_work';lane.mkdir();(lane/'run.py').write_text('swebench C-BM25 openrouter');(lane/'tasks').mkdir();(lane/'tasks'/'bad.py').write_text('swebench C-GOLD openrouter'); r=scan(root);self.assertEqual([x['path'] for x in r['source_candidates']],[str(Path('swe_lane_work')/'run.py')])
if __name__=='__main__':unittest.main(verbosity=2)
