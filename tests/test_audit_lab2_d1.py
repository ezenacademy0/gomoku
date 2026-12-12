"""Inert D1 reconstruction tests. Neither a production seed nor any screen files."""
from itertools import combinations, product
from pathlib import Path
import json
import sys
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import audit_lab2_d1 as a


def traces(value=100, target=18):
    return [f"MESSAGE Depth {d}-24 | Eval {value} | Time 1ms" for d in (7,10,13,target)[:3+(target==18)]]


def example(total=4):
    # Made-up stream bypassing geometry, just for the journal state machine.
    cells = [(7,7),(8,7),(9,8),(7,9),(10,8),(11,9),(10,10),
             (6,6),(6,5),(5,6),(9,6),(5,7),(8,5),(8,4)]
    stream, lines = [], []
    for k in range(total):
        pos = cells[:10+k]
        stream.append((k, pos))
        for name, depth, xy in zip(("gate","root","after1","after2"), (13,18,18,18),
                                   [(14,14),(0,14),(0,0),(1,13)]):
            lines.append(a.encode(dict(id=len(lines)//2, k=k, registration=a.REG, stage=name,
                                       key=a.fingerprint(pos), depth=depth,
                                       max_node=200000 if name=="gate" else 2500000)))
            row = dict(ready=dict(about='name="Rapfi", version="0.44.01"', role="baseline"),
                       close=dict(t="close", role="baseline", clean=True, exit=0,
                                  stderr_sha256=a.digest(b"")),
                       decision=dict(t="move", xy=xy, reply="%d,%d" % xy, messages=traces(100,depth),
                                     start_ns=1, read_ns=10, elapsed_ns=9), work_ns=100)
            lines.append(a.encode(row))
            if name != "gate":
                pos = pos + [xy]
    return stream, lines


class SecondReading(TestCase):
    def test_crosscheck_all_six_bucket_sequences(self):
        # Brute-force all 4^6 lists, independent of the three quota vectors.
        for ids in product(range(4), repeat=6):
            pool = [([None]*(10 + i//2), -99 if i in (1,2) else 99) for i in ids]
            choices = [g for g in combinations(range(6),4)
                       if sum(ids[j]<2 for j in g) == sum(ids[j]%2==0 for j in g) == 2]
            want = list(min(choices, key=lambda g:(g[-1],g))) if choices else None
            self.assertEqual(a.first_quartet(pool), want)

    def test_first_closing_prefix_beats_later_lexicographic_minimum(self):
        pool = [([None]*n, value) for n, value in
                [(10,100),(10,-60),(12,-80),(11,-90),(13,-70),(11,100),(12,100)]]
        self.assertEqual(a.first_quartet(pool), [1,2,3,4])

    def test_summary_and_depth(self):
        summary = "MESSAGE Speed 2 | Depth 18-24 | Eval +101 | Nodes 1000"
        self.assertEqual(a.classify(traces()[:-1]+[summary],"root")[0],"incomplete")
        self.assertEqual(a.classify(traces(-100)+[summary],"root"),("finite",-100))
        self.assertEqual(a.classify(traces()+[summary.replace("+101","-M*")],"root")[0],"mate")
        self.assertEqual(a.classify(traces("+M3")[:1]+traces()[1:],"root")[0],"mate")
        self.assertEqual(a.classify(traces(401)[:1]+traces()[1:],"root")[0],"outside")
        with self.assertRaises(ValueError):
            a.classify(traces()+traces(),"root")

    def test_score_boundaries(self):
        for step, (target, low, high) in a.STEPS.items():
            for score in (-low, high):
                self.assertEqual(a.classify(traces(score,target),step),("finite",score))
            self.assertEqual(a.classify(traces(high+1,target),step)[0],"outside")
            if low:
                self.assertEqual(a.classify(traces(low-1,target),step)[0],"outside")

    def test_fingerprint(self):
        pts = [(5,6),(7,7),(5,8),(5,7),(9,6),(6,6)]
        transformed = [(12-y, x+3) for x,y in pts]
        self.assertEqual(a.fingerprint(pts), a.fingerprint(transformed[::-1]))
        self.assertEqual(a.fingerprint(pts), a.fingerprint(pts[2:]+pts[:2]))
        self.assertNotEqual(a.fingerprint(pts), a.fingerprint(pts[:-1]+[(10,8)]))

    def test_exact_five_not_six(self):
        pts = [(0,1),(0,5),(1,1),(1,6),(2,1),(2,5),(3,1),(3,6)]
        self.assertTrue(a.won(pts,(4,1)))
        self.assertFalse(a.won(pts+[(5,1),(9,9)],(4,1)))
        with self.assertRaises(ValueError):
            a.won(pts,pts[0])

    def test_journal_and_late_insertions(self):
        stream, rows = example()
        split, receipt = a.reconstruct(stream,rows)
        self.assertEqual([e["moves"] for e in json.loads(split)["openings"]],
                         [[list(p) for p in history] for _,history in stream])
        self.assertEqual(receipt["queries"],16)
        with self.assertRaises(ValueError):
            a.reconstruct(*example(5))
        for bad in [rows[:-1], rows[:2]+rows[4:], rows[2:4]+rows[:2]+rows[4:]]:
            with self.assertRaises((ValueError, StopIteration)):
                a.reconstruct(stream,bad)
