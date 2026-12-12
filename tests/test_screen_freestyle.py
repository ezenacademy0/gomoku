"""Synthetic-only. Never read the actual seed, engines, or screen receipts."""
from argparse import Namespace
from contextlib import contextmanager, redirect_stdout
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import screen_freestyle as f

FAKE = bytes(32)


def depth(d, score):
    return f"MESSAGE Depth {d}-23 | Eval {score} | Time 5ms | H8 I8"


def trace(score, low=-350, mid=350):
    return [depth(7, low), depth(10, mid), depth(13, score),
            f"MESSAGE Speed 1M | Depth 13-23 | Eval {score} | Node 30K | Time 5ms"]


def evidence(trial, moves, score):
    row = dict(reply="0,0", xy=[0, 0], start_ns=111, read_ns=222, elapsed_ns=111,
               about_seen=1, about_sent=1, marker="MESSAGE Transposition table full: 0.0%",
               messages=trace(score))
    return dict(t="result", trial=trial, about='name="Rapfi", version="0.44.01", author="Test", country="Fake"',
                setup=["MESSAGE Load config from config.toml", "MESSAGE Evaluator set to mix9svq.",
                       "MESSAGE mix9svq nnue: load weight from " + f.NET,
                       "MESSAGE mix9svq nnue: weight loaded in 1ms",
                       "MESSAGE Evaluator Eval[Black]: 9", "MESSAGE Transposition table cleared."],
                decision=row, close=dict(t="close", role="baseline", exit=0, clean=True,
                                         stderr_sha256=f.core.EMPTY))


class FreestyleF1(unittest.TestCase):
    def test_generator_and_blocked_prefix(self):
        self.assertEqual(f.draw(FAKE, 0),
                         [(7, 7), (8, 6), (6, 8), (6, 6), (7, 8), (8, 8), (9, 8)])
        head, moves = next(f.stream(FAKE, set()))
        self.assertEqual(head["k"], 1)
        self.assertEqual(head["key"], "6726d4609ef11fc626204639df5bfe29bd6b9714b5c11caca731aebe759c18cb")
        blocked = {f.key(moves[:6])}
        self.assertNotEqual(next(f.stream(FAKE, blocked))[0]["key"], head["key"])
        for k in range(48):
            pts = f.draw(FAKE, k)
            self.assertEqual(len(set(pts)), f.LENGTHS[k % 6])
            for i, p in enumerate(pts[1:], 1):
                self.assertTrue(set(pts[:i]) & f.NEAR[p])

    def test_translation_d4_color_reorder(self):
        a = f.draw(FAKE, 1)
        b = [(16-y, x+5) for x, y in a]
        c = [b[i] for i in [3, 2, 1, 0, 5, 4, 7, 6]]
        self.assertEqual(f.key(a), f.key(c))
        self.assertNotEqual(f.key(a), f.key(a[:-1]))

    def test_legality(self):
        self.assertFalse(f.admissible([(7, 7), (7, 7)]))
        self.assertFalse(f.admissible([(2, 7)]))
        four = [(7, 7), (6, 6), (8, 7), (7, 6), (9, 7), (8, 6), (10, 7)]
        self.assertFalse(f.admissible(four))
        long = [[3, 7], [3, 3], [4, 7], [5, 3], [5, 7], [7, 3],
                [7, 7], [9, 3], [8, 7], [11, 3], [6, 7]]
        self.assertIsInstance(f.core.board(long, "standard"), list)
        with self.assertRaises(ValueError):
            f.core.board(long, "freestyle")

    def test_depth_filters_and_summary(self):
        for score in (75, 250, -75, -250):
            self.assertEqual(f.classify(trace(score)), ("eligible", [-350, 350, score]))
        for score in (-74, 0, 74, 251, -251):
            self.assertEqual(f.classify(trace(score))[0], "outside")
        self.assertEqual(f.classify(trace(85, 351))[0], "outside")
        self.assertEqual(f.classify(trace(150)[:2])[0], "early")
        self.assertEqual(f.classify([depth(2, "-M9"), *trace(150)])[0], "mate")
        self.assertEqual(f.classify(trace(150)[:3] + [trace("+M*")[-1]])[0], "mate")
        for lines in (trace(100)+[depth(13, 100)], [depth(8, "none")],
                      [depth(14, 200)], ["MESSAGE Depth ?" ], ["MESSAGE Internal config"]):
            with self.assertRaises(ValueError):
                f.classify(lines)

    def test_first_per_stratum_plus_first_surplus(self):
        p = f.Picker()
        plans = [(8, 80), (8, 99), (8, 180), (8, -89), (7, 90), (7, -92)]
        for i, (n, score) in enumerate(plans, 1):
            self.assertFalse(p.complete())
            p.consume(dict(trial=i, k=i), [[0, 0]]*n, "eligible", [1, 2, score])
        self.assertTrue(p.complete())
        self.assertEqual([x["trial"] for x in p.first.values()], [1, 4, 5, 6])
        self.assertEqual(p.extra["trial"], 2)
        with self.assertRaises(ValueError):
            p.consume(dict(trial=7), [], "early", [])

    def test_evidence_rejects_occupied_or_unwarmed(self):
        row = evidence(1, [], 99)
        self.assertEqual(f.check_result(row, 1, [])[0], "eligible")
        with self.assertRaises(ValueError):
            f.check_result(row, 1, [[0, 0]])
        row["setup"].pop()
        with self.assertRaises(ValueError):
            f.check_result(row, 1, [])

    def test_torn_or_wrong_key(self):
        reg = "fake"
        intent = next(f.stream(FAKE, set()))[0]
        for row in (intent, dict(intent, k=9999)):
            data = f.pack(dict(t="f1", registration_sha256=reg)) + f.pack(row)
            with self.assertRaises(ValueError):
                f.replay(io.BytesIO(data), f.stream(FAKE, set()), reg)

    def test_synthetic_boundary_resume_audit_no_overwrite(self):
        tally = [0, 0]

        @contextmanager
        def fake_runtime(*_):
            def query(trial, moves):
                side = len(moves) % 2
                tally[side] += 1
                return evidence(trial, moves, 100 if tally[side] % 2 else -100)
            yield query

        with tempfile.TemporaryDirectory() as d, patch.object(f, "runtime", fake_runtime), \
                patch.object(f, "registration", return_value={"test": 1}), redirect_stdout(io.StringIO()):
            p = Path(d)
            (p/"seed.bin").write_bytes(FAKE)
            (p/"blocked.json").write_bytes(f.pack(list(range(1948))))
            a = Namespace(folder=p, stock="mock", assets="mock", max_new=2, expect_receipt=None)
            reg = f.sha(f.pack({"test": 1}))
            f.execute(a, reg)
            self.assertFalse((p/"openings.json").exists())
            prefix = (p/"stock.jsonl").read_bytes()
            a.max_new = 100
            f.execute(a, reg)
            self.assertTrue((p/"stock.jsonl").read_bytes().startswith(prefix))
            n = sum(tally)
            self.assertEqual(f.parse((p/"receipt.json").read_bytes())["trials"], n)
            f.execute(a, reg)
            self.assertEqual(sum(tally), n)
            a.stock = None
            a.expect_receipt = f.core.filehash(p/"receipt.json")
            f.execute(a, reg)
            (p/"openings.json").write_bytes(b"tampered")
            with self.assertRaises(ValueError):
                f.execute(a, reg)


if __name__ == "__main__":
    unittest.main()
