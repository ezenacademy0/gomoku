"""Synthetic post-close policies, no engine, actual ledger or holdout reads."""
from collections import Counter
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import close_lab2_d1 as d

POST = "9"*64


def sample():
    results = ["win","loss","loss","win","draw","draw","win","draw"]
    games = [dict(game=i+1,candidate_color=i%2+1,opening_id=f"d1-{1+i//2:02d}",
                  result=value,peak_turn_ns=3_000_000_000,plies=225 if value=="draw" else 55)
             for i,value in enumerate(results)]
    return dict(audit="consistent",mode="diagnostic",rule="standard",manifest_sha256=d.PRE,
                summary_sha256=POST,openings_sha256=d.SPLIT,baseline_sha256=d.DEV,candidate_sha256=d.RC1,
                checked_inputs=["code"],external_pins_matched=True,execution_provenance_verified=False,
                planned=8,completed=8,unstarted=0,invalid=0,black=4,white=4,
                recorded_threshold_met=False,pinned_threshold_met=False,games=games,
                versions=dict(candidate='version="0.44.01 Gomoku-Lab 2 RC1"',baseline='version="0.44.01"'),
                wins=3,losses=2,draws=3,pairs=d.v.paired_results(games))


class PostCloseTests(TestCase):
    def test_each_outcome_class_agrees_with_wire(self):
        cases = Counter()
        for left in d.WLD:
            for right in d.WLD:
                official = d.v.paired_results([dict(result=left),dict(result=right)])
                label = d.pair_label(left,right)
                self.assertEqual(official[label],1)
                cases[label] += 1
        self.assertEqual(sorted(cases.values()),[1,1,1,3,3])

    def test_distinguishes_color_sweeps_and_no_qualification(self):
        r = d.aggregate(sample(),POST)
        self.assertEqual(r["candidate_record"],[3,2,3])
        self.assertEqual(r["candidate_black"],[2,1,1])
        self.assertEqual(r["candidate_white"],[1,1,2])
        self.assertEqual(r["sweeps"],dict(black_sweeps=1,white_sweeps=1,both_drawn=1,
                                          candidate_advantage=1,baseline_advantage=0))
        self.assertFalse(r["qualified"] or r["pooled"] or r["execution_attested"])
        self.assertIn("승·패·무 3·2·3",d.markdown(r).decode())
        self.assertEqual(d.markdown(r),d.markdown(d.aggregate(sample(),POST)))

    def test_refuse_malformed_and_inflated_totals(self):
        for key,value in (("summary_sha256",d.RECEIPT),("planned",10),("completed",7),("invalid",1),
                          ("wins",4),("pairs",{}),("black",3),("mode","acceptance"),
                          ("candidate_sha256",d.DEV),("external_pins_matched",False),
                          ("pinned_threshold_met",True),("checked_inputs",[])):
            with self.subTest(key=key),self.assertRaises(ValueError):
                d.aggregate(dict(sample(),**{key:value}),POST)

    def test_unpaired_late_or_incomplete_games(self):
        for key,value in (("candidate_color",1),("opening_id","d1-02"),("plies",30),
                          ("peak_turn_ns",3_000_000_001),("result","invalid")):
            r = sample()
            r["games"][5][key] = value
            with self.subTest(key=key),self.assertRaises(ValueError):
                d.aggregate(r,POST)

    def test_block_unfinished_study_before_screen_read(self):
        with TemporaryDirectory() as tmp:
            run = Path(tmp)
            with patch.object(d,"pinned") as pinned:
                with self.assertRaises(ValueError):
                    d.replay(run,run,d.RECEIPT)
                pinned.assert_not_called()
            raw = d.pack(dict(state="paused",planned=8,completed=2,invalid=0,manifest_sha256=d.PRE))
            with patch.object(d,"pinned",return_value=raw) as pinned:
                with self.assertRaises(ValueError):
                    d.replay(run,run,POST)
                pinned.assert_called_once_with(run/"summary.json",POST)

    def test_no_overwriting_existing_stage(self):
        with TemporaryDirectory() as tmp,patch.object(d,"archive") as archive:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                d.stage(root,root/"run",root/"screen",POST)
            archive.assert_not_called()
