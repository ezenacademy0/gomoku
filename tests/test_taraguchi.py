import itertools
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from taraguchi import Taraguchi10, replay


def to_four():
    g = Taraguchi10()
    for i,p in enumerate(((7,7),(8,7),(9,7),(10,7))):
        if i: g.apply(g.actor,"keep")
        g.apply(g.actor,"place",p)
    return g


class TaraguchiTest(unittest.TestCase):
    def test_all_32_swap_sequences(self):
        points=[(7,7),(8,7),(9,7),(10,7),(11,7),(14,14)]
        for flags in itertools.product([False,True],repeat=5):
            g = Taraguchi10()
            black,white = "A","B"
            for i,p in enumerate(points):
                if i:
                    decision_actor = white if i%2 else black
                    self.assertEqual(g.actor,decision_actor)
                    g.apply(decision_actor,"swap" if flags[i-1] else "keep")
                    if flags[i-1]:
                        black,white=white,black
                expected = white if i%2 else black
                self.assertEqual(g.actor,expected)
                g.apply(expected,"place",p)
            self.assertIsNone(g.actor)
            self.assertEqual(g.final_colors,{1:black,2:white})
            self.assertEqual(g.moves, tuple((*p,1+i%2) for i,p in enumerate(points)))
            with self.assertRaises(ValueError): g.apply(white,"swap")

    def test_region_sizes_and_invalid_events_are_atomic(self):
        g=Taraguchi10()
        for i,p in enumerate([(7,7),(6,6),(5,5),(4,4),(3,3),(0,0)]):
            if i: g.apply(g.actor,"keep")
            original=(g.log,g.phase,g.moves,g.actor)
            if i<5:
                with self.assertRaises(ValueError):
                    g.apply(g.actor,"place",(6-i,6-i))
            with self.assertRaises(ValueError):
                g.apply("A" if g.actor=="B" else "B","place",p)
            with self.assertRaises(ValueError): g.apply(g.actor,"swap")
            if i:
                with self.assertRaises(ValueError): g.apply(g.actor,"place",(7,7))
            self.assertEqual((g.log,g.phase,g.moves,g.actor),original)
            g.apply(g.actor,"place",p)

    def test_ten_offers_and_white_selects_and_moves(self):
        g=to_four()
        points=[(x,3) for x in range(10)]
        snapshot=(g.moves,g.log,g.phase,g.actor,g.offers)
        for bad in (points[:9], points+[(12,3)], points[:-1]+[(0,3)],
                    points[:-1]+[(7,7)], points[:-1]+[(0,11)],  # horizontal reflection
                    points[:-1]+[(-1,0)]):
            with self.assertRaises(ValueError): g.apply(g.actor,"offer10",bad)
            self.assertEqual((g.moves,g.log,g.phase,g.actor,g.offers),snapshot)
        black=g.black; white=g.white
        g.apply(black,"offer10",points)
        self.assertEqual(len(g.board),4)
        self.assertEqual(g.actor,white)
        with self.assertRaises(ValueError): g.apply(black,"select",points[0])
        with self.assertRaises(ValueError): g.apply(white,"swap")
        with self.assertRaises(ValueError): g.apply(white,"select",(14,14))
        g.apply(white,"select",points[0])
        self.assertEqual(g.moves[-1],(*points[0],1))
        self.assertEqual(g.actor,white)
        with self.assertRaises(ValueError): g.apply(white,"swap")
        g.apply(white,"place",points[1])  # rejected fifth candidates remain empty
        self.assertEqual(g.moves[-1],(*points[1],2))
        self.assertEqual(g.final_colors,{1:black,2:white})

    def test_no_offer_after_fourth_swap(self):
        g=to_four(); g.apply(g.actor,"swap")
        with self.assertRaises(ValueError): g.apply(g.actor,"offer10",[(x,3) for x in range(10)])
        g.apply(g.actor,"place",(11,7))
        self.assertEqual(g.actor,g.white)
        g.apply(g.actor,"swap")
        g.apply(g.actor,"place",(1,1))
        self.assertEqual(g.phase,"done")

    def test_opening_records_replay(self):
        g = to_four()
        h = replay([[p,a,d] for p,a,d,_ in g.log])
        self.assertEqual((h.phase,h.actor,h.moves),(g.phase,g.actor,g.moves))
        with self.assertRaisesRegex(ValueError,"event 1"): replay([["B","swap"]])
        with self.assertRaises(ValueError): replay({"A":"center"})


if __name__ == "__main__":
    unittest.main()
