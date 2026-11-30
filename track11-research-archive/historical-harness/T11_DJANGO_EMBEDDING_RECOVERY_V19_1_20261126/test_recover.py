import unittest,tempfile
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
import recover as x
r=x.r
class Tests(unittest.TestCase):
 def spec(self):return {'id':'C0065','kind':'CODE','keys':['k'],'local_tokens':20,'request_sha256':'x','bytes':3}
 def make(self,p,status):
  p.mkdir();r.put(p/'ATTEMPT_STARTED.json',{'id':'C0065','request_sha256':'x','max_posts':1});
  if status is not None:r.put(p/'HTTP_STATUS.json',{'status':status})
 def test_429(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'a';self.make(p,429);self.assertEqual(x.inspect_attempt(p,self.spec()),('429',None))
 def test_ambiguous(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'a';self.make(p,None)
   with self.assertRaisesRegex(RuntimeError,'UNRESOLVED'):x.inspect_attempt(p,self.spec())
 def test_non429(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'a';self.make(p,500)
   with self.assertRaisesRegex(RuntimeError,'NON429'):x.inspect_attempt(p,self.spec())
 def test_429_conflict(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'a';self.make(p,429);r.put(p/'ACCEPTED.json',{})
   with self.assertRaisesRegex(RuntimeError,'429_CONFLICT'):x.inspect_attempt(p,self.spec())
 def test_accepted(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'a';self.make(p,200);r.put(p/'PRIVATE_UNIT_VECTORS.json',{});r.put(p/'RESPONSE_HASH.json',{'sha256':'test'});a={**self.spec(),'usage':{'cost_usd':'0.0000002','prompt_tokens':20},'vectors_file_sha256':r.hf(p/'PRIVATE_UNIT_VECTORS.json')};r.put(p/'ACCEPTED.json',a);self.assertEqual(x.inspect_attempt(p,self.spec()),('accepted',a))
 def test_budget(self):
  with tempfile.TemporaryDirectory() as t,patch.object(r,'dispatch') as dispatch:
   p=Path(t)
   with self.assertRaisesRegex(RuntimeError,'BUDGET_TOO_LOW'):x.execute(p,[],[(self.spec(),p/'a',1)],[],{},Decimal('0.00000001'),'fake',{})
   dispatch.assert_not_called()
 def test_stop_on_429_preserves_attempt(self):
  with tempfile.TemporaryDirectory() as t,patch.object(r,'dispatch',return_value=(429,b'')) as dispatch:
   p=Path(t);(p/'requests').mkdir();b=b'abc';s={**self.spec(),'request_sha256':r.sha(b)};r.write(p/'requests'/'C0065.json',b);d=p/'recovery_429'/'C0065_R1';report={}
   with self.assertRaisesRegex(RuntimeError,'NEW_AUTH_REQUIRED'):x.execute(p,[],[(s,d,1)],[],{},Decimal('0.25'),'fake',report)
   self.assertEqual(dispatch.call_count,1);self.assertEqual(r.load(d/'HTTP_STATUS.json')['status'],429);self.assertEqual(report['new_embedding_posts'],1)
 def test_scan_resume_never_repeats_accepted(self):
  with tempfile.TemporaryDirectory() as t:
   base=Path(t);g=base/'groups';g.mkdir();specs=[]
   for i in range(1,67):
    gid=f'C{i:04d}';n=44 if i<=63 else 14 if i==64 else 1
    spec={'id':gid,'kind':'CODE','keys':[f'{gid}-{j}' for j in range(n)],'local_tokens':20,'request_sha256':'x','bytes':3};specs.append(spec)
    if i>65:continue
    d=g/gid;d.mkdir();r.put(d/'ATTEMPT_STARTED.json',{'id':gid,'request_sha256':'x','max_posts':1});r.put(d/'HTTP_STATUS.json',{'status':200 if i<=64 else 429})
    if i<=64:
     r.put(d/'PRIVATE_UNIT_VECTORS.json',{});r.put(d/'RESPONSE_HASH.json',{'sha256':'test'});tokens=10000 if i<64 else 405818;cost=Decimal(tokens)*r.RATE;r.put(d/'ACCEPTED.json',{**spec,'usage':{'cost_usd':str(cost),'prompt_tokens':tokens},'vectors_file_sha256':r.hf(d/'PRIVATE_UNIT_VECTORS.json')})
   done,todo,failed,mapping=x.scan(base,specs);self.assertEqual(len(done),64);self.assertEqual([s['id'] for s,d,n in todo],['C0065','C0066']);self.assertEqual(todo[0][2],1);self.assertEqual(todo[0][1].name,'C0065_R1');self.assertEqual(len(failed),1)
   rec=base/'recovery_429';rec.mkdir();d=rec/'C0065_R1';d.mkdir();r.put(d/'ATTEMPT_STARTED.json',{'id':'C0065','request_sha256':'x','max_posts':1});r.put(d/'HTTP_STATUS.json',{'status':200});r.put(d/'PRIVATE_UNIT_VECTORS.json',{});r.put(d/'RESPONSE_HASH.json',{'sha256':'test'});r.put(d/'ACCEPTED.json',{**specs[64],'usage':{'cost_usd':'0.0000002','prompt_tokens':20},'vectors_file_sha256':r.hf(d/'PRIVATE_UNIT_VECTORS.json')});done,todo,failed,mapping=x.scan(base,specs);self.assertEqual(len(done),65);self.assertEqual([s['id'] for s,d,n in todo],['C0066']);self.assertIn('C0065_R1',mapping['C0065'])
 def test_pins(self):
  self.assertEqual(r.hf(x.H/'V19_STOP.zip'),'a13d436f9b84345dba7528efec3df0ad359879b61382d2993c7eb2b178c33d21');self.assertEqual(r.hf(x.H/'run19.py'),'449ded85d2b60a237a9c3ce28c8d10f6a4ed8f73e1f207894614ba5b054b0162')
if __name__=='__main__':unittest.main(verbosity=2)
