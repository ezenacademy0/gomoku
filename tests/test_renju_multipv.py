"""Synthetic protocol transcripts. No engine is launched."""
from copy import deepcopy
from pathlib import Path
from queue import Empty
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from renju_multipv import (CLEARED, NAMES, Engine, check_startup, command, evaluate,
                           now, parse, score, setup_packet)

H = ((7, 7),)


def group(slot, value, line):
    return [
        f"INFO PV {slot}", "INFO NUMPV 2", "INFO DEPTH 3", "INFO SELDEPTH 4",
        "INFO NODES 19", "INFO TOTALNODES 270", "INFO TOTALTIME 2", "INFO SPEED 135000",
        f"INFO EVAL {value}", "INFO WINRATE 0.5", f"INFO BESTLINE {line}", "INFO PV DONE",
    ]


def transcript():
    return [CLEARED, *group(0, "11", "6,6 7,6 6,7"), *group(1, "-4", "7,6 6,6 8,7"),
            "MESSAGE Depth 3-4 | Eval 11 | Time 2ms | G7 H7 G8"]


class Protocol(unittest.TestCase):
    def test_relative_colors_and_cleared_root(self):
        s = command(H, 1, 2, False)
        self.assertEqual(s.splitlines()[:3], ["YXBLOCKRESET", "YXHASHCLEAR", "YXBLOCK"])
        self.assertIn("\n0,0\n", s)
        self.assertNotIn("\n6,6\n", s)
        self.assertIn("YXBOARD\n7,7,2\nDONE\nYXNBEST 2", s)
        pos = H + ((6, 6), (7, 6), (6, 7), (8, 7), (8, 6))
        b7 = command(pos, None, 1, True)
        self.assertIn("INFO caution_factor 3\nYXHASHCLEAR\nBOARD\n7,7,1\n6,6,2\n", b7)
        self.assertNotIn("YXNBEST", b7)
        self.assertNotIn("YXBLOCK\n", b7)
        for cmd in ("INFO rule 4", "INFO thread_num 1", "INFO usedatabase 0",
                    "INFO start_depth 3", "INFO max_depth 3", "INFO caution_factor 5"):
            self.assertIn(cmd, setup_packet())
        with self.assertRaises(ValueError):
            command(H, None, 1, True)

    def test_startup_requires_both_renju_weights(self):
        msgs = [CLEARED, 'MESSAGE Load config from "config.toml"',
                "MESSAGE Evaluator set to mix9svq.", "MESSAGE Evaluator Eval[Black]: 32",
                *(f'MESSAGE mix9svq nnue: load weight from "{n}"' for n in NAMES)]
        check_startup(msgs)
        for i in range(len(msgs)):
            with self.assertRaises(ValueError):
                check_startup(msgs[:i] + msgs[i+1:])

    def test_final_coordinate_and_black_pov(self):
        r = parse(transcript(), H, 2, "6,6")
        self.assertEqual(evaluate(H, 1, 2, r), [((6, 6), -11), ((7, 6), 4)])
        self.assertEqual(evaluate(H + ((6, 7),), None, 2, r), [((6, 6), 11), ((7, 6), -4)])
        with self.assertRaises(ValueError):
            evaluate(H, 1, 2, [97, r[1]])
        for invalid in (True, -1, 0, 80, 112, 128, 225):
            with self.subTest(invalid=invalid):
                bad = deepcopy(r)
                bad[1][1][0] = invalid  # outside mask, occupied, or mirror of 6,6
                with self.assertRaises(ValueError):
                    evaluate(H, 1, 2, bad)

    def test_no_partial_or_mismatched_scores(self):
        good = transcript()
        for i in range(len(good)):
            with self.assertRaises(ValueError):
                parse(good[:i]+good[i+1:], H, 2, "6,6")
        for src, dst in [("INFO PV 1", "INFO PV 0"),
                         ("INFO NUMPV 2", "INFO NUMPV 1"),
                         ("INFO DEPTH 3", "INFO DEPTH 2"),
                         ("INFO SELDEPTH 4", "INFO SELDEPTH 0"),
                         ("INFO NODES 19", "INFO NODES 0"),
                         ("INFO WINRATE 0.5", "INFO WINRATE nan"),
                         ("6,6 7,6 6,7", "6,6 6,6 6,7"),
                         ("6,6 7,6 6,7", "6,6 7,7 6,7")]:
            with self.subTest(src=src):
                with self.assertRaises(ValueError):
                    parse([s.replace(src, dst) for s in good], H, 2, "6,6")
        for suffix in (CLEARED, "MESSAGE Failed to load", "MESSAGE fallback", "ERROR bad"):
            with self.assertRaises(ValueError):
                parse(good + [suffix], H, 2, "6,6")

    def test_mate_notation(self):
        self.assertEqual((score("-M9"), score("0"), score("+M20")), (-29991, 0, 29980))
        for invalid in ("+M*", "VAL_INF", "VAL_NONE", "-30000", "+M500", "+M555"):
            with self.assertRaises(ValueError):
                score(invalid)

    def test_fence_retries_only_about(self):
        class Fixture:
            about = "engine"
            sent = []
            responses = iter([None, "engine", "engine", "MESSAGE Transposition table full: 0.0%"])

            def send(self, line, deadline):
                self.sent.append(line)

            def read(self, deadline):
                item = next(self.responses)
                if item is None:
                    raise Empty
                return item

        f = Fixture()
        Engine.fence(f, now()+1_000_000_000)
        self.assertEqual(f.sent, ["ABOUT", "ABOUT", "YXSHOWHASHUSAGE"])


if __name__ == "__main__":
    unittest.main()
