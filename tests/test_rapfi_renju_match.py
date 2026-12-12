"""Synthetic boards and an in-memory protocol stub only. No engine or production seed."""
from argparse import Namespace
from contextlib import contextmanager, redirect_stdout
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import rapfi_renju_match as match

core = match.core
r = match.screen
pack, parse, sha = core.pack, core.parse, core.sha
ABOUT = 'name="Rapfi", version="0.44.01 (synthetic)", author="test", country="test"'
THREAT = [[7, 7], [0, 0], [8, 7], [1, 0], [9, 7], [2, 0], [10, 7], [3, 0]]
FOUL = [[7, 7], [1, 1], [3, 7], [3, 1], [4, 7], [5, 1], [5, 7], [7, 1], [8, 7], [9, 1]]
LOADS = ["MESSAGE Load config from config.toml", "MESSAGE Evaluator set to mix9svq.",
         *["MESSAGE mix9svq nnue: load weight from " + name for name in core.NETWORKS["renju"]],
         "MESSAGE mix9svq nnue: weight loaded in 4ms", "MESSAGE Evaluator Eval[Black]: 88",
         "MESSAGE Transposition table cleared."]


def split(*openings):
    return pack(dict(size=15, rule="renju", openings=[
        dict(id=str(i), moves=moves) for i, moves in enumerate(openings)]))


def decision(xy):
    return dict(xy=xy, reply="%d,%d" % tuple(xy), start_ns=100, read_ns=240,
                elapsed_ns=140, about_sent=1, about_seen=1, messages=[],
                marker="MESSAGE Transposition table full: 0.0%")


def close(role):
    return dict(t="close", role=role, clean=True, exit=0, stderr_sha256=core.EMPTY)


def measured(t, score, xy):
    d = decision(xy)
    d["messages"] = [f"MESSAGE Depth {n}-16 | Eval {value} | Time 2ms | G7 E6"
                     for n, value in ((7, 350), (10, -350), (13, score))]
    return dict(t="result", trial=t, about=ABOUT, decision=d, setup=LOADS,
                close=close("baseline"))


def position(black, white=None):
    if white is None:
        white = [(2*(i % 7), 2*(i // 7)) for i in range(len(black))]
    return [list(p) for pair in zip(black, white) for p in pair]


class RenjuLegality(unittest.TestCase):
    def test_black_and_white_overline(self):
        self.assertTrue(r.legal_opening(FOUL))
        black = r.adjudicate(FOUL, [6, 7])
        self.assertEqual((black["span"], black["windows"], black["accepted"]),
                         ("overline", "illegal", False))
        self.assertEqual(black["position_sha256"], sha(pack(FOUL)))
        white = r.adjudicate([[0, 14], *FOUL], [6, 7])
        self.assertEqual((white["span"], white["windows"], white["accepted"]), ("win", "win", True))

    def test_five_must_precede_simultaneous_overline(self):
        black = [(x, 7) for x in (3, 4, 5, 6, 8)] + [(7, y) for y in (4, 5, 6, 8)]
        v = r.adjudicate(position(black), [7, 7])
        self.assertEqual((v["span"], v["windows"], v["accepted"]), ("win", "win", True))

    def test_double_four_same_axis_and_real_or_blocked_three(self):
        for black, expected in [([(3, 7), (4, 7), (6, 7), (9, 7), (10, 7)], "double_four"),
                                ([(6, 7), (8, 7), (7, 6), (7, 8)], "double_three")]:
            v = r.adjudicate(position(black), [7, 7])
            self.assertEqual((v["span"], v["windows"], v["accepted"]), (expected, "illegal", False))
        blocked = position(black, [(5, 7), (1, 1), (1, 3), (1, 5)])
        self.assertTrue(r.adjudicate(blocked, [7, 7])["accepted"])

    def test_forbidden_opening_off_center_terminal_duplicate_and_split(self):
        for data in (split([]), split([[1, 1]]), split(THREAT+[[11, 7]]),
                     split(FOUL+[[6, 7]]), split([[7, 7], [7, 7]]),
                     split([[7, 7], [7, 8]], [[7, 7], [8, 7]])):
            with self.assertRaises(ValueError):
                match.validate_openings(data, False)
        self.assertEqual(match.validate_openings(split(THREAT), False)[0]["moves"], THREAT)
        with self.assertRaises(ValueError):
            match.validate_openings(split(THREAT), True)

    def test_referee_disagreement_not_silent_rejection(self):
        with patch.object(r.window, "play", return_value=True):
            self.assertFalse(r.adjudicate([], [7, 7])["accepted"])
            with self.assertRaises(ValueError):
                r.legal_opening([[7, 7]])


class Transcript(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)

    def simulate(self, opening, reply, game=1):
        m = dict(r.PROFILE, mode=match.DIAG, schema=3, assets=r.ASSETS,
                 openings=parse(split(opening))["openings"])
        path = self.root / f"game-{game:03d}.jsonl"

        class Stub:
            def __init__(self, directory, role, spec):
                self.role = role

            def setup(self):
                return dict(t="ready", role=self.role, about=ABOUT,
                            commands=core.commands(m), messages=LOADS)

            def move(self, cmd):
                if isinstance(reply, Exception):
                    raise reply
                return decision(reply)

            def close(self):
                return close(self.role)

        with patch.object(core, "Engine", Stub), patch.object(core, "check_stage"):
            result = match.play(path, self.root, m, "a"*64, game, {})
        return result, m, [parse(row) for row in path.read_bytes().splitlines()]

    def test_two_colors_and_digest_tamper(self):
        for n, expected in ((1, "win"), (2, "loss")):
            result, m, rows = self.simulate(THREAT, [11, 7], n)
            self.assertEqual(result, expected)
            self.assertEqual([row["t"] for row in rows],
                             ["start", "opening", "ready", "ready", "intent", "move",
                              "referee", "close", "close", "end"])
            self.assertEqual(rows[6]["position_sha256"], sha(pack(THREAT+[[11, 7]])))
            for index, change in ((1, {"plies": 9}), (6, {"windows": "play"}),
                                   (6, {"position_sha256": "5"*64}), (5, {"elapsed_ns": 0}),
                                   (9, {"result": "draw"})):
                corrupt = rows[:]
                corrupt[index] = dict(rows[index], **change)
                with self.assertRaises(ValueError):
                    match.verify_completed(b"".join(map(pack, corrupt)), m, "a"*64, n, {})

    def test_black_foul_or_occupation_ends_without_advancing(self):
        for n, xy in enumerate(([6, 7], [7, 7]), 1):
            result, _, rows = self.simulate(FOUL, xy, n)
            self.assertEqual(result, "invalid")
            self.assertFalse(rows[6]["accepted"])
            self.assertEqual(rows[6]["position_sha256"], sha(pack(FOUL)))
            self.assertEqual(rows[-1]["plies"], len(FOUL))

    def test_pass_and_timeout_fail_closed(self):
        for n, why in enumerate(("malformed or out-of-range move", "move timeout"), 1):
            result, _, rows = self.simulate(THREAT, ValueError(why), n)
            self.assertEqual(result, "invalid")
            self.assertEqual(rows[-4]["t"], "intent")
            self.assertNotIn("move", [row["t"] for row in rows])

    def test_mode_gates_before_any_execution(self):
        p = self.root / "openings.json"
        p.write_bytes(split(*([[7, 7], p] for p in [[7, 8], [8, 8], [7, 9], [8, 9], [9, 9]])))
        a = Namespace(openings=p, mode=match.SERIES, screen=None, turn_ms=20000, margin_ms=500,
                      screen_registration_sha256=None, screen_receipt_sha256=None)
        with self.assertRaises(ValueError):
            match.inputs(a)
        a.screen, a.turn_ms = self.root, 500
        with self.assertRaises(ValueError):
            match.inputs(a)
        a.mode = match.DIAG
        with self.assertRaises(ValueError):
            match.inputs(a)


class RenjuScreen(unittest.TestCase):
    def test_score_and_stock_decision_checked_separately(self):
        for value in (-250, -75, 75, 250):
            self.assertEqual(r.check_result(measured(1, value, [0, 0]), 1, FOUL)[0], "eligible")
        for value, outcome in ((74, "outside"), (251, "outside"), ("+M9", "mate")):
            self.assertEqual(r.check_result(measured(1, value, [0, 0]), 1, FOUL)[0], outcome)
        for xy in ([6, 7], [7, 7]):
            with self.assertRaises(ValueError):
                r.check_result(measured(1, 90, xy), 1, FOUL)
        bad = measured(1, 90, [0, 0])
        bad["setup"] = [line for line in LOADS if "white.bin" not in line]
        with self.assertRaises(ValueError):
            r.check_result(bad, 1, FOUL)

    def test_synthetic_registration_resume_and_receipt(self):
        tally = [0, 0]

        @contextmanager
        def synthetic(*_):
            def query(t, moves):
                side = len(moves) % 2
                tally[side] += 1
                return measured(t, 85 if tally[side]%2 else -85, [0, 0])
            yield query

        with tempfile.TemporaryDirectory() as tmp, patch.object(r, "runtime", synthetic), \
                patch.object(r, "registration", return_value={"fake": True}), \
                patch.object(r.signal, "signal"), redirect_stdout(io.StringIO()):
            p = Path(tmp)
            (p/"seed.bin").write_bytes(bytes(32))
            (p/"blocked.json").write_bytes(pack(list(range(1948))))
            (p/"additional.json").write_bytes(pack([]))
            (p/"registration.json").write_bytes(pack({"fake": True}))
            reg = core.filehash(p/"registration.json")
            a = Namespace(folder=p, stock="synthetic", assets="mock", max_new=2, expect_receipt=None)
            r.execute(a, reg)
            self.assertFalse((p/"openings.json").exists())
            a.max_new = 200
            r.execute(a, reg)
            receipt = core.filehash(p/"receipt.json")
            value, _, _ = r.certified_screen(p, reg, receipt)
            self.assertEqual(len(match.validate_openings(value, True)), 5)
            (p/"stock.jsonl").write_bytes((p/"stock.jsonl").read_bytes()+b'{')
            with self.assertRaises(ValueError):
                r.certified_screen(p, reg, receipt)
