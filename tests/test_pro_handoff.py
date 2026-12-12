"""Independently replay the recorded five-ply protocol handoffs."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "analysis"


def xy(point):
    x, y = point
    return f"{x},{y}"


class HandoffTest(unittest.TestCase):
    def test_four_unscored_opening_handoffs(self):
        report = json.loads((ROOT / "pro-handoff.json").read_text())
        probe = json.loads((ROOT / "pro-opening-probe.json").read_text())
        self.assertEqual(report["kind"], "pro-handoff")
        self.assertIs(report["qualification"], False)
        self.assertEqual(report["games"], 0)
        self.assertEqual(report["hashes"], probe["hashes"])
        self.assertEqual(report["depth"], 6)
        self.assertEqual(report["threads"], 1)
        self.assertEqual(report["strength"], 100)
        self.assertEqual(report["size"], 15)
        grid = {(x, y) for x in range(15) for y in range(15)}
        self.assertEqual([(o["command"], o["candidate_black"]) for o in report["openings"]],
                         [(cmd, black) for cmd in ("YXPRO", "YXLONGPRO") for black in (True, False)])
        for opening in report["openings"]:
            cmd = opening["command"]
            limits = range(5, 10) if cmd == "YXPRO" else range(4, 11)
            forbidden = {(x, y) for x in limits for y in limits}
            history = []
            self.assertEqual(len(opening["plies"]), 5)
            for i, row in enumerate(opening["plies"]):
                candidate = (i % 2 == 0) == opening["candidate_black"]
                self.assertEqual(row["who"], "candidate" if candidate else "stock")
                move = tuple(row["move"])
                self.assertIn(move, grid - set(history))
                self.assertIs(row["reset_stock_mask"], i == 2 and not candidate)
                tokens = row["request"].splitlines()
                if i == 0:
                    self.assertEqual(tokens, ["BEGIN"])
                    self.assertEqual(move, (7, 7))
                elif i <= 2:
                    sides = ["7,7,2"] if i == 1 else ["7,7,1", xy(history[1]) + ",2"]
                    if candidate:
                        self.assertEqual(tokens, ["YXBOARD", *sides, "DONE", cmd])
                    else:
                        if i == 2:
                            self.assertEqual(tokens[:2], ["INFO caution_factor 5", "YXBLOCK"])
                            end = tokens.index("DONE")
                            self.assertCountEqual(tokens[2:end], [xy(p) for p in forbidden])
                            tokens = tokens[end+1:]
                        self.assertEqual(tokens, ["BOARD", *sides, "DONE"])
                    if i == 2:
                        self.assertNotIn(move, forbidden)
                else:
                    self.assertEqual(tokens, ["TURN " + xy(history[-1])])
                if i > 0:
                    line = history + list(map(tuple, row["pv"]))
                    self.assertEqual(line[i], move)
                    self.assertEqual(len(set(line)), len(line))
                    self.assertTrue(set(line) <= grid)
                    if i == 1 and candidate:
                        self.assertNotIn(line[2], forbidden)
                history.append(move)


if __name__ == "__main__":
    unittest.main()
