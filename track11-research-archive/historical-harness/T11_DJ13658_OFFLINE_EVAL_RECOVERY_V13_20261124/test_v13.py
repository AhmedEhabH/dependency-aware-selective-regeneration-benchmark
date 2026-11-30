import unittest,zipfile,json,subprocess
import run_v13 as r
class Tests(unittest.TestCase):
    def test_receipt_pins(self):
        self.assertEqual(r.sha(r.HERE/'V12_SAFE.zip'),'bd80a248091851a3faa40c5d517c5bfa79471c03cdd86de2eef7a5b392977fe3')
        self.assertEqual(r.sha(r.HERE/'V11_SAFE.zip'),'729071ed1d9555edbe23c784370a51b072dd3895dfe5eddb5881286de9fe728e')
        with zipfile.ZipFile(r.HERE/'V12_SAFE.zip') as z:
            a=json.loads(z.read('REPORT.json'));self.assertEqual(a['patch_sha256'],r.PATCH);self.assertEqual(a['request_sha256'],r.REQ);self.assertEqual(a['transport']['response_sha256'],r.RESPONSE)
    def test_network(self):self.assertEqual(r.base()[r.base().index('--network')+1],'none');self.assertIn('--pull',r.base());self.assertNotIn('-e',r.base())
    def test_readonly(self):self.assertTrue(r.mount(r.HERE,'/x')[1].endswith(',readonly'))
    def test_infra_flags(self):self.assertTrue(r.flags('fatal: detected dubious ownership')['dubious_ownership']);self.assertFalse(r.flags('V12_INFRA_ERROR')['testbed_missing'])
    def test_log_stop(self):
        x=r.log_summary('V13_INFRA_ERROR:HEAD_MISMATCH\n');self.assertEqual(x['infra_error'],'HEAD_MISMATCH');self.assertFalse(x['eval_complete'])
    def test_log_pass(self):
        x=r.log_summary('V13_INITIAL_HEAD='+r.PARENT+'\nV13_PARENT_VERIFIED\nV13_EVAL_SCRIPT_EXIT=0\nV13_EVAL_SCRIPT_COMPLETE\n>>>>> Start Test Output\n>>>>> End Test Output\n');self.assertEqual(x['initial_head'],r.PARENT);self.assertEqual(x['script_exit'],0);self.assertTrue(x['test_output_end'])
    def test_shell_contract(self):
        s=(r.HERE/'evaluate.sh').read_text();self.assertIn(r.PARENT,s);self.assertIn(r.TREE,s);self.assertLess(s.index('echo V13_PARENT_VERIFIED'),s.index('git apply --check'));self.assertIn('fetch --no-tags --no-recurse-submodules --update-shallow /parent',s)
    def test_no_model_dispatch(self):
        s=(r.HERE/'run_v13.py').read_text();self.assertNotIn('urllib',s);self.assertNotIn('https://',s);self.assertNotIn('chat/completions',s)
if __name__=='__main__':unittest.main(verbosity=2)
