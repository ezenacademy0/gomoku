"""Reconstruct both Swap2 policy screens offline without trusting their summaries."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
try:
    import swap2_offer as policy
    import check_swap2_offers as experiment
finally:
    sys.path.pop(0)


def rows(name):
    return [json.loads(line) for line in (ROOT / "analysis" / name).read_text().splitlines()]


def triple(item):
    return tuple(map(tuple, item))


class TestSwap2(unittest.TestCase):
    def test_generated_legal(self):
        for seed in range(10):
            rng = policy.Random(seed)
            for i in range(40):
                a, w, b = policy.generate(rng)
                self.assertEqual(len({a, w, b}), 3)
                self.assertTrue(all(0 <= x < 15 and 0 <= y < 15 for x, y in (a, w, b)))
                self.assertGreaterEqual(max(abs(a[0]-b[0]), abs(a[1]-b[1])), 3)
        self.assertFalse(policy.legal(((1, 1), (2, 3), (1, 1))))
        self.assertFalse(policy.legal(((1, 1), (1, 3), (-1, 1))))
        with self.assertRaises(ValueError):
            policy.select(0, lambda tri, d: ((0, 0), [1]*4))
        with self.assertRaises(ValueError):
            policy.propose(None, None, 0, 20001)
        self.assertEqual(policy.risk([1000, -1, 2, -3, 4]), 30)

    def test_generated_selection(self):
        data = rows("swap2-offer.jsonl")
        self.assertEqual(len(data), 29)
        self.assertEqual(data[0]["seeds"], experiment.SEEDS)
        self.assertEqual(data[0]["games"], 0)
        self.assertIs(data[0]["qualification"], False)
        self.assertEqual(data[0]["grade"], 18)
        self.assertEqual(data[0]["select"], [[40, 8], [10, 11], [3, 14]])
        for idx, entry in enumerate(data[1:10]):
            self.assertEqual((entry["kind"], entry["idx"], entry["seed"]),
                             ("proposal", idx, experiment.SEEDS[idx]))
            self.assertTrue(0 < entry["elapsed_ms"] < 20000)
            table = {}
            for stage, (count, depth) in zip(entry["stages"], ((40, 8), (10, 11), (3, 14))):
                self.assertEqual(len(stage), count)
                for value, cells, scores in stage:
                    self.assertEqual(len(scores), 4)
                    self.assertEqual(value, sum(x*x for x in scores))
                    self.assertTrue(policy.legal(triple(cells)))
                    table[triple(cells), depth] = scores
            def lookup(cells, d):
                return None, [0]*(d-5) + table.pop((cells, d))
            chosen, stages = policy.select(entry["seed"], lookup)
            self.assertFalse(table)
            self.assertEqual(chosen, triple(entry["move"]))
            self.assertEqual(json.loads(json.dumps(stages)), entry["stages"])
        for i, r in enumerate(data[10:28]):
            self.assertEqual(r["source"], "stock" if i < 9 else "policy")
            self.assertEqual(r["idx"], i % 9)
            if i >= 9:
                self.assertEqual(data[1 + i % 9]["move"], r["move"])
            self.assertEqual(r["score"], r["trace"][-1])
            self.assertEqual(len(r["trace"]), 17)
            self.assertNotIn(r["reply"], r["move"])
        self.assertEqual(data[-1], {"kind": "summary", **experiment.summary(data[10:28])})
        self.assertEqual(data[-1]["stock"]["sum_abs"], 187)
        self.assertEqual(data[-1]["policy"]["sum_abs"], 192)

    def test_stock_pool_and_ranker(self):
        d18, d20 = rows("swap2-offer.jsonl"), rows("swap2-book.jsonl")
        self.assertEqual(len(d20), 12)
        self.assertEqual(d20[0]["games"], 0)
        self.assertIs(d20[0]["qualification"], False)
        self.assertEqual(d20[0]["grade"], 20)
        self.assertEqual(d18[0]["hashes"], d20[0]["hashes"])
        pool = [r["move"] for r in d18[10:19]]
        fingerprint = sha256(json.dumps(pool, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(fingerprint, "08dace9e5cf8b41f3974abedacccbe886c6c82d40d6aa5dbf885603d3f4fa04b")
        self.assertEqual(d20[0]["hashes"]["opening.cpp"], experiment.NATIVE_SOURCE)
        self.assertTrue(0 < d20[1]["elapsed_ms"] < 20000)
        self.assertEqual(len(d20[1]["cases"]), 9)
        ranking, grades = [], []
        for i, (slot, test) in enumerate(zip(d20[1]["cases"], d20[2:11])):
            self.assertEqual(slot["idx"], i)
            self.assertEqual(test["idx"], i)
            self.assertEqual(pool[i], test["move"])
            self.assertEqual(pool[i], slot["move"])
            self.assertTrue(policy.legal(triple(pool[i])))
            self.assertNotIn(test["reply"], pool[i])
            self.assertNotIn(slot["reply"], pool[i])
            self.assertEqual(len(slot["trace"]), 13)
            self.assertEqual(len(test["trace"]), 19)
            self.assertEqual(slot["trace"], test["trace"][:13])
            self.assertEqual(d18[i+10]["trace"], test["trace"][:17])
            score = sum(v*v for v in slot["trace"][-4:])
            self.assertEqual(slot["risk"], score)
            ranking.append((score, i))
            grades.append(abs(test["trace"][-1]))
        selected = [i for score, i in sorted(ranking)[:3]]
        self.assertEqual(selected, d20[1]["support"])
        kept = [grades[i] for i in selected]
        self.assertEqual(d20[-1], {"kind": "summary", "stock_sum_abs": sum(grades),
                  "policy_sum_abs": sum(kept), "stock_max": max(grades), "policy_max": max(kept),
                  "passed": 3*sum(kept) < sum(grades) and max(kept) <= max(grades)})


if __name__ == "__main__":
    unittest.main()
