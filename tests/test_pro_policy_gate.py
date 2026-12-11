import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from freeze_pro_policy_gate import bounded,cell,own_at
from verify_pro_policy_zero_gate import exists
from pro_policy_gate_grade import grade
class ProPolicyGate(unittest.TestCase):
    def test_counterwin_overline_horizon(self):
        A=sum(cell(i,7)for i in (4,5,6));D=0
        for f in (lambda a,d,h:bool(bounded(a,d,h)),exists):
            self.assertFalse(f(A,D,1))
            self.assertTrue(f(A,D,2))
            self.assertFalse(f(A,sum(cell(i,2)for i in (3,4,5,6)),5))
        self.assertFalse(own_at(sum(cell(i,7)for i in (1,2,3,4,6)),0,cell(5,7)))
    def test_no_substitution(self):
        path=ROOT/'analysis/pro_policy_blind_v1.json'
        result=grade(path,{})
        self.assertEqual(result['eligible'],0);self.assertIsNone(result['rate'])
        with self.assertRaises(ValueError):grade(path,{'1':[7,7]})
    def test_independent_receipt_sums(self):
        r=json.loads((ROOT/'analysis/pro_policy_blind_exclusions.json').read_text())
        self.assertEqual(sum(g['scanned_candidate_turns']for g in r['groups']),50)
        self.assertEqual(r['zero_opponent_certificate_on_actual'],40)
        self.assertEqual(sum(z['all_legal']for g in r['groups']for z in g['all_losing_cases']),1975)
if __name__=='__main__':unittest.main()
