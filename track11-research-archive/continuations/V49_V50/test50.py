import unittest,sys,tempfile,zipfile,os,json
from pathlib import Path
import prep50 as p
class Tests(unittest.TestCase):
 def test_source(self):
  s,raw=p.source(p.H.parent/'V49_SAFE.zip');self.assertEqual(s['provisional_queue_count'],20)
 def test_tamper(self):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'bad.zip';f.write_bytes((p.H.parent/'V49_SAFE.zip').read_bytes()+b'x')
   with self.assertRaisesRegex(RuntimeError,'STOP_PIN'):p.source(f)
 def test_queue(self):
  k=Path(os.environ['V49_TEST_KIT']);p.verify_manifest(k,p.DEPS[p.V49]);sys.path.insert(0,str(k));import audit49 as a
  s,_=p.source(p.H.parent/'V49_SAFE.zip');rows=a.pool();self.assertEqual(len(p.validate_queue(s,rows,a.queue)),20)
  s['provisional_queue']=s['provisional_queue'][::-1]
  with self.assertRaisesRegex(RuntimeError,'STOP_QUEUE_DRIFT'):p.validate_queue(s,rows,a.queue)
 def test_no_assignment(self):
  s,_=p.source(p.H.parent/'V49_SAFE.zip');self.assertFalse(s['dispatch_authorized']);self.assertEqual(s['assigned_new_tasks'],0)
if __name__=='__main__':unittest.main(verbosity=2)
