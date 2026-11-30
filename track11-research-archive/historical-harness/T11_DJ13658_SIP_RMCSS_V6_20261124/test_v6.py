import json, os, unittest, tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import run_v6 as v
from frozen_math import load_model, predict, EXPECTED_FEATURES
class Tests(unittest.TestCase):
    def test_pinned_v5(self):
        uni,paths,rows,ep,top=v.inputs();self.assertEqual(len(paths),801);self.assertEqual(len(rows),801);self.assertEqual(sum(r['dense_file_score'] is None for r in rows),134)
    def test_frozen_model(self):
        m=load_model(v.HERE/'deployment_artifact.json');self.assertEqual(m['threshold'],.2);self.assertEqual(len(m['feature_names']),11);self.assertTrue(0<=predict(m,{k:0 for k in EXPECTED_FEATURES})['probability']<=1)
    def test_exclusive_write(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'a.json';v.write(p,{'x':1})
            with self.assertRaises(FileExistsError):v.write(p,{'x':2})
            self.assertEqual(v.load(p),{'x':1})
    def test_key_guard(self):
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'SYNTHETIC'}):
            with self.assertRaisesRegex(RuntimeError,'STOP_KEY_PRESENT_OFFLINE'):
                with v.offline_guard():pass
    def test_network_guard(self):
        with patch.dict(os.environ,clear=True):
            with v.offline_guard():
                with self.assertRaisesRegex(RuntimeError,'STOP_OFFLINE_NETWORK'):v.socket.create_connection(('localhost',1))
    def response(self):
        return {'model':v.MODEL,'provider':'DeepInfra','usage':{'prompt_tokens':1,'completion_tokens':1,'total_tokens':2,'cost':0.001},'choices':[{'finish_reason':'stop','message':{'content':'{"decisions":[]}'}}]}
    def validator(self):return SimpleNamespace(validate_p1_sparse=lambda body,candidate_count:{'valid':True,'decoded_write_set_ids':[1]})
    def test_valid_response(self):self.assertEqual(v.validate_response(self.response(),self.validator(),{1:'django/a.py'})[0],{'django/a.py'})
    def test_route_reject(self):
        b=self.response();b['provider']='Other'
        with self.assertRaisesRegex(RuntimeError,'STOP_RESPONSE_ROUTE'):v.validate_response(b,self.validator(),{1:'a'})
    def test_truncation(self):
        b=self.response();b['choices'][0]['finish_reason']='length'
        with self.assertRaisesRegex(RuntimeError,'STOP_TRUNCATED'):v.validate_response(b,self.validator(),{1:'a'})
    def test_usage(self):
        b=self.response();b['usage']['cost']=None
        with self.assertRaisesRegex(RuntimeError,'STOP_USAGE_INVALID'):v.validate_response(b,self.validator(),{1:'a'})
    def test_duplicate_json(self):
        b=self.response();b['choices'][0]['message']['content']='{"a":1,"a":2}'
        with self.assertRaisesRegex(RuntimeError,'STOP_DUPLICATE_JSON_KEY'):v.validate_response(b,self.validator(),{1:'a'})
    def test_invalid_schema(self):
        with self.assertRaisesRegex(RuntimeError,'STOP_SIP_SCHEMA_REJECTED'):v.validate_response(self.response(),SimpleNamespace(validate_p1_sparse=lambda *a,**k:{'valid':False}),{1:'a'})
    def test_illegal_id(self):
        with self.assertRaisesRegex(RuntimeError,'STOP_SIP_DECODE_IDS'):v.validate_response(self.response(),SimpleNamespace(validate_p1_sparse=lambda *a,**k:{'valid':True,'decoded_write_set_ids':[2]}),{1:'a'})
    def test_graph_off_request(self):
        class P:
            P1_MODEL=v.MODEL;P1_PROVIDER_TAG=v.ROUTE;P1_TEMPERATURE=0;P1_MAX_COMPLETION_TOKENS=16384
            P1CaseBundle=SimpleNamespace
            @staticmethod
            def build_p1_candidate_map(paths):return SimpleNamespace(id_to_path=list(enumerate(paths,1)))
            @staticmethod
            def render_p1_sparse_prompt(case,mapping):
                assert case.graph_edges==() and case.target_commit=='';return 'fixture'
            @staticmethod
            def p1_common_schema(n):return {'type':'object'}
        _,paths,*_=v.inputs();req,mp=v.make_request(P,paths,[]);self.assertEqual(len(mp),801);self.assertFalse(req['provider']['allow_fallbacks']);self.assertEqual(req['max_tokens'],16384)
    def test_no_repost(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);out=root/v.NAME;out.mkdir();req={'model':v.MODEL,'provider':{'order':[v.ROUTE],'allow_fallbacks':False,'require_parameters':True},'max_tokens':16384,'temperature':0};v.write(out/'REQUEST.json',req);v.write(out/'CANDIDATE_MAP.json',{'1':'a'});v.write(out/'PREFLIGHT.json',{'status':'READY_FOR_ONE_GRAPH_OFF_SIP_DEVELOPMENT_POST','request_sha256':v.sha(out/'REQUEST.json'),'map_sha256':v.sha(out/'CANDIDATE_MAP.json')});v.write(out/'ATTEMPT_STARTED.json',{})
            with patch.dict(os.environ,{'OPENROUTER_API_KEY':'SYNTHETIC'}):
                with self.assertRaisesRegex(RuntimeError,'STOP_NO_AUTO_REPOST'):v.paid(SimpleNamespace(root=root,authorized=v.AUTH))
if __name__=='__main__':unittest.main(verbosity=2)
