"""Independent toy minimax and adversarial certificates for the Caro search."""
from functools import lru_cache
import json
from pathlib import Path
import random
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import verify_caro_proof as v

CASES = {item["id"]:item for item in json.loads(
    (ROOT / "openings/caro-proof.json").read_text())["openings"]}


def ray_wins(own, enemy):
    """Tuple-based oracle with no bit offsets, masks or endpoint shortcuts."""
    points = [(i%15, i//15) for i in range(225)]
    a = {points[v.INDEX[b]] for b in v.bits(own)}
    b = {points[v.INDEX[k]] for k in v.bits(enemy)}
    result = 0
    for p, (x, y) in enumerate(points):
        if (x, y) in a or (x, y) in b:
            continue
        for dx, dy in ((0, 1), (1, 0), (1, 1), (1, -1)):
            run, caps = 1, 0
            for sign in (-1, 1):
                i, j = x+sign*dx, y+sign*dy
                while (i, j) in a:
                    run += 1
                    i, j = i+sign*dx, j+sign*dy
                caps += (i, j) in b
            if run == 5 and caps != 2:
                result |= v.bit(p)
                break
    return result


@lru_cache(maxsize=4096)
def vcf(own, enemy, depth):
    """Try all coordinates, not seed windows. Restrict only to forcing attacks."""
    if v.winning(own, enemy):
        return True
    if depth < 3:
        return False
    empty = v.ALL & ~(own | enemy)
    for a in v.bits(empty):
        placed = own | a
        if not v.winning(placed, enemy) or v.winning(enemy, placed):
            continue
        replies = empty ^ a
        if replies and all(v.winning(placed, enemy | b) or
                           (depth >= 5 and vcf(placed, enemy | b, depth - 2))
                           for b in v.bits(replies)):
            return True
    return False


def force(a, defenses, next_node):
    return [a, [[r, next_node] for r in defenses]]


# Explicit attack witnesses, independent of C++ move ordering.
FIVE = force(111, [113, 114], [126, []])
CHECK = [111, [[113, [126, []]], [114, [66, []]]]]
SEVEN = force(111, [113, 114], force(126, [141, 156], [128, []]))
NINE = force(111, [113, 114], force(126, [141, 156],
             force(128, [130, 131], [144, []])))


class CaroProofTests(unittest.TestCase):
    def test_ray_bitplanes(self):
        rng = random.Random(151597)
        boards = [v.position(x["moves"]) for x in CASES.values()]
        for density in (0, 16, 55, 100, 150, 196, 222):
            for _ in range(10):
                stone = rng.sample(v.P, density)
                boards.append((sum(stone[::2]), sum(stone[1::2])))
        for a, b in boards:
            self.assertEqual(v.winning(a,b), ray_wins(a,b))
            self.assertEqual(v.winning(b,a), ray_wins(b,a))

    def test_certificate_depth_and_minimal_forcing_length(self):
        for name, witness in (("two-replies-five", FIVE), ("countercheck-five", CHECK),
                              ("two-bridges-seven", SEVEN), ("three-bridges-nine", NINE)):
            case = CASES[name]
            moves, length = case["moves"], case["plies"]
            summary = v.verify(moves, witness)
            self.assertEqual(summary["plies"], length, name)
            self.assertEqual(summary["continued_replies"], 2**((length-1)//2) - 2)
            self.assertEqual(summary["replies"],
                             summary["continued_replies"] + summary["immediate_replies"])
            self.assertFalse(vcf(*v.position(moves), length-2), name)
            with self.assertRaises(ValueError):
                v.verify(moves, witness, max_plies=length-2)

    def test_earlier_bridge_shortcut_is_not_seven_or_nine(self):
        # Both original diagrams admitted the same faster diagonal (8,7) then (7,6).
        fast = force(113, [111,114], [97, []])
        for name, last in (("two-bridges-seven", [2,12]), ("three-bridges-nine", [0,10])):
            old = CASES[name]["moves"][:-1] + [last]
            self.assertEqual(v.verify(old, fast)["plies"], 5)
            self.assertFalse(vcf(*v.position(old), 3))
            with self.assertRaises(ValueError):
                v.verify(CASES[name]["moves"], fast)

    def test_only_cap_refutes(self):
        h = CASES["outer-cap-refutes"]["moves"]
        # Blocking at the gap loses, but the outer cap creates an unanswerable
        # counter-four. Checking only the gap would invent a proof.
        a, b = v.position(h)
        self.assertTrue(vcf(a | v.bit(111), b | v.bit(113), 3))
        self.assertFalse(vcf(a | v.bit(111), b | v.bit(114), 7))
        self.assertFalse(vcf(a, b, 9))
        for forged in (FIVE, [111, [[113, [126, []]]]]):
            with self.assertRaises(ValueError):
                v.verify(h, forged)

    def test_countercheck_and_defender_priority(self):
        with self.assertRaises(ValueError):
            v.verify(CASES["countercheck-five"]["moves"], FIVE)
        with self.assertRaises(ValueError):
            v.verify(CASES["defender-ends-first"]["moves"], FIVE)
        self.assertFalse(vcf(*v.position(CASES["defender-ends-first"]["moves"]), 9))

    def test_exact_cross_and_walls(self):
        ok = CASES["overline-cross-wins"]["moves"]
        dead = CASES["overline-cross-capped"]["moves"]
        self.assertEqual(v.verify(ok, [112, []])["plies"], 1)
        self.assertFalse(v.winning(*v.position(dead)) & v.bit(112))
        self.assertEqual(v.verify(CASES["edge-not-enemy"]["moves"], [107, []])["plies"], 1)
        with self.assertRaises(ValueError):
            v.position(ok + [[7,7]])
        v.position(dead + [[7,7]])

    def test_tampered_proof_or_history(self):
        h = CASES["two-replies-five"]["moves"]
        for node in ([111, []], [111, [[113, [126, []]]]], [111, [[114, [126, []]]]],
                     [111, [[113, [126, []]], [113, [126, []]]]],
                     [111, [[113, [111, []]], [114, [126, []]]]],
                     [111, [[113, [126, []]], [112, [126, []]]]],
                     [25, []], [True, []], [225, []], [-1, []], [111], None):
            with self.assertRaises(ValueError):
                v.verify(h, node)
        for bad in (h+[h[-1]], h+[[True,7]], h+[[1,-1]], h+[[15,7]], None):
            with self.assertRaises(ValueError):
                v.verify(bad, FIVE)


if __name__ == "__main__":
    unittest.main()
