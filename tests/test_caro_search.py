import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import verify_caro_proof as v
import verify_caro_search as s


class CaroSearchTests(unittest.TestCase):
    def test_exact_all_replies_both_colors(self):
        total = 0
        for name,row in s.fixtures(transforms=True).items():
            if "draw" not in row:
                continue
            table = s.verify_fixture(row)
            self.assertIn(len(table),(5,6))
            a,b = v.position(row["moves"])
            self.assertFalse(v.winning(a,b),name)
            safe = {v.INDEX[p] for p in v.bits(s.available(a,b))}
            self.assertEqual(safe,{v.as_id(row["draw"]),v.as_id(row["loses"])},name)
            self.assertTrue(s.forcing(*v.position(row["moves"]+[row["loses"]]),3))
            total += 1
        self.assertEqual(total,32)

    def test_quiet_and_false_five(self):
        counts = {3:0,5:0}
        for row in s.fixtures(transforms=True).values():
            if "plies" in row:
                s.verify_fixture(row)
                a,b = v.position(row["moves"])
                self.assertFalse(v.winning(a,b) or v.winning(b,a))
                counts[row["plies"]] += 1
        self.assertEqual(counts,{3:16,5:16})

    def test_unique_draw_wrong_claim(self):
        row = next(iter(s.fixtures().values()))
        bad = copy.deepcopy(row)
        bad["draw"],bad["loses"] = bad["loses"],bad["draw"]
        with self.assertRaises(ValueError):
            s.verify_fixture(bad)

    def test_reject_false_wdl(self):
        row = next(iter(s.fixtures().values()))
        good,bad = v.as_id(row["draw"]),v.as_id(row["loses"])
        stale = dict(point=bad,seed=good,guard=good,reason="parry",work=3,plies=0,
                     proof=None,mode="exact",nodes=99,depth=6,stop="ok",guard_status="open",
                     screen=[[good,1,"open",None],[bad,1,"open",None]],wdl=0)
        with self.assertRaises(ValueError):
            s.verify(row, stale)
        stale.update(point=good,wdl=1)
        with self.assertRaises(ValueError):
            s.verify(row, stale)
        stale.update(mode="selective",depth=3,wdl=0)
        with self.assertRaises(ValueError):
            s.verify(row, stale)

    def test_random_small_endings(self):
        rows = list(s.random_endings())
        self.assertEqual(len(rows),20)
        for n,row in enumerate(rows):
            self.assertEqual(len(s.outcomes(row["moves"])),n%5+1)

    def test_bounds_and_history(self):
        with self.assertRaises(ValueError):
            s.outcomes([[7,7]])
        with self.assertRaises(ValueError):
            v.position([[0,0],[0,0]])
        self.assertEqual(len(s.SPANS),572)


if __name__ == "__main__":
    unittest.main()
