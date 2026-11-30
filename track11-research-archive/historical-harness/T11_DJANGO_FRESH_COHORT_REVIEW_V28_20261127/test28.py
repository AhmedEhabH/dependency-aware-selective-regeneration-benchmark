import json,tempfile,unittest,zipfile,pathlib
import review28 as r
P=pathlib.Path
class Tests(unittest.TestCase):
 def test_pins(self):
  p=r.pins();self.assertEqual(len(p['provisional_queue']),20);self.assertEqual(p['provisional_queue'][0]['instance_id'],'django__django-16263')
 def test_alias(self):
  ids={'django__django-1','django__django-2','django__django-3'}
  self.assertEqual(r.ids_in(b'django__django-1 django-2 django_1776_django-3 django-12 xdjango-1',ids),ids)
 def test_catalog_and_utf16(self):
  with tempfile.TemporaryDirectory() as t:
   p=P(t);z=zipfile.ZipFile(r.HERE/'V27_SAFE.zip');(p/'REPORT.json').write_bytes(z.read('REPORT.json'));z.close();(p/'audit.txt').write_bytes('django-16263'.encode('utf-16'));s=r.Review(p,{'django__django-16263'}).run();self.assertEqual(len(s.matches),1);self.assertEqual(s.matches[0]['kind'],'METADATA_MENTION_UTF16')
 def test_partition_clip(self):
  with tempfile.TemporaryDirectory() as t:
   p=P(t);(p/'a').mkdir();(p/'b').mkdir();(p/'a'/'1').touch();(p/'a'/'2').touch();(p/'b'/'receipt.json').write_bytes(b'django-1');s=r.Review(p,{'django__django-1'},max_entries=2).run();self.assertTrue(s.partitions[1]['entry_clipped']);self.assertFalse(s.partitions[2]['entry_clipped']);self.assertTrue(s.matches)
 def test_archive_and_gaps(self):
  with tempfile.TemporaryDirectory() as t:
   p=P(t);(p/'a.7z').touch();(p/'.git').mkdir();(p/'.git'/'receipt.json').write_bytes(b'django-3');(p/'raw_response.json').write_bytes(b'django-3')
   with zipfile.ZipFile(p/'a.zip','w') as z:z.writestr('django-1/receipt.json','django-2');z.writestr('nested.zip',b'x');z.writestr('raw_response.json','django-3')
   s=r.Review(p,{'django__django-1','django__django-2','django__django-3'}).run();self.assertEqual({i for x in s.matches for i in x['ids']},{'django__django-1','django__django-2'});self.assertEqual({x['reason'] for x in s.gaps},{'unsupported_archive','vendor_or_git_directory_excluded','nested_archive_not_opened'})
 def test_byte_budget(self):
  with tempfile.TemporaryDirectory() as t:
   p=P(t);(p/'receipt.json').write_bytes(b'django-1');s=r.Review(p,{'django__django-1'},max_total=1).run();self.assertFalse(s.matches);self.assertEqual(s.gaps[0]['reason'],'metadata_budget_skipped')
 def test_exclusion_exact(self):
  with tempfile.TemporaryDirectory() as t:
   p=P(t);(p/'out').mkdir();(p/'out'/'receipt.json').write_bytes(b'django-1');(p/'out2').mkdir();(p/'out2'/'receipt.json').write_bytes(b'django-2');s=r.Review(p,{'django__django-1','django__django-2'},exclude=[p/'out']).run();self.assertEqual({i for m in s.matches for i in m['ids']},{'django__django-2'})
 def test_local_pin_drift(self):
  with tempfile.TemporaryDirectory() as t:
   p=P(t)/'audit_results'/r.a.NAME/'5436e3328aef';p.mkdir(parents=True);(p/'REPORT.json').write_bytes(b'{}');self.assertRaisesRegex(RuntimeError,'STOP_LOCAL_REPORT',r.local_pins,P(t),r.pins())
 def test_no_network(self):self.assertRaisesRegex(RuntimeError,'STOP_NETWORK_FORBIDDEN',r.deny)
 def test_no_sensitive_named_metadata(self):
  for n in ['raw_response.json','test_patch.txt','gold_manifest.json','predictions.json','request_manifest.json','hidden_report.json','api_key_receipt.json']:self.assertFalse(r.metadata(n),n)
if __name__=='__main__':unittest.main(verbosity=2)
