import unittest, tempfile, json, os, io, contextlib
from pathlib import Path
from unittest.mock import patch
import extend39 as m
from test38 import Tests as PriorTests
class Tests(unittest.TestCase):
    def test_actual_source(self):
        r=m.source();self.assertEqual(r['repair_requests_sealed'],72);self.assertEqual(r['historical_rate_guard_usd'],'14.3576359')
    def test_coverage(self):
        c=m.coverage(m.source());self.assertEqual(len(c['rows']),108);self.assertEqual(c['counts']['RMCSS'],dict(ZERO=5,PARTIAL=4,FULL=9,UNDEFINED=0));self.assertEqual(c['counts']['SIP']['FULL'],10);self.assertEqual(c['outside_universe_total'],2)
    def test_undefined(self):self.assertEqual(m.coverage_class(dict(gold=0,tp=0,fn=0,fp=1,selected=1)),'UNDEFINED')
    def test_bad_coverage(self):
        with self.assertRaises(RuntimeError):m.coverage_class(dict(gold=1,tp=2,fn=0,fp=0,selected=2))
    def test_order(self):
        o=m.order();self.assertEqual(len(o),144);self.assertEqual(len(set(o)),144);self.assertEqual(o[:4],[(m.IDS[0],'QWEN',a) for a in m.ARMS]);self.assertEqual(sum(a in m.NEW for i,md,a in o),72)
    def test_copy(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a';p.write_bytes(b'abc');q=Path(d)/'b';m.checked_copy(p,q,m.hf(p));self.assertEqual(q.read_bytes(),p.read_bytes())
            with self.assertRaises(FileExistsError):m.checked_copy(p,q,m.hf(p))
            with self.assertRaises(RuntimeError):m.checked_copy(p,Path(d)/'c','0'*64)
    def test_no_auth(self):
        with tempfile.TemporaryDirectory() as d,patch.object(m,'build') as b,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d);self.assertEqual(m.run(p,p/'dl',''),39);b.assert_not_called()
    def test_protocol(self):
        a=m.read(m.H/'PROTOCOL_AMENDMENT.json');self.assertFalse(a['dispatch_authorized']);self.assertFalse(a['confirmatory']);self.assertEqual(a['planned_repair_requests'],144)
    def test_v38_pin(self):
        with patch.object(m,'PIN38','0'*64):
            with self.assertRaises(RuntimeError):m.source()
if __name__=='__main__':unittest.main(verbosity=2)
