import unittest,tempfile,json
from pathlib import Path
import seal_v11 as s
class Tests(unittest.TestCase):
 def test_frozen(self):
  bm,rm,u=s.frozen();self.assertEqual((len(bm),len(rm),len(u)),(5,2,801))
 def base(self):return {'model':'qwen/qwen3-coder','temperature':0,'max_tokens':16384,'provider':{'order':['deepinfra/turbo'],'allow_fallbacks':False},'messages':[{'role':'system','content':'system'},{'role':'user','content':'one'}]}
 def test_contract(self):
  a=self.base();b=self.base();b['messages'][1]['content']='two';s.same_contract(a,b)
 def test_route(self):
  a=self.base();b=self.base();b['provider']['allow_fallbacks']=True
  with self.assertRaises(RuntimeError):s.same_contract(a,b)
 def test_system(self):
  a=self.base();b=self.base();b['messages'][0]['content']='other'
  with self.assertRaises(RuntimeError):s.same_contract(a,b)
 def test_network(self):
  a=s.docker_base();self.assertEqual(a[a.index('--network')+1],'none');self.assertIn('OPENROUTER_API_KEY=',a)
 def test_source(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);root=p/'src';root.mkdir();stage=p/'stage';stage.mkdir();safe=p/'safe';safe.mkdir();(root/'generate.py').write_text('import parser\n');(root/'parser.py').write_text('def f(): return 1\n');(root/'provider.json').write_text(json.dumps({'provider':{'order':['deepinfra/turbo'],'allow_fallbacks':False}}));pins=s.stage_source(root,stage,safe);self.assertEqual(set(pins),{'generate.py','parser.py','provider.json'})
 def test_secret(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);(p/'generate.py').write_text('x="sk-or-v1-'+'A'*32+'"')
   with self.assertRaises(RuntimeError):s.stage_source(p,p,p)
if __name__=='__main__':unittest.main(verbosity=2)
