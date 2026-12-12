"""Classification and color safeguards only. Synthetic counts never feed the public scorecard."""
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import rapfi_scorecard as card


class ScorecardTests(unittest.TestCase):
    def setUp(self):
        self.b = replace(next(s for s in card.SERIES if s.path=="lab1-standard-b-20s"),post="1"*64)
        self.manifest = dict(mode="acceptance", turn_ms=20_000, threads=9, strength=100,
                             hash_kib=1048576, baseline_sha256=card.DEV, candidate_sha256=card.LAB1)
        self.score = dict(completed=10, wins=9, black=5, white=5, invalid=0, pinned_threshold_met=True)

    def test_no_pilot_or_unsupported_promotion(self):
        self.assertTrue(card.checked_pass(self.b,self.score,self.manifest))
        self.assertFalse(card.checked_pass(replace(self.b,post=None),self.score,self.manifest))
        for kind in ("pilot","release","selfplay","empty","diagnostic"):
            self.assertFalse(card.checked_pass(replace(self.b,kind=kind),self.score,self.manifest))
        self.assertFalse(card.checked_pass(replace(self.b,rule="renju"),self.score,self.manifest))

    def test_balance_count_and_settings(self):
        for key,value in (("completed",9),("wins",8),("black",4),("white",6),
                          ("pinned_threshold_met",False),("invalid",1)):
            self.assertFalse(card.checked_pass(self.b,dict(self.score,**{key:value}),self.manifest))
        for key,value in (("turn_ms",500),("threads",1),("hash_kib",1024),("strength",99),
                          ("mode","diagnostic"),("baseline_sha256",card.RELEASE),
                          ("candidate_sha256",card.RANKED)):
            self.assertFalse(card.checked_pass(self.b,self.score,dict(self.manifest,**{key:value})))

    def test_seat_is_not_color(self):
        games=[dict(candidate_color=1, candidate_seat=2, result="win"),
               dict(candidate_color=1, candidate_seat=1, result="draw"),
               dict(candidate_color=2, candidate_seat=1, result="loss"),
               dict(candidate_seat=2, result="invalid")]
        self.assertEqual(card.by_color(games,1),[1,0,1])
        self.assertEqual(card.by_color(games,2),[0,1,0])

    def test_unpublished_is_not_zero_games(self):
        trial=replace(self.b,post=None)
        with tempfile.TemporaryDirectory() as path:
            home=Path(path)
            row=card.series_row(trial,home)
            self.assertEqual(row["status"],"no-published-score")
            self.assertNotIn("candidate_record",row)
            self.assertFalse(row["qualified"])
            (home/"benchmarks"/trial.path).mkdir(parents=True)
            with self.assertRaises(ValueError):
                card.series_row(trial,home)

    def test_ledger_cannot_supply_its_own_pins(self):
        trial=replace(self.b,post="2"*64)
        with tempfile.TemporaryDirectory() as path:
            home=Path(path)
            directory=home/"benchmarks"/trial.path
            directory.mkdir(parents=True)
            (directory/"manifest.json").write_text('{"score":"ten wins"}')
            with self.assertRaisesRegex(ValueError,"manifest changed"):
                card.series_row(trial,home)


if __name__=="__main__":
    unittest.main()
