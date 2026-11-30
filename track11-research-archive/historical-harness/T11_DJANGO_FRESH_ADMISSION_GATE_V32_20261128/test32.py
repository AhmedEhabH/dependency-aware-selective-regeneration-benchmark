import copy,tempfile,unittest
from pathlib import Path
import gate32 as g
class Tests(unittest.TestCase):
    def test_real_receipts(self):
        a,_=g.receipt(29);b,_=g.receipt(30);c,_=g.receipt(31);self.assertEqual(b['source_v29_sha256'],g.PINS[29]);self.assertEqual(c['source_v30_sha256'],g.PINS[30]);self.assertEqual(c['unique_missing_code_units'],1708);self.assertEqual([x['instance_id'] for x in c['tasks']],g.IDS)
    def fixture(self):
        t={'review_request_sha256':'x','prep_roster_sha256':'y','tasks':[{'instance_id':'a','evaluator_only_path':'e','controls_path':'c','evaluator_hashes':{'row.json':'z'},'control_checkpoint_sha256':'h','f2p_total':1,'p2p_total':0}]};r=copy.deepcopy(t);r.update(reviewer_identity='Synthetic reviewer fixture',reviewed_utc='2026-11-28T00:00:00Z',independence_declaration=g.DECL);r['tasks'][0].update(decision='PASS',rationale='Synthetic fixture only',issue_test_relevance='PASS',parent_failure_relevant='PASS',reference_correction_relevant='PASS',preservation_coverage='ABSENT');return t,r
    def test_valid_review(self):
        t,r=self.fixture();self.assertEqual(g.validate_review(r,t)['a']['decision'],'PASS')
    def test_missing_independence(self):
        t,r=self.fixture();r['independence_declaration']=None
        with self.assertRaisesRegex(RuntimeError,'REVIEWER_ATTESTATION'):g.validate_review(r,t)
    def test_zero_p2p(self):
        t,r=self.fixture();r['tasks'][0]['preservation_coverage']='ADEQUATE'
        with self.assertRaisesRegex(RuntimeError,'PRESERVATION_COVERAGE'):g.validate_review(r,t)
    def test_drift(self):
        t,r=self.fixture();r['tasks'][0]['control_checkpoint_sha256']='wrong'
        with self.assertRaisesRegex(RuntimeError,'REVIEW_EVIDENCE_DRIFT'):g.validate_review(r,t)
    def test_contradictory_pass(self):
        t,r=self.fixture();r['tasks'][0]['parent_failure_relevant']='FAIL'
        with self.assertRaisesRegex(RuntimeError,'REVIEW_PASS_CONTRADICTION'):g.validate_review(r,t)
    def test_nonpass(self):
        t,r=self.fixture();r['tasks'][0]['decision']='BLOCKED';r['tasks'][0]['issue_test_relevance']='BLOCKED';self.assertEqual(g.validate_review(r,t)['a']['decision'],'BLOCKED')
    def test_request_seal_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'requests').mkdir();text='code';key=g.sha(text.encode());maps={i:{'files':{'a.py':{'units':[key]}},'query':{'sha256':g.sha(i.encode()),'bytes':len(i)}} for i in g.IDS};queries={i:m['query'] for i,m in maps.items()};p={'status':'PLANNING_ONLY_NOT_AUTHORIZED','model':'qwen/qwen3-embedding-8b','provider':'DeepInfra','dimension':4096,'allow_fallbacks':False,'maps':maps,'query_requests':queries,'cached_unit_sources':{},'missing_unit_utf8_lengths':{key:4},'code_batch_keys':[[key]],'prep_roster_sha256':'r'};g.put(root/'PRIVATE_PLAN.json',p);specs=[]
            for id,kind,k,txt in [('C0001','CODE',key,text)]+[(f'Q{j:02d}','QUERY',i,i) for j,i in enumerate(g.IDS,1)]:
                b=g.canonical({'model':p['model'],'provider':{'order':['DeepInfra'],'allow_fallbacks':False},'encoding_format':'float','input':[txt]});(root/'requests'/(id+'.json')).write_bytes(b);specs.append({'id':id,'kind':kind,'keys':[k],'local_tokens':1,'bytes':len(b),'request_sha256':g.sha(b)})
            s={'status':'SEALED_NOT_AUTHORIZED','dispatch_authorized':False,'independent_test_review':'PENDING','prep_roster_sha256':'r','plan_sha256':g.hf(root/'PRIVATE_PLAN.json'),'source_v30_sha256':g.PINS[30],'model':p['model'],'provider':'DeepInfra','no_fallback':True,'requests':specs,'code_calls':1,'query_calls':18,'local_code_tokens':1,'local_query_tokens':18};g.put(root/'SEALED_PLAN.json',s);r={k:s[k] for k in ('prep_roster_sha256','code_calls','query_calls','local_code_tokens','local_query_tokens')};r.update(private_plan_sha256=s['plan_sha256'],sealed_plan_sha256=g.hf(root/'SEALED_PLAN.json'),unique_cache_hits=0,unique_missing_code_units=1);self.assertEqual(g.verify_plan(root,r),19);(root/'requests'/'C0001.json').write_text('tampered')
            with self.assertRaisesRegex(RuntimeError,'PIN_C0001.json'):g.verify_plan(root,r)
if __name__=='__main__':unittest.main(verbosity=2)
