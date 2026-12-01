import unittest,tempfile,zipfile
from pathlib import Path
import audit49 as a
class Tests(unittest.TestCase):
 def test_pool(self):self.assertEqual(len(a.pool()),197)
 def test_order_and_duplicate(self):
  rows=[{'instance_id':str(i),'issue_sha256':str(i//2),'base_commit':str(i)} for i in range(6)]
  q,d,n=a.queue(rows,{'0'},2);self.assertEqual([x['instance_id'] for x in q],['1','2']);self.assertEqual(d,['3','5']);self.assertEqual(n,3)
 def test_metadata(self):
  self.assertTrue(a.metadata('DISPATCH_PLAN.json'));self.assertFalse(a.metadata('Pasted text.txt'));self.assertFalse(a.metadata('raw_response.json'));self.assertFalse(a.metadata('gold_report.json'));self.assertFalse(a.metadata('request_plan.json'))
 def test_scan(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);(p/'track1').mkdir();(p/'track1'/'PLAN.json').write_text('django__django-123');(p/'track1'/'raw_response.json').write_text('django-999');(p/'track2').mkdir();(p/'track2'/'REPORT.json').write_text('django_1776_django-456',encoding='utf-16');
   with zipfile.ZipFile(p/'track2'/'archive.zip','w') as z:z.writestr('nested.zip',b'not opened');z.writestr('task_index.json','django-789')
   ids={'django__django-'+str(i) for i in (123,456,789,999)};s=a.b.Review(p,ids).run();found={x for m in s.matches for x in m['ids']};self.assertEqual(found,ids-{'django__django-999'});self.assertTrue(any(x['reason']=='nested_archive_not_opened' for x in s.gaps))
 def test_download_scope(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);(p/'T11_test_report.json').write_text('django-123');(p/'personal_report.json').write_text('django-456');s=a.scan_downloads(p,{'django__django-123','django__django-456'});self.assertEqual({i for m in s.matches for i in m['ids']},{'django__django-123'})
if __name__=='__main__':unittest.main(verbosity=2)
