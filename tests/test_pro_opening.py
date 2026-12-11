import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from pro_opening import ProReferee, replay


def plies(black, white):
    items = []
    for i, m in enumerate(black):
        items.append([*m, 1])
        if i < len(white):
            items.append([*white[i], 2])
    return items


class ProOpeningTest(unittest.TestCase):
    def test_exhaustive_third_square(self):
        for name, minimum in [("pro", 3), ("long-pro", 4)]:
            for x in range(15):
                for y in range(15):
                    g = replay(name, [[7,7,1],[0,0,2]])
                    allowed = max(abs(x-7),abs(y-7)) >= minimum and (x,y) != (0,0)
                    if allowed:
                        g.play(x,y,1)
                        self.assertEqual(g.turn,2)
                    else:
                        old = g.history
                        with self.assertRaises(ValueError):
                            g.play(x,y,1)
                        self.assertEqual(g.history,old)

    def test_white_not_limited(self):
        for x in range(15):
            for y in range(15):
                if (x,y) != (7,7):
                    replay("long-pro",[[7,7,1],[x,y,2]])

    def test_later_moves_unrestricted(self):
        g = replay("long-pro",[[7,7,1],[0,0,2],[11,7,1],[7,8,2],[6,7,1]])
        self.assertEqual((g.turn,len(g.history)), (2,5))

    def test_validation_and_bounds(self):
        for variant, moves in [
            ("unknown", []), ("pro", {}), ("pro", [[7,7]]),
            ("pro", [[7,7,True]]), ("pro", [[7,7,2]]), ("pro", [[5,5,1]]),
            ("pro", [[7,7,1],[7,7,2]]), ("pro", [[7,7,1],[0,False,2]]),
            ("pro", [[7,7,1],[-1,2,2]]), ("pro", [[7,7,1],[7,15,2]])]:
            with self.assertRaises(ValueError):
                replay(variant, moves)

    def test_exact_five_only_both_colors(self):
        black = [(7,7),(1,2),(2,2),(4,2),(5,2),(6,2),(3,2)]
        white = [(0,0),(2,0),(4,0),(6,0),(8,0),(10,0)]
        for name in ["pro","long-pro"]:
            g = replay(name, plies(black, white))   # bridged six, no earlier five
            self.assertFalse(g.done)
            g = replay(name, plies(black[:4]+[(3,2),(5,2)],white[:5]))
            self.assertEqual(g.winner,1)
            with self.assertRaises(ValueError): g.play(10,12,2)
            h = replay(name, plies([(7,7),(0,0),(2,0),(4,0),(6,0)],
                                   [(0,12),(1,12),(2,12),(3,12),(4,12)]))
            self.assertEqual(h.winner,2)
            self.assertIsNone(h.turn)

    def test_draw(self):
        # Pattern has maximal line length <=2 in every direction; no ordering
        # can remove a win. The center is black and color counts are 113/112.
        black, white = [], []
        for x in range(15):
            for y in range(15):
                (black if (x+2*y)%4<2 else white).append((x,y))
        black.remove((7,7)); black.insert(0,(7,7))
        for name in ["pro","long-pro"]:
            g = replay(name, plies(black,white))
            self.assertEqual((g.winner,g.turn,len(g.history)), (0,None,225))


if __name__ == "__main__":
    unittest.main()
