from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import paired_paths as analysis


class Paths(unittest.TestCase):
    @staticmethod
    def line(color):
        return [dict(t="start", game=color, opening_id="fixture", candidate_color=color),
                dict(t="move", ply=9, color=1, xy=[0,0], elapsed_ns=1,
                     role="candidate" if color==1 else "baseline",
                     messages=["MESSAGE Depth 5-3 | Eval +M5 | Time 1ms"]),
                dict(t="move", ply=10, color=2, xy=[1,0], elapsed_ns=2,
                     role="candidate" if color==2 else "baseline",
                     messages=["MESSAGE Speed 4809K | Depth 26-3 | Eval -M7 | Node 120K | Time 25ms"]),
                dict(t="end", plies=10, result="draw")]

    def test_equal(self):
        pair = analysis.compare(self.line(1),self.line(2))
        self.assertIsNone(pair["first_change"])
        self.assertEqual(pair["common_played_plies"], 2)
        self.assertEqual(pair["games"][0]["first_mate_signal"],
                         dict(ply=10, role="baseline", predicted_color=1, value="-M7"))
        self.assertIsNone(pair["games"][0]["winner"])

    def test_first_change_by_role(self):
        x,y=self.line(1),self.line(2)
        y[2]["xy"]=[2,3]
        x[-1]["result"]="loss"
        y[-1]["result"]="win"
        pair=analysis.compare(x,y)
        self.assertEqual(pair["first_change"],dict(ply=10,color=2,candidate=[2,3],baseline=[1,0]))
        self.assertEqual(pair["common_played_plies"],1)
        self.assertEqual([g["winner"] for g in pair["games"]],[2,2])

    def test_wrong_pair(self):
        x,y=self.line(1),self.line(2)
        with self.assertRaises(ValueError):
            analysis.compare(x,deepcopy(x))
        y[0]["opening_id"]="other"
        with self.assertRaises(ValueError):
            analysis.compare(x,y)

    def test_pilot_has_five_black_sweeps(self):
        report=analysis.scan("lab1-standard-20s")
        self.assertEqual([g["winner"] for p in report["pairs"] for g in p["games"]],[1]*10)
        self.assertEqual(report["candidate_record"],[5,5,0])
