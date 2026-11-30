import unittest,tempfile,subprocess,sys,json,copy,os
from pathlib import Path as P
from unittest.mock import patch
from decimal import Decimal as D
import audit24 as a
import generate as gen
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.r=a.pinned('V23_SAFE.zip');cls.rows=cls.r['tasks'];cls.sip={'cost':'0.0409252','tokens':130948};cls.e={'cost':'0.04154247','tokens':4154247};cls.q={'cost':'0.00002647','tokens':2647};cls.h={'cost':'0.01480405','tokens':1480405}
 def cmp(self):return a.compare(self.rows,self.sip,self.e,self.q,self.h)
 def test_pins(self):
  for n in a.PINS:a.pinned(n)
  for n,h in a.emb.PINS.items():a.pin(a.H/n,h)
  for n in ('V17_SAFE.zip','ROSTER.json','generate.py','provider.json','V21_SAFE.zip'):a.pin(a.H/n,a.v.PINS[n])
 def test_summary(self):self.assertEqual(a.old.summary(self.rows),self.r['summary']);self.assertEqual(sum(t['resolved'] for t in self.rows),27)
 def test_denominator(self):
  with self.assertRaises(AssertionError):a.compare(self.rows[:-1],self.sip,self.e,self.q,self.h)
 def test_cost(self):
  x=self.cmp();self.assertEqual(x['QWEN']['comparison']['scenarios']['incremental_new_index_plus_sip']['total_known_cost_usd'],'0.13158157');self.assertEqual(x['CLAUDE']['comparison']['scenarios']['warm_query_plus_sip']['total_known_cost_usd'],'0.58480967')
 def test_token_accounting(self):self.assertEqual(self.cmp()['QWEN']['comparison']['scenarios']['warm_query_plus_sip']['total_known_tokens'],280956);self.assertEqual(sum(t['usage']['total_tokens'] for t in self.rows),1512373)
 def test_duplicate_arms(self):
  for m in ('QWEN','CLAUDE'):self.assertEqual(len(self.cmp()[m]['comparison']['identical_gold_requests']),3)
 def test_paired(self):
  x=self.cmp();self.assertEqual((x['QWEN']['comparison']['wins'],x['QWEN']['comparison']['losses']), (1,0));self.assertEqual((x['CLAUDE']['comparison']['wins'],x['CLAUDE']['comparison']['losses']),(2,2))
 def test_receipt_drift(self):
  row={k:self.rows[0][k] for k in ('transport','route_verified','price_guard_pass','request_sha256')};a.match_row(row,self.rows[0]);row['request_sha256']='bad'
  with self.assertRaises(RuntimeError):a.match_row(row,self.rows[0])
 def test_socket_guard(self):
  with self.assertRaises(RuntimeError):a.block_net('socket.connect',None)
 def test_command_guard(self):
  for cmd in [['curl','x'],['docker','--context','desktop-linux','pull','x'],['docker','--context','desktop-linux','run','--network','bridge','--pull','never','x']]:
   with self.assertRaises(RuntimeError):a.strict_cmd(cmd)
 def test_allowed_command(self):
  with patch.object(a,'ORIGINAL_CMD',return_value='ok') as m:self.assertEqual(a.strict_cmd(['docker','--context','desktop-linux','run','--network','none','--pull','never','x']),'ok');m.assert_called_once()
 def test_stable_parser(self):self.assertEqual(a.stable_parser({'utc':'a','status':'PATCH_READY'}),a.stable_parser({'utc':'b','status':'PATCH_READY'}))
 def test_real_parser_replay(self):
  with tempfile.TemporaryDirectory() as td:
   root=P(td);repo=root/'repo';repo.mkdir();env=a.v.env();run=lambda xs:subprocess.run(xs,cwd=repo,env=env,check=True,capture_output=True)
   run(['git','init','-q']);(repo/'f.py').write_bytes(b'x = 1\n');run(['git','add','f.py']);run(['git','-c','user.name=Audit','-c','user.email=audit@example.invalid','commit','-qm','parent']);issue=root/'request.txt';issue.write_text('Change x to 2.');scope=root/'scope.txt';scope.write_text('f.py\n');reply=root/'reply.txt';reply.write_text('@@@ FILE: f.py\n<<<<<<< SEARCH\nx = 1\n=======\nx = 2\n>>>>>>> REPLACE\n');cfg=a.H/'provider.json'
   # Pin original dry-built request bytes from the same generator, then replay twice without model calls.
   common=[sys.executable,'-B',str(a.H/'generate.py'),'--repo',str(repo),'--request',str(issue),'--scope',str(scope),'--model','qwen/qwen3-coder','--max-output-tokens','16384','--instance-id','django__django-1','--extra-body-json',str(cfg)]
   q=subprocess.run(common+['--out',str(root/'dry'),'--dry-run'],env=env,capture_output=True);self.assertEqual(q.returncode,0,q.stdout)
   h=a.hf(root/'dry'/'request.json');out=[]
   for k in ('first','second'):
    p=root/k;q=subprocess.run(common+['--out',str(p),'--expect-request-sha256',h,'--stub-response',str(reply)],env=env,capture_output=True);self.assertEqual(q.returncode,0,q.stdout);out.append(a.validate_manifest(p));self.assertEqual(out[-1][0]['posts'],0)
   self.assertEqual(a.stable_parser(out[0][0]),a.stable_parser(out[1][0]));self.assertEqual(out[0][0]['patch_sha256'],out[1][0]['patch_sha256']);self.assertEqual(run(['git','status','--porcelain']).stdout,b'')
   (root/'second'/'patch.diff').write_bytes(b'tampered')
   with self.assertRaises(RuntimeError):a.validate_manifest(root/'second')
if __name__=='__main__':unittest.main(verbosity=2)
