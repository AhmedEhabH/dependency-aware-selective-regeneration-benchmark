import unittest,tempfile,zipfile,pathlib,json
import admit27 as a
class Tests(unittest.TestCase):
 def test_pins_and_universe(self):
  r,_=a.pinned();u,d=a.universe(r);self.assertEqual(len(u),217);self.assertFalse(set(x['instance_id'] for x in u)&{x['instance_id'] for x in r['tasks']});self.assertTrue(all(x['instance_id'] not in r['excluded_ids'] for x in u))
 def test_roster_drift(self):
  r,_=a.pinned();r['eligible'][0],r['eligible'][1]=r['eligible'][1],r['eligible'][0];self.assertRaises(RuntimeError,a.universe,r)
 def test_queue(self):
  r,_=a.pinned();u,d=a.universe(r);blocked={u[0]['instance_id'],u[1]['instance_id']};q,avail=a.queue(u,[u[0]['instance_id']],{u[1]['instance_id']});self.assertEqual(len(q),20);self.assertFalse(blocked&{x['instance_id'] for x in q});self.assertEqual(q,avail[:20])
 def test_no_match_not_admission(self):
  r,_=a.pinned();u,d=a.universe(r);q,_=a.queue(u,[],{x['instance_id'] for x in u});self.assertEqual(q,[])
 def test_records(self):
  with tempfile.TemporaryDirectory() as t:
   p=pathlib.Path(t);(p/'REPORT.json').write_text('{"id":"django__django-1"}');(p/'raw_response.json').write_text('django__django-2');(p/'test_patch.txt').write_text('django__django-2');(p/'django__django-3').mkdir();(p/'django__django-3'/'raw.txt').write_text('')
   s=a.Scan(p,{'django__django-1','django__django-2','django__django-3'}).run();self.assertEqual(s.flagged,{'django__django-1','django__django-3'});self.assertEqual(s.count['records_read'],1)
 def test_exact_catalog(self):
  with tempfile.TemporaryDirectory() as t:
   p=pathlib.Path(t);r,prior=a.pinned();(p/'ROSTER.json').write_bytes(prior['roster_bytes']);ids={r['eligible'][10]['instance_id']};s=a.Scan(p,ids).run();self.assertFalse(s.flagged);self.assertEqual(s.count['known_catalog_copies_ignored'],1)
   (p/'ROSTER.json').write_bytes(prior['roster_bytes']+b' ');self.assertEqual(a.Scan(p,ids).run().flagged,ids)
 def test_zip(self):
  with tempfile.TemporaryDirectory() as t:
   p=pathlib.Path(t)
   with zipfile.ZipFile(p/'a.zip','w') as z:z.writestr('REPORT.json','django__django-1');z.writestr('case/django__django-2/raw.json','');z.writestr('nested.zip',b'not read');z.writestr('raw_response.json','django__django-3')
   s=a.Scan(p,{'django__django-1','django__django-2','django__django-3'}).run();self.assertEqual(s.flagged,{'django__django-1','django__django-2'});self.assertEqual(s.count['nested_archive_not_opened'],1);self.assertEqual(len(list(p.iterdir())),1)
 def test_clip(self):
  with tempfile.TemporaryDirectory() as t:
   p=pathlib.Path(t);(p/'REPORT.json').write_text('django__django-1');s=a.Scan(p,{'django__django-1'},max_entries=0).run();self.assertTrue(s.clipped);self.assertFalse(s.flagged)
 def test_byte_cap(self):
  with tempfile.TemporaryDirectory() as t:
   p=pathlib.Path(t);(p/'REPORT.json').write_text('django__django-1');s=a.Scan(p,{'django__django-1'},max_total=1).run();self.assertTrue(s.clipped);self.assertEqual(s.count['records_read'],0)
 def test_id_boundary(self):self.assertEqual(a.hits(b'django__django-12 django__django-1 xdjango__django-2',{'django__django-1','django__django-2'}),{'django__django-1'})
 def test_output_not_rescanned(self):
  with tempfile.TemporaryDirectory() as t:
   p=pathlib.Path(t);d=p/a.NAME;d.mkdir();(d/'REPORT.json').write_text('django__django-1');self.assertFalse(a.Scan(p,{'django__django-1'}).run().flagged)
if __name__=='__main__':unittest.main(verbosity=2)
