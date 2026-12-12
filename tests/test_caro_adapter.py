"""Caro regression fixtures, an independent ray oracle, and exhaustive replies."""
from itertools import product
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import caro_adapter as ca
import caro_match as match

SPEC = json.loads((ROOT / "openings/caro-probe.json").read_text())
CASES = {entry["id"]: entry["moves"] for entry in SPEC["openings"]}
CELLS = {(x, y) for x in range(15) for y in range(15)}


def transform(xy, symmetry):
    x, y = xy
    if symmetry >= 4:
        x = 14-x
    for _ in range(symmetry % 4):
        x, y = 14-y, x
    return [x, y]


def wins(own, foe):
    """Independent ray walk over every empty square (no five-cell masks)."""
    output = set()
    for x, y in CELLS - own - foe:
        for dx, dy in ((1, 0), (0, 1), (1, 1), (-1, 1)):
            n = 1
            blocks = 0
            for d in (1, -1):
                a, b = x + dx*d, y + dy*d
                while (a, b) in own:
                    n += 1
                    a += dx*d
                    b += dy*d
                blocks += (a, b) in foe
            if n == 5 and blocks != 2:
                output.add((x, y))
                break
    return output


def sides(history):
    points = list(map(tuple, history))
    return set(points[len(points) % 2::2]), set(points[1-len(points) % 2::2])


def pick(name, xy, policy="forced"):
    return ca.decide(CASES[name], xy, policy)


class CaroAdapterTests(unittest.TestCase):
    def test_fixture_identity(self):
        self.assertEqual(len(match.fixtures(SPEC, "probe")), 12)
        self.assertEqual(len(ca.WINDOWS), 572)
        self.assertEqual(len(set(ca.WINDOWS)), 572)
        for changed in (dict(SPEC, rule="standard"), dict(SPEC, rule="caro"),
                        dict(SPEC, size=19), dict(SPEC, extra=True),
                        dict(SPEC, openings=SPEC["openings"] * 2)):
            with self.assertRaises(ValueError):
                match.fixtures(changed, "probe")

    def test_capped_move_is_legal_but_play_continues(self):
        decision = pick("capped-gap", [6, 7])
        self.assertFalse(decision["override"])
        self.assertEqual(decision["placed"], dict(win=False, capped_five=True, overline=False))
        self.assertEqual(decision["winning_moves"], [])
        ca.position(CASES["after-capped-five"])
        # The same point as the opponent's fictitious immediate threat
        # must not be treated as a mandatory defence.
        rev = CASES["capped-gap"] + [[1, 1]]
        row = ca.decide(rev, [6, 7], "forced")
        self.assertTrue(row["proposal_opponent"]["capped_five"])
        self.assertEqual(row["enemy_wins"], [])

    def test_both_endpoints_and_length(self):
        edge = pick("board-edge", [1, 1])
        self.assertEqual(edge["xy"], [4, 7])
        self.assertTrue(edge["placed"]["win"])
        long = pick("overline-gap", [6, 7])
        self.assertTrue(long["placed"]["overline"])
        self.assertFalse(long["placed"]["win"])
        ca.position(CASES["overline-gap"] + [[6, 7]])
        own = [[x, 7] for x in (4, 5, 6, 8, 9)] + [[7, y] for y in (4, 5, 6, 8)]
        foe = [[x, 0] for x in (0, 3, 6, 9, 12)] + [[x, 14] for x in (0, 4, 8, 13)]
        history = [p for pair in zip(own, foe) for p in pair]
        flags = ca.decide(history, [7, 7], "forced")["placed"]
        self.assertEqual(flags, dict(win=True, capped_five=False, overline=True))

    def test_no_standard_auto_win(self):
        d = pick("false-win-must-defend", [6, 7])
        self.assertTrue(d["proposal_self"]["capped_five"])
        self.assertEqual(d["reason"], "parry")
        self.assertEqual(d["parries"], [[3, 5], [3, 6]])
        self.assertIn(d["xy"], d["parries"])
        d = pick("live-and-capped", [6, 7])
        self.assertTrue(d["proposal_self"]["capped_five"])
        self.assertEqual(d["winning_moves"], [[4, 8]])
        self.assertEqual(d["xy"], [4, 8])

    def test_parry_intersection_per_line(self):
        # Same gap, two winning axes: only occupying the gap stops both.
        d = pick("same-gap-two-lines", [8, 7])
        self.assertEqual(d["enemy_wins"], [[5, 7]])
        self.assertEqual(d["parries"], [[5, 7]])
        # One gap, two valid defences: retain either legal proposal.
        for xy in ([5, 7], [8, 7]):
            d = pick("gap-or-outer-cap", xy)
            self.assertEqual(d["parries"], [[5, 7], [8, 7]])
            self.assertFalse(d["override"])

    def test_shared_cap_all_symmetries_both_colors(self):
        for swap, symmetry in product((False, True), range(8)):
            h = ([[1, 1]] if swap else []) + CASES["unique-shared-cap"]
            hist = [transform(p, symmetry) for p in h]
            for gap in ([5, 7], [8, 4]):
                d = ca.decide(hist, transform(gap, symmetry), "forced")
                self.assertTrue(d["override"])
                self.assertEqual(d["parries"], [transform([8, 7], symmetry)])
                self.assertEqual(d["xy"], transform([8, 7], symmetry))
                mine, other = sides(hist)
                self.assertFalse(wins(other, mine | {tuple(d["xy"])}))

    def test_no_parry_does_not_adjudicate(self):
        row = pick("no-parry", [4, 7])
        self.assertEqual(row["reason"], "no-parry")
        self.assertEqual(row["parries"], [])
        self.assertFalse(row["placed"]["win"])
        self.assertFalse(row["override"])
        d = ca.decide(CASES["no-parry"] + [row["xy"]], [9, 7], "forced")
        self.assertTrue(d["placed"]["win"])

    def test_proved_fork_and_outer_cap_refutation(self):
        normal = pick("real-fork", [1, 1])
        self.assertEqual(normal["xy"], [1, 1])
        fork = pick("real-fork", [1, 1], "fork3")
        self.assertEqual(fork["fork3"], [[7, 7]])
        self.assertEqual(fork["xy"], [7, 7])
        self.assertFalse(fork["placed"]["win"])
        false = pick("false-fork", [1, 1], "fork3")
        self.assertEqual(false["fork3"], [])
        self.assertEqual(false["xy"], [1, 1])
        # White filling either apparent completion caps the other at both ends.
        for response in ([4, 7], [9, 7]):
            d = ca.decide(CASES["false-fork"] + [[7, 7]], response, "forced")
            self.assertEqual(d["parries"], [[4, 7], [9, 7]])
        # Do not threaten a fork when the opponent can finish first.
        h = [[5, 7], [0, 0], [6, 7], [1, 0], [8, 7], [2, 0], [14, 14], [3, 0]]
        d = ca.decide(h, [7, 7], "fork3")
        self.assertEqual(d["xy"], [4, 0])
        self.assertEqual(d["fork3"], [])

    def test_full_reply_cross_check(self):
        for name, h in CASES.items():
            mine, other = sides(h)
            empty = CELLS - mine - other
            d = ca.decide(h, list(min(empty)), "fork3")
            self.assertEqual(wins(mine, other), set(map(tuple, d["winning_moves"])), name)
            self.assertEqual(wins(other, mine), set(map(tuple, d["enemy_wins"])), name)
            if d["enemy_wins"]:
                # Enumerate every move and recheck every remaining opponent cell.
                safe = {p for p in empty if not wins(other, mine | {p})}
                self.assertEqual(safe, set(map(tuple, d["parries"])), name)
            for first in map(tuple, d["fork3"]):
                self.assertFalse(wins(other, mine | {first}))
                for reply in empty - {first}:
                    self.assertTrue(wins(mine | {first}, other | {reply}), (name, first, reply))

    def test_exhaustive_short_line(self):
        # Each of seven positions is the proposed stone, the other six
        # independently empty, friendly or hostile. Cover both edge and interior.
        for start, gap in product((0, 4), range(7)):
            for colors in product(range(3), repeat=6):
                xs = [start + i for i in range(7) if i != gap]
                line = dict(zip(xs, colors))
                a = sum(ca._at(x, 7) for x in xs if line[x] == 1)
                b = sum(ca._at(x, 7) for x in xs if line[x] == 2)
                x = start + gap
                low = high = x
                while line.get(low - 1) == 1:
                    low -= 1
                while line.get(high + 1) == 1:
                    high += 1
                blocked = line.get(low - 1) == line.get(high + 1) == 2
                expected = high - low + 1 == 5 and not blocked
                flags = ca._classify(a, b, ca._at(x, 7))
                self.assertEqual(flags["win"], expected, (line, x))

    def test_refuse_invalid_or_post_terminal(self):
        for p in ([True, 0], [1.0, 0], [15, 0], [-1, -1], [1], [1, 2, 3], (1, 2), None):
            with self.assertRaises(ValueError):
                ca.decide([], p, "forced")
        with self.assertRaises(ValueError):
            ca.decide([[2, 2]], [2, 2], "forced")
        with self.assertRaises(ValueError):
            ca.decide([[2, 2], [2, 2]], [1, 1], "forced")
        with self.assertRaises(ValueError):
            ca.decide(CASES["board-edge"] + [[4, 7]], [1, 1], "forced")
        with self.assertRaises(ValueError):
            ca.decide([], [7, 7], "standard")
        groups = [[], []]
        for x, y in sorted(CELLS):
            groups[int((x + 2*y) % 4 >= 2)].append([x, y])
        h = [p for pair in zip(*groups) for p in pair]
        self.assertEqual(len(h), 224)
        d = ca.decide(h, groups[0][-1], "fork3")
        self.assertFalse(d["placed"]["win"])
        with self.assertRaises(ValueError):
            ca.decide(h + [d["xy"]], [7, 7], "forced")


if __name__ == "__main__":
    unittest.main()
