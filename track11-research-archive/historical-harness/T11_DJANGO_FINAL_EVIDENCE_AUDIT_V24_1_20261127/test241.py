import unittest, tempfile, subprocess, sys, json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import audit24 as a
import regrade_batch as g
class Tests(unittest.TestCase):
 def test_previous_pin(self):self.assertEqual(a.previous_checkpoint(Path('wp')).name,'django__django-11740')
 def test_normal_marker_order(self):self.assertTrue(g.markers('\n'.join(g.ORDER))['v24_strict_order_pass'])
 def test_reordered_markers_preserve_original_gate(self):
  m=g.markers('\n'.join(reversed(g.ORDER)));self.assertTrue(m['original_gate']);self.assertFalse(m['v24_strict_order_pass'])
 def test_missing_original_marker_fails(self):self.assertFalse(g.markers('\n'.join(g.ORDER[1:]))['original_gate'])
 def test_forbidden_marker_fails(self):self.assertFalse(g.markers('\n'.join(g.ORDER)+g.FORBIDDEN[0])['original_gate'])
 def test_grade_node_identity(self):
  spec=SimpleNamespace(instance_id='a',FAIL_TO_PASS=['x'],PASS_TO_PASS=['y'])
  def f(*a,**k):return {'a':{'resolved':True,'tests_status':{'FAIL_TO_PASS':{'success':['x'],'failure':[]},'PASS_TO_PASS':{'success':['y'],'failure':[]}}}}
  self.assertTrue(g.grade(spec,Path('x'),f,'REPAIR')['resolved'])
  spec.PASS_TO_PASS=['z']
  with self.assertRaises(g.GradeError):g.grade(spec,Path('x'),f,'REPAIR')
 def test_process_diagnostics_private(self):
  with tempfile.TemporaryDirectory() as d:
   r={};a.save_process(Path(d),'REGRADE_BATCH',SimpleNamespace(returncode=1,stdout=b'private stdout',stderr=b'private stderr'),r);self.assertEqual(r['last_command']['exit'],1);self.assertNotIn('private',json.dumps(r));self.assertEqual((Path(d)/'REGRADE_BATCH.stderr').read_bytes(),b'private stderr')
if __name__=='__main__':unittest.main(verbosity=2)
