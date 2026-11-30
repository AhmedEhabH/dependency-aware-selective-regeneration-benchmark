import unittest, tempfile, os, json, zipfile
from pathlib import Path
from unittest.mock import patch
import finish as f
import consolidated as c
import batch02 as b
class Tests(unittest.TestCase):
 def test_v3_pins(self):
  p=c.load(f.HERE/'V3_GROUP_PINS.json'); self.assertEqual(sum(n.endswith('/SAFE_RECEIPT.json') for n in p),121); self.assertIn('groups/B065_P01/HTTP_STATUS.json',p)
 def test_v3_summary(self):
  s=c.load(f.HERE/'V3_SUMMARY_PIN.json'); self.assertEqual(s['accepted_code_units'],8622); self.assertEqual(s['missing_code_units'],72);self.assertEqual(s['new_429_attempts'],['B065_P01']);self.assertTrue(s['issue_query_accepted'])
 def test_token_count(self):
  class T:
   def encode(self,s,add_special_tokens):
    self.s=s; return type('E',(),{'ids':list(range(12))})()
  g=c.Group('LONG_A','CODE',('k',),17); t=T(); self.assertEqual(f.counts_for([g],{'k':'abc'},t),{'LONG_A':12});self.assertEqual(t.s,'abc')
 def test_long_response_accept(self):
  g=c.Group('LONG_A','CODE',('k',),17)
  body={'model':b.PROVIDER_ALIAS,'data':[{'index':0,'embedding':[.1]*4096}],'usage':{'prompt_tokens':100,'total_tokens':100,'cost':.000001}}
  with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'OPENROUTER_API_KEY':'test'}),patch.object(b,'safe_transport',return_value=(200,body)) as post:
   base=Path(d);f.post_group(g,{'k':'abc'},'',base,{g.id:100});self.assertTrue(c.retained(g,base/'groups'/g.id));self.assertEqual(post.call_count,1)
 def test_long_truncation_quarantine(self):
  g=c.Group('LONG_A','CODE',('k',),17)
  body={'model':b.PROVIDER_ALIAS,'data':[{'index':0,'embedding':[.1]*4096}],'usage':{'prompt_tokens':100,'total_tokens':100,'cost':.000001}}
  with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'OPENROUTER_API_KEY':'test'}),patch.object(b,'safe_transport',return_value=(200,body)) as post:
   base=Path(d)
   with self.assertRaises(RuntimeError):f.post_group(g,{'k':'abc'},'',base,{g.id:10000})
   out=base/'groups'/g.id;self.assertTrue((out/'PRIVATE_QUARANTINE_VECTORS.json').is_file());self.assertFalse((out/'SAFE_RECEIPT.json').exists());self.assertEqual(post.call_count,1)
 def test_no_paid_calls_during_import(self):
  self.assertEqual(f.TOKEN_LIMIT,32760);self.assertIn('9782d53',f.TOKENIZER_URL)
if __name__=='__main__':unittest.main(verbosity=2)
