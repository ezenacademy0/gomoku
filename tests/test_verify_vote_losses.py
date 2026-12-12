from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import verify_vote_losses as v


class VerifyVoteLossesTests(unittest.TestCase):
    def test_exact_overline_and_box_edge(self):
        p = {0,1,2,3,5}
        self.assertFalse(v.wins_at(p,4,True))
        self.assertTrue(v.wins_at(p,4,False))
        self.assertEqual(v.Prover(True).wins(sum(1<<x for x in p),0),0)
        self.assertEqual(v.Prover(False).wins(sum(1<<x for x in p),0),16)
        self.assertFalse(v.wins_at({12,13,15,16},14,False))

    def test_fork_and_counterwin(self):
        a = {109,110,111}
        self.assertEqual(v.replay_line(a,set(),[112],True,7),3)
        with self.assertRaisesRegex(ValueError,"defender wins first"):
            v.replay_line(a,{0,1,2,3},[112],True,7)
        with self.assertRaisesRegex(ValueError,"false forced block"):
            v.replay_line(a,{108},[112,114,113],True,7)

    def test_one_gap_win_must_not_be_called_a_quiet_move(self):
        with self.assertRaisesRegex(ValueError,"not quiet"):
            v.verify({109,110,111},set(),{"quiet":112,"groups":[]},True)

    def test_all_defenses_required_for_quiet_fork(self):
        a = {111,113,97,127}
        proof = v.Prover(True).search(sum(1<<x for x in a),0)
        self.assertIn("groups",proof)
        result = v.verify(a,set(),proof,True)
        self.assertEqual(result,dict(bound=5,explicit_defenses=220))
        broken = deepcopy(proof)
        broken["groups"][0]["defenses"].pop()
        with self.assertRaises(ValueError):
            v.verify(a,set(),broken,True)
        broken = deepcopy(proof)
        broken["groups"].append(broken["groups"][0])
        with self.assertRaises(ValueError):
            v.verify(a,set(),broken,True)

    def test_budgets_and_scope(self):
        with self.assertRaises(v.LimitReached):
            v.Prover(False,limit=0).search(0,0)
        cases = list(v.positions())
        self.assertEqual(len(cases),6)
        self.assertEqual(sum(len(row["origins"]) for row,*_ in cases),8)
        self.assertEqual(len(v.WINDOWS),572)
