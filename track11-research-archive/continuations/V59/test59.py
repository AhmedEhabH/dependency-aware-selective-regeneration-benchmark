import collections,copy,hashlib,json,os,socket,subprocess,tempfile,types,unittest
from pathlib import Path as P
from unittest.mock import patch
import preflight59 as v
class Tests(unittest.TestCase):
    def setUp(self):
        self.source=P(os.environ.get('V59_TEST_REPORT',str(P(__file__).resolve().parent.parent/'T11_V58_RQ3_FROZEN_SCORING_SAFE_RESULT_12b80a22d5ed.zip')));self.r=v.load(self.source)
        self.files=[f'django/f{i}.py' for i in range(8)];b=self.files[:5];d=self.files[3:8];sip=[self.files[0]];s=self.files[:3];r=self.files;self.sc={'BM25':b,'DENSE_K5':d,'SIP':sip,'RMCSS':s,'R':r,'S':s,'adaptive_route':'HARD_COMPACT'};self.sc['policies']={'NATIVE_LIKE':{'read':r,'write':r,'guidance':[]},'SOFT':{'read':r,'write':r,'guidance':s},'HARD_COMMON':{'read':r,'write':s,'guidance':s},'HARD_COMPACT':{'read':s,'write':s,'guidance':s}};self.sc['policies']['ADAPTIVE_COMPACT']=self.sc['policies']['HARD_COMPACT'];self.score={'selected_files':s,'sparse_files':sip,'candidate_count':3,'details':[{'path':f,'decision':'KEEP' if j==0 else 'ADD'} for j,f in enumerate(s)]}
    def test_actual_report(self):
        t=v.check_report(self.r);self.assertEqual(len(t),19);self.assertEqual(sum((collections.Counter(x['decision_counts']) for x in t),collections.Counter()),{'KEEP':23,'ADD':14,'DROP':2,'NOT_SELECTED':602})
    def test_report_drift(self):
        self.r['tasks'][0]['S_files']=4
        with self.assertRaises(RuntimeError):v.check_report(self.r)
    def test_no_dispatch(self):
        self.r['dispatch_authorized']=True
        with self.assertRaises(RuntimeError):v.check_report(self.r)
    def test_scope(self):self.assertEqual(v.scope_check(self.sc,self.score,self.files),self.sc['policies'])
    def test_scope_empty(self):
        self.sc['S']=[]
        with self.assertRaises(RuntimeError):v.scope_check(self.sc,self.score,self.files)
    def test_scope_union(self):
        self.sc['R']=self.files[:-1]
        with self.assertRaises(RuntimeError):v.scope_check(self.sc,self.score,self.files)
    def test_decision_drift(self):
        self.score['details'][0]['decision']='DROP'
        with self.assertRaises(RuntimeError):v.scope_check(self.sc,self.score,self.files)
    def test_policy_drift(self):
        self.sc['policies']['HARD_COMMON']['write']=self.files
        with self.assertRaises(RuntimeError):v.scope_check(self.sc,self.score,self.files)
    def test_threshold(self):self.assertEqual(v.route(2,6),'HARD_COMPACT');self.assertEqual(v.route(2,7),'SOFT')
    def test_order(self):
        orders=[v.order(j) for j in range(1,20)];self.assertEqual(sum(len(x) for x in orders),95);self.assertTrue(all(set(x)==set(v.ARMS) for x in orders));self.assertEqual(len(set(orders)),10)
    def test_render(self):
        src={f:f'content{i}' for i,f in enumerate(self.files)};a={k:v.render('issue',src,p) for k,p in self.sc['policies'].items()};self.assertEqual(a['NATIVE_LIKE'][1],a['SOFT'][1]);self.assertEqual(a['SOFT'][1],a['HARD_COMMON'][1]);self.assertEqual(a['ADAPTIVE_COMPACT'],a['HARD_COMPACT']);self.assertNotIn('content7',a['HARD_COMPACT'][0]['messages'][1]['content']);self.assertIn('content7',a['HARD_COMMON'][0]['messages'][1]['content']);self.assertEqual(a['SOFT'][0]['model'],v.MODEL);self.assertFalse(a['SOFT'][0]['provider']['allow_fallbacks'])
    def test_soft_adaptive_bytes(self):
        p=self.sc['policies'];p['ADAPTIVE_COMPACT']=p['SOFT'];src={f:'body' for f in self.files};self.assertEqual(v.enc(v.render('issue',src,p['ADAPTIVE_COMPACT'])[0]),v.enc(v.render('issue',src,p['SOFT'])[0]))
    def test_estimation(self):
        tok=types.SimpleNamespace(encode=lambda x,**kw:types.SimpleNamespace(ids=[1]*len(x)));q={'messages':[{'content':'abc'},{'content':'de'}]};e=v.estimate(q,tok);self.assertEqual(e['proxy_input_tokens'],5);self.assertEqual(e['prompt_utf8_bytes'],5);self.assertTrue(e['context_screen_pass']);self.assertEqual(v.D(e['historical_byte_guard_usd']),v.D(1029)*v.IN+v.D(v.MAXOUT)*v.OUT);q['messages'][0]['content']='x'*300000;self.assertFalse(v.estimate(q,tok)['context_screen_pass'])
    def test_blob_real_git(self):
        with tempfile.TemporaryDirectory() as td:
            p=P(td);subprocess.run(['git','init','-q',td],check=True);raw=b'line 1\nline 2\n';(p/'f.py').write_bytes(raw);subprocess.run(['git','-C',td,'add','f.py'],check=True);subprocess.run(['git','-C',td,'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','fixture'],check=True);entry={'sha256':v.sha(raw),'bytes':str(len(raw))};self.assertEqual(v.blob(p,'f.py',entry),raw.decode());entry['sha256']='0'*64
            with self.assertRaises(RuntimeError):v.blob(p,'f.py',entry)
    def test_path(self):self.assertFalse(v.valid_path('../f.py'));self.assertFalse(v.valid_path('C:/f.py'));self.assertTrue(v.valid_path('django/f.py'))
    def test_network(self):
        with patch.object(socket.socket,'connect',v.no_net):
            with socket.socket() as s:
                with self.assertRaises(RuntimeError):s.connect(('127.0.0.1',9))
    def test_exclusive(self):
        with tempfile.TemporaryDirectory() as td:
            p=P(td)/'x.json';v.put(p,{'a':1})
            with self.assertRaises(FileExistsError):v.put(p,{'a':2})
            self.assertEqual(v.read(p),{'a':1})
if __name__=='__main__':unittest.main(verbosity=2)
