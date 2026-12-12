"""Independent, offline replay of native selector evidence. Not a match audit."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "analysis"
BOOK_HASH = "08dace9e5cf8b41f3974abedacccbe886c6c82d40d6aa5dbf885603d3f4fa04b"


def unpack(r):
    return [list(map(int, s.split(","))) for s in r["answer"].split()]


class NativeSwap2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = json.loads((DATA / "swap2-native.json").read_text())
        cls.g = [json.loads(line) for line in (DATA / "swap2-native-grade.jsonl").read_text().splitlines()]
        cls.pool = [x["triple"] for x in cls.g[1:]]

    def legal(self, sequence):
        self.assertTrue(all(len(p) == 2 and all(type(z) is int and 0 <= z < 15 for z in p)
                            for p in sequence))
        self.assertEqual(len(set(map(tuple, sequence))), len(sequence))

    def test_inputs(self):
        report, plan = self.r, self.g[0]
        self.assertEqual(len(self.g), 10)
        self.assertEqual(sha256(json.dumps(self.pool, separators=(",", ":")).encode()).hexdigest(),
                         BOOK_HASH)
        self.assertEqual(sha256((DATA / "swap2-native-grade.jsonl").read_bytes()).hexdigest(),
                         report["grade_file"])
        for key in ("book", "runtime", "assessor", "threads", "strength", "hash_kib"):
            self.assertEqual(report[key], plan[key])
        for r in (report, plan):
            self.assertEqual(r["games"], 0)
            self.assertIs(r["qualification"], False)
            self.assertEqual((r["threads"], r["strength"], r["hash_kib"]), (1, 100, 16384))
        build = json.loads((DATA / "build-swap2-ranked.json").read_text())
        self.assertEqual(build["binary_sha256"], report["candidate"])
        self.assertEqual(len({report["candidate"], report["lab"], report["assessor"]}), 3)
        self.assertIs(report["policy_off_equal"], True)
        for i, grade in enumerate(self.g[1:]):
            self.assertEqual(len(grade["trace"]), 21)
            self.assertEqual(grade["idx"], i)
            self.legal(grade["triple"] + [grade["white"]])

    def test_support_and_scores(self):
        r = self.r
        self.assertEqual(len(r["tickets"]), 45)
        self.assertEqual(len({t["seed"] for t in r["tickets"]}), 45)
        ranks5 = sorted(range(9), key=lambda i: r["d5_risk"][i])
        self.assertEqual([t["index"] for t in r["tickets"]],
                         [i for rank, i in enumerate(ranks5) for _ in range(9 - rank)])
        self.assertEqual(len(r["lab_trace"]), 9)
        for case in ("offer", "repeat"):
            current = r[case]
            self.assertEqual(current["pick"], "ranked")
            self.assertTrue(0 < current["ms"] < 20000)
            self.assertEqual(current["completed"], 9)
            self.assertEqual(current["target"], 14)
            self.assertEqual(unpack(current), self.pool[current["index"]])
            self.assertEqual(current["answer"], r["offer"]["answer"])
            for i, earlier in enumerate(r["lab_trace"]):
                self.assertEqual(earlier["triple"], self.pool[i])
                self.assertEqual(len(earlier["trace"]), 13)
                self.assertEqual(sum(z*z for z in earlier["trace"][-4:]), current["risk"][i])
                self.legal(earlier["triple"] + [earlier["white"]])
        ranking = sorted(range(9), key=lambda i: r["offer"]["risk"][i])
        self.assertEqual(self.g[0]["primary"], 22)
        for d in (21, 22):
            values = [abs(row["trace"][d-2]) for row in self.g[1:]]
            score = sum((9-n)*values[idx] for n, idx in enumerate(ranking))
            self.assertEqual(r["balance_proxy"][str(d)], {
                "uniform": round(sum(values)/9, 6), "ranked": round(score/45, 6)})
            self.assertLess(score, 5*sum(values))

    def test_handoffs(self):
        r = self.r
        def continuation(before, choice, reply):
            self.assertEqual(choice["depth"], 6)
            swapped = choice["answer"] == "SWAP"
            self.assertEqual(swapped, choice["value"] < 0)
            white = [] if swapped else unpack(choice)
            self.assertEqual(len(white), 0 if swapped else 1)
            self.assertEqual(len(unpack(reply)), 1)
            self.legal(before + white + unpack(reply))
            return swapped
        continuation(unpack(r["offer"]), r["stock_response"], r["candidate_next"])
        self.assertEqual(len(r["cases"]), 9)
        direct, extended = Counter(), Counter()
        for i, row in enumerate(r["cases"]):
            triple = row["triple"]
            self.assertEqual(row["idx"], i)
            self.assertEqual(triple, self.pool[i])
            direct[continuation(triple, row["after3"], row["next3"])] += 1
            pair = unpack(row["extension"])
            self.assertEqual(len(pair), 2)
            self.assertEqual(row["extension"]["depth"], 6)
            extended[continuation(triple + pair, row["after5"], row["next5"])] += 1
        self.assertEqual(set(direct), {True, False})
        self.assertEqual(set(extended), {True, False})

    def test_edge_conditions(self):
        r = self.r
        self.assertEqual(len(r["reject"]), 12)
        self.assertTrue(all(s.startswith("ERROR Swap2") for s in r["reject"]))
        self.assertEqual(r["short_fallback"]["completed"], 0)
        self.assertTrue(0 < r["interrupted"]["completed"] < 9)
        for key in ("short_fallback", "interrupted"):
            self.assertEqual(r[key]["pick"], "uniform")
            self.assertIn(unpack(r[key]), self.pool)
        self.assertNotIn("pick", r["off_freestyle"])
        self.assertIn(unpack(r["off_freestyle"]), self.pool)


if __name__ == "__main__":
    unittest.main()
