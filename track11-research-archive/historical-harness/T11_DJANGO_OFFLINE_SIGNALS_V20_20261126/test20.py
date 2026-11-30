import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch,Mock
import offline20 as m
class Tests(unittest.TestCase):
 def test_valid_vector(self):
  k,v,n=m.checked_array({'unit_hashes':['a'],'vectors':[[3.,4.]]},2);self.assertEqual(k,['a']);self.assertEqual(n.tolist(),[5.])
 def test_zero(self):
  with self.assertRaisesRegex(RuntimeError,'ZERO_NORM'):m.checked_array({'unit_hashes':['a'],'vectors':[[0.,0.]]},2)
 def test_nan(self):
  with self.assertRaisesRegex(RuntimeError,'VECTOR_SHAPE'):m.checked_array({'unit_hashes':['a'],'vectors':[[float('nan'),1.]]},2)
 def test_duplicate(self):
  with self.assertRaisesRegex(RuntimeError,'VECTOR_SHAPE'):m.checked_array({'unit_hashes':['a','a'],'vectors':[[1.,1.],[1.,1.]]},2)
 def test_wrong_dim(self):
  with self.assertRaisesRegex(RuntimeError,'VECTOR_SHAPE'):m.checked_array({'unit_hashes':['a'],'vectors':[[1.]]},2)
 def test_history_leak(self):
  hist=Mock();hist._FORMAT='fmt';hist._parse_log.return_value={'future':object()}
  with patch.object(m.r,'git',side_effect=[b'false',b'',b'parent',b'log']):
   with self.assertRaisesRegex(RuntimeError,'ANCESTRY_INDEX_MISMATCH'):m.history(hist,Path('.'),'parent',['a.py'],1)
 def test_shallow(self):
  with patch.object(m.r,'git',return_value=b'true'):
   with self.assertRaisesRegex(RuntimeError,'HISTORY_REPO_CONTRACT'):m.history(Mock(),Path('.'),'parent',['a.py'],1)
 def test_history_counts(self):
  from types import SimpleNamespace
  class TH:pass
  hist=SimpleNamespace(_FORMAT='fmt',TaskHistory=TH,_parse_log=lambda _: {'p':SimpleNamespace(paths=['a.py','a.py','test.py']),'q':SimpleNamespace(paths=['test.py'])})
  with patch.object(m.r,'git',side_effect=[b'false',b'',b'p\nq',b'log']):
   th=m.history(hist,Path('.'),'p',['a.py','b.py'],2);self.assertEqual(th.history_change_count,{'a.py':1,'b.py':0});self.assertEqual(set(th.commits),{'p'})
 def test_no_net(self):
  with self.assertRaisesRegex(RuntimeError,'OFFLINE_NETWORK'):m.no_net()
 def test_pins(self):
  for n,h in m.fin.PINS.items():self.assertEqual(m.r.hf(m.H/n),h)
  self.assertEqual(m.r.hf(m.H/'V19_6_FINAL.zip'),m.FINAL);self.assertEqual(m.r.hf(m.H/'ROSTER.json'),m.r.RS)
 def test_sip_contract(self):
  from types import SimpleNamespace
  p=Mock();p.P1_MODEL=m.v6.MODEL;p.P1_PROVIDER_TAG=m.v6.ROUTE;p.P1_TEMPERATURE=0;p.P1_MAX_COMPLETION_TOKENS=16384;p.build_p1_candidate_map.return_value=SimpleNamespace(id_to_path={1:'a.py'});p.render_p1_sparse_prompt.return_value='prompt';p.p1_common_schema.return_value={'type':'object'}
  req,mp=m.sip(p,{'instance_id':'test','base_commit':'parent'},['a.py'],[{'path':'a.py'}],'issue');self.assertEqual(mp,{1:'a.py'});self.assertEqual(req['provider'],{'order':[m.v6.ROUTE],'allow_fallbacks':False,'require_parameters':True});self.assertEqual(p.P1CaseBundle.call_args.kwargs['graph_edges'],());self.assertEqual(p.P1CaseBundle.call_args.kwargs['target_commit'],'')
if __name__=='__main__':unittest.main(verbosity=2)
