"""Hand-constructed and symmetry-tested adjudication positions for RIF 9."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from renju_referee import classify, judge_move


def position(black=(), white=()):
    grid = [[0]*15 for _ in range(15)]
    for group, color in ((black, 1), (white, 2)):
        for x,y in group:
            assert grid[y][x] == 0
            grid[y][x] = color
    return grid


class RenjuRefereeTests(unittest.TestCase):
    def check(self, black, white, move, color, result):
        # Eight rotations/reflections of each position.
        for flip in (False, True):
            for rot in range(4):
                def transform(p):
                    x, y = p
                    if flip:
                        x = 14-x
                    for _ in range(rot):
                        x, y = 14-y, x
                    return x, y
                b = position(map(transform,black),map(transform,white))
                orig = [row[:] for row in b]
                self.assertEqual(classify(b,*transform(move),color), result)
                self.assertEqual(b,orig)

    def test_empty_occupied_and_bounds(self):
        b = position([(7,7)])
        self.assertEqual(judge_move(b, 7, 7, 2), "illegal")
        self.assertEqual(judge_move(b, 3, 3, 1), "continue")
        self.assertEqual(classify(b, -1, 0, 1), "out_of_bounds")
        self.assertRaises(ValueError, classify, b, 0, 0, 3)

    def test_overline_differs_by_color(self):
        a = [(i,7) for i in (3,4,5,6,8)]
        self.check(a, [], (7,7), 1, "overline")
        self.check([], a, (7,7), 2, "win")

    def test_exact_five_precedes_overline(self):
        a = [(i,7) for i in (3,4,5,6,8)] + [(7,y) for y in (4,5,6,8)]
        self.check(a, [], (7,7), 1, "win")

    def test_open_four_has_two_ends_but_is_one_four(self):
        self.check([(5,7),(6,7),(8,7)], [], (7,7), 1, "legal")

    def test_double_four_cross_and_one_axis(self):
        self.check([(5,7),(6,7),(8,7),(7,5),(7,6),(7,8)], [], (7,7), 1, "double_four")
        # XX.XX.XX contains two distinct four-stone subsets sharing this move.
        self.check([(3,7),(4,7),(6,7),(9,7),(10,7)], [], (7,7), 1, "double_four")

    def test_double_three_and_blocked_fake(self):
        a = [(6,7),(8,7),(7,6),(7,8)]
        self.check(a, [], (7,7), 1, "double_three")
        self.check(a, [(5,7)], (7,7), 1, "legal")

    def test_fake_three_extension_would_overline(self):
        a = [(6,7),(8,7),(7,6),(7,8)] + [(9,y) for y in (4,5,6,8,9)]
        # Left extension cannot produce two empty ends; right (9,7)
        # makes an overline vertically, so only the vertical three is real.
        self.check(a, [(4,7)], (7,7), 1, "legal")

    def test_fake_three_extension_itself_creates_forbidden_double_three(self):
        a = [(6,7),(8,7),(7,6),(7,8),(9,6),(9,8),(8,6),(10,8)]
        b = position(a + [(7,7)], [(4,7)])
        self.assertEqual(classify(b,9,7,1), "double_three")
        self.check(a, [(4,7)], (7,7), 1, "legal")

    def test_edge_is_not_an_open_end(self):
        self.check([(0,7),(1,7),(2,6),(2,8)], [], (2,7), 1, "legal")


if __name__ == "__main__":
    unittest.main()
