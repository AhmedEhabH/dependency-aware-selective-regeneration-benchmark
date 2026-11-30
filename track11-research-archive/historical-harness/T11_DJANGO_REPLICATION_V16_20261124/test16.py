import unittest,random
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
if __name__=='__main__':unittest.main(verbosity=2)
