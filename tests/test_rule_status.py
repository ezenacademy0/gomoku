from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import rule_status as rules


def sample(**changes):
    base=dict(id=rules.F,rule="freestyle",category="comparison",status="verified",
              completed=10,invalid=0,turn_ms=20000,qualified=False,candidate_record=[8,0,2],
              candidate_black=[4,0,1],candidate_white=[4,0,1])
    return dict(base,**changes)


class RuleStatusTests(unittest.TestCase):
    def test_no_score_does_not_become_loss(self):
        self.assertEqual(rules.threshold(None),{"status":"pending"})
        self.assertEqual(rules.threshold(dict(status="no-published-score")),{"status":"pending"})

    def test_draws_are_not_wins(self):
        self.assertEqual(rules.threshold(sample())["status"],"missed")
        with self.assertRaises(ValueError):
            rules.threshold(sample(qualified=True))

    def test_integer_only_and_no_pooled_or_misclassified_trials(self):
        for row in [sample(id=rules.D),sample(rule="standard"),sample(invalid=1),
                    sample(completed=9),sample(turn_ms=3000),sample(category="pilot"),
                    sample(candidate_white=[5,0,1]),sample(candidate_black=[4,False,1]),
                    sample(candidate_record=[9,0,1]),sample(status="quarantined")]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                rules.threshold(row)

    def test_nine_and_ordinary_renju_are_distinct(self):
        good=dict(candidate_record=[9,1,0],candidate_black=[5,0,0],candidate_white=[4,1,0])
        self.assertEqual(rules.threshold(sample(**good,qualified=True))["status"],"met")
        r=rules.threshold(sample(**good,id=rules.R,rule="renju",category="renju-moves-20s",
                                 pinned_move_only_threshold_met=True))
        self.assertTrue(r["move_only"])
        self.assertEqual(r["status"],"met")

    def test_swap_seats_do_not_impose_colours(self):
        row=dict(invalid=0,planned=2,completed=2,qualification=False,wins=2,losses=0,draws=0)
        self.assertEqual(rules.diagnostic(row,0,2),dict(record=[2,0,0],black=0,white=2,qualifies=False))
        for bad in (dict(invalid=1),dict(qualification=True),dict(wins=1)):
            with self.assertRaises(ValueError):
                rules.diagnostic(dict(row,**bad),0,2)


if __name__=="__main__":
    unittest.main()

