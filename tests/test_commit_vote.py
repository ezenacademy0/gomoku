from pathlib import Path
import sys,unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import commit_vote_probe as q


class TestCommitVote(unittest.TestCase):
    def test_plan_has_no_holdouts(self):
        cases=list(q.tasks())
        self.assertEqual(len(cases),64)
        self.assertTrue(all(s["start"].startswith("stock-") for s,h in cases))
        self.assertEqual({s["threads"] for s,h in cases},{2,9})

    def test_vote_negative_mates_and_sentinels(self):
        self.assertEqual(q.choose([((0,0),-29996,3),((0,1),-29990,2)]),1)
        self.assertEqual(q.choose([((0,0),-29990,5),((0,1),-12,2)]),1)
        self.assertEqual(q.choose([((0,0),30001,9),((0,1),2,2)]),1)
        self.assertEqual(q.choose([((0,0),29996,0),((0,1),2,2)]),1)

    def test_vote_positive_mate_and_aggregation(self):
        self.assertEqual(q.choose([((0,0),29992,9),((0,1),29998,2)]),1)
        self.assertEqual(q.choose([((0,0),4,10),((0,1),5,9),((0,1),4,11)]),2)
        self.assertEqual(q.choose([((0,0),4,10),((0,1),4,10)]),0)

    def test_branch_omitted_not_a_match(self):
        self.assertEqual(q.ballots([],2,[],[0,0]),dict(observed=False))

    def test_same_run_counterfactual(self):
        a=["MESSAGE RootAudit 0 13 11 29991 9 8 11 118 2 3",
           "MESSAGE RootAudit 1 0 12 120 2 3 12 120 2 3","MESSAGE RootDecision 0 1"]
        r=q.ballots(a,2,[],[2,3])
        self.assertEqual((r["pending_workers"],r["changed_worker_moves"]),(1,1))
        self.assertTrue(r["decision_changed"])
        for changed in (a[:2],a[:2]+["MESSAGE RootDecision 0 0"],[a[0].replace("13 11","0 11")]+a[1:]):
            with self.assertRaises(ValueError):q.ballots(changed,2,[],[2,3])
        with self.assertRaises(ValueError):q.ballots(a,2,[],[9,8])
        with self.assertRaises(ValueError):q.ballots(a,2,[[2,3]],[2,3])
