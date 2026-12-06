import unittest,json,csv,sys
from pathlib import Path
import analyze67 as a
P=Path(__file__).parent
class Tests(unittest.TestCase):
 def setUp(self): self.d=json.loads((P/'ANALYSIS.json').read_text())
 def test_outcomes(self): self.assertEqual(sum(x['resolved'] for x in self.d['summary'].values()),43)
 def test_tokens(self): self.assertEqual(sum(v['tokens'] for v in self.d['boundary_totals']['repair_only'].values()),4314069)
 def test_cost(self): self.assertAlmostEqual(sum(v['cost'] for v in self.d['boundary_totals']['repair_only'].values()),1.51059501,places=8)
 def test_pairs(self): self.assertEqual(len(self.d['comparisons']),80);self.assertEqual(sum(x['core_four'] for x in self.d['comparisons']),48)
 def test_overlap(self):
  x=next(x for x in self.d['comparisons'] if x['metric']=='resolved' and x['policy']=='ADAPTIVE_COMPACT' and x['reference']=='NATIVE_LIKE');self.assertEqual((x['both_success'],x['positive_differences'],x['negative_differences'],x['both_fail']),(8,1,1,9))
 def test_front(self):
  x=next(x for x in self.d['pareto'] if x['cohort']=='all_five' and x['boundary']=='repair_only' and len(x['objectives'])==4);self.assertEqual(set(x['frontier']),{'HARD_COMPACT','ADAPTIVE_COMPACT'})
 def test_holm(self): self.assertTrue(all(x['holm_p']>=x['p'] for x in self.d['comparisons']))
 def test_boundaries(self): self.assertAlmostEqual(self.d['boundary_totals']['partial_shared_selection_repair']['NATIVE_LIKE']['tokens']-self.d['boundary_totals']['repair_only']['NATIVE_LIKE']['tokens'],252418)
 def test_per_resolved(self): self.assertAlmostEqual(self.d['summary']['NATIVE_LIKE']['per_resolved']['total_tokens'],1041564/9)
 def test_ni(self): self.assertTrue(all(x['formal_NI']=='NOT_ESTABLISHED' for x in self.d['correctness_constraints']))
 def test_sample(self): self.assertEqual([x['approx_n'] for x in self.d['sample_size_scenarios'] if x['discordance']==2/19 and x['margin_pp']==5],[331,443])
 def test_coverage(self): self.assertEqual(self.d['coverage']['selector_aggregate']['RMCSS']['all_reference']['hit_incidences'],16)
 def test_privacy(self):
  s=(P/'ANALYSIS.json').read_text();self.assertNotIn('instance_id',s);self.assertNotIn('response_id',s);self.assertNotIn('django__django-',s);self.assertNotIn('D:\\\\WP2',s)
 def test_signp(self): self.assertEqual(a.signp(1,1),1);self.assertAlmostEqual(a.signp(19,0),2/2**19)
if __name__=='__main__':unittest.main(verbosity=2)
