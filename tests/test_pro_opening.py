"""Offline geometric and transcript checks. No engine/network required."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pro_probe", ROOT / "tools/check_pro.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
C = (7, 7)


class ProChecks(unittest.TestCase):
    def test_wire(self):
        self.assertEqual(probe.position([C]), "BOARD\n7,7,2\nDONE")
        self.assertEqual(probe.position([C], "YXPRO"), "YXBOARD\n7,7,2\nDONE\nYXPRO")
        self.assertEqual(probe.position([C, (7, 6)], "YXLONGPRO"),
                         "YXBOARD\n7,7,1\n7,6,2\nDONE\nYXLONGPRO")
        self.assertEqual(probe.coord("14,0"), (14, 0))
        for bad in ("15,0", "0,-1", "07,8", "8,7,1", "11, 9", "SWAP", "3,0 8,7"):
            with self.assertRaises(ValueError):
                probe.coord(bad)

    def test_full_square_not_manhattan(self):
        # Independent 5x5 and 7x7 exclusion squares, including all diagonals.
        for cmd, edge in (("YXPRO", 2), ("YXLONGPRO", 3)):
            for x in range(15):
                for y in range(15):
                    b = (x, y)
                    w = (0, 0) if b != (0, 0) else (0, 1)
                    inside = 7 - edge <= x <= 7 + edge and 7 - edge <= y <= 7 + edge
                    for moves, line in (([C], [w, b]), ([C, w], [b])):
                        if inside:
                            with self.assertRaises(ValueError):
                                probe.verify(moves, cmd, line[0], [line])
                        else:
                            self.assertEqual(probe.verify(moves, cmd, line[0], [line]), 1)

    def test_incomplete_and_illegal(self):
        w, b = (1, 1), (11, 8)
        for moves, cmd, answer, pvs in (
            ([], "YXPRO", w, [[w, b]]),
            ([(6, 7)], "YXPRO", w, [[w, b]]),
            ([C, w, b], "YXPRO", w, [[w]]),
            ([C], "LONGPRO", w, [[w, b]]),
            ([C], "YXPRO", w, []),
            ([C], "YXPRO", w, [[]]),
            ([C], "YXPRO", w, [[w]]),
            ([C], "YXPRO", b, [[w, b]]),
            ([C], "YXPRO", w, [[w, w]]),
            ([C], "YXPRO", w, [[w, b, C]]),
            ([C], "YXPRO", w, [[w, (7, 9)], [w, b]]),
            ([C, w], "YXLONGPRO", b, [[(7, 10)], [b]]),
            ([C, w], "YXLONGPRO", (15, 0), [[(15, 0)]]),
        ):
            with self.assertRaises(ValueError):
                probe.verify(moves, cmd, answer, pvs)
        self.assertEqual(probe.verify([C], "BOARD", w, [[w, (8, 7)]]), 1)

    def test_recorded_probes_are_not_games(self):
        result = json.loads((ROOT / "analysis/pro-opening-probe.json").read_text())
        self.assertEqual(result["kind"], "opening-probe")
        self.assertEqual(result["games"], 0)
        self.assertIs(result["qualification"], False)
        self.assertEqual(result["stock_w2"], result["candidate_w2_off"])
        self.assertEqual(result["rejections"], 7)
        self.assertTrue(result["ordinary_after_pro"]["central_reply_seen"])
        self.assertEqual(result["depth"], 10)
        for trace in ("stock_w2", "candidate_w2_off", "YXPRO", "YXLONGPRO"):
            self.assertEqual(len(result[trace]["pv_b3"]), 9)
            self.assertEqual(result[trace]["checked"], 9)
        self.assertTrue(all(5 <= x <= 9 and 5 <= y <= 9 for x, y in result["stock_w2"]["pv_b3"]))
        grid = {(x, y) for x in range(15) for y in range(15)} - {C}
        for cmd, edge in (("YXPRO", 2), ("YXLONGPRO", 3)):
            forbidden = {(x, y) for x in range(7-edge, 8+edge) for y in range(7-edge, 8+edge)}
            self.assertIn(tuple(result[cmd]["move"]), grid)
            for point in result[cmd]["pv_b3"]:
                self.assertIn(tuple(point), grid - forbidden)
            self.assertNotEqual(result[cmd]["pv_b3"][-1], result[cmd]["move"])
            summary = result["root_replies"][cmd]
            pairs = summary["reply_pairs"]
            self.assertEqual(summary["minimum_distance"], edge + 1)
            self.assertEqual(summary["legal_b3"], 224)
            self.assertEqual(len(pairs), 224)
            self.assertEqual({tuple(w) for w, _ in pairs}, grid)
            for w, b in pairs:
                self.assertNotEqual(w, b)
                self.assertIn(tuple(b), grid - forbidden)


if __name__ == "__main__":
    unittest.main()
