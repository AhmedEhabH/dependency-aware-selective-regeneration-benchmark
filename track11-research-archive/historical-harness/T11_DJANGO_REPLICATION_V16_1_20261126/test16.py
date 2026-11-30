import unittest,random
from unittest.mock import patch
import freeze_roster as fr
import run16 as runner
from freeze_roster import choose,EXCLUDED,N,rank
class Tests(unittest.TestCase):
    def rows(self):
        ids=list(EXCLUDED[:10])+['django__django-'+str(20000+i) for i in range(20)]+['other__other-'+str(i) for i in range(470)]
        return [dict(instance_id=i,repo='django/django' if i.startswith('django__django-') else 'other/other',base_commit='a'*40,problem_statement='issue '+i) for i in ids]
    def test_population(self):
        with self.assertRaises(ValueError):choose(self.rows()[:-1])
    def test_exclude(self):
        r,t=choose(self.rows());self.assertFalse(set(x['instance_id'] for x in t)&set(EXCLUDED));self.assertEqual(len(t),N)
    def test_order_independence(self):
        a=self.rows();b=a[:];random.Random(12).shuffle(b);self.assertEqual(choose(a),choose(b))
    def test_duplicate(self):
        a=self.rows();a[-1]=a[0]
        with self.assertRaises(ValueError):choose(a)
    def test_rank(self):
        r,t=choose(self.rows());self.assertEqual([x['instance_id'] for x in t],sorted([x['instance_id'] for x in r['eligible']],key=rank)[:N])
    def test_malformed_parent(self):
        a=self.rows();a[10]['base_commit']='latest'
        with self.assertRaises(ValueError):choose(a)
    def test_anchor_accept(self):
        a=self.rows();r=next(r for r in a if r['instance_id']=='django__django-13658');r['base_commit']='0773837e15bb632afffb6848a58c59a791008fa1'
        with patch.object(fr,'sha',return_value='764f9340434a4ec85588c26979702eceac011b8e753ca0165b78bbdefae98bb5'):fr.verify_anchor(a)
    def test_anchor_reject(self):
        with self.assertRaises(ValueError):fr.verify_anchor(self.rows())
    def test_revision_and_seed(self):
        self.assertEqual(fr.REVISION,'c104f840cc67f8b6eec6f759ebc8b2693d585d4a')
        self.assertEqual(fr.SEED,'20261124-T11-DJANGO-REPLICATION-V16')
        self.assertEqual(runner.REVISION,fr.REVISION)
if __name__=='__main__':unittest.main(verbosity=2)
