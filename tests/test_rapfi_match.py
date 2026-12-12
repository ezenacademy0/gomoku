"""No Rapfi download required. Test brains are only used with temporary synthetic assets."""
import argparse
import contextlib
import fcntl
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import rapfi_match as rm


OPEN = [[7, 7], [1, 1], [8, 7], [3, 1], [9, 7], [1, 3]]
BRAIN = r'''
import sys
import time

def send(line):
    print(line, flush=True)

def command():
    return sys.stdin.readline().rstrip("\n")

sent = False
while True:
    s = command()
    if not s:
        break
    if s == 'START 15':
        send("MESSAGE Load config from config.toml")
        send("MESSAGE Evaluator set to mix9svq.")
        send('OK')
    elif s.startswith("INFO "):
        continue
    elif s == 'TRACESEARCH':
        send("MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4")
        if fault != "no_nnue":
            send("MESSAGE Evaluator Eval[Black]: 10 WR: 0.51 LR: 0.49 DR: 0.00")
    elif s in ('BOARD', 'YXBOARD'):
        history = []
        while (line := command()) != "DONE":
            if not line:
                sys.exit(3)
            history.append(line)
        if s == 'YXBOARD':
            continue
        if fault == "timeout":
            time.sleep(1)
        if fault == "warning":
            send("MESSAGE fallback to another evaluator")
        value = "10,7" if len(history) == 6 else "3,3"
        if fault == "occupied":
            value = "7,7"
        if fault == "bad":
            value = "12,3 garbage"
        if fault == "wrong":
            value = "15,8"
        send(value)
        if fault == "double":
            send(value)
        sent = True
    elif s == 'TURN 3,3':
        send("11,7")
    elif s == "YXHASHCLEAR":
        send("MESSAGE Transposition table cleared.")
    elif s == "RESTART":
        send("OK")
    elif s == "ABOUT":
        if sent and fault == "drop":
            sent = False
            continue
        send('name="Rapfi", version="0.44.01 (test)", author="test", country="test"')
    elif s == "YXSHOWHASHUSAGE":
        send("MESSAGE Transposition table full: 0.0%")
    elif s == "END":
        if fault == "stderr":
            print("bad", file=sys.stderr)
        if fault == "extra":
            send("1,2")
        break
    else:
        send("UNKNOWN")
'''


def opening_set(items):
    return rm.pack(dict(rule="standard", size=15,
                        openings=[dict(id=str(i), moves=moves) for i, moves in enumerate(items)]))


class Rules(unittest.TestCase):
    def test_board_relative_colors(self):
        self.assertEqual(rm.decision([], True), "BEGIN")
        self.assertEqual(rm.decision([[2, 2]], True), "BOARD\n2,2,2\nDONE")
        self.assertEqual(rm.decision([[2, 2], [3, 4]], True), "BOARD\n2,2,1\n3,4,2\nDONE")
        self.assertEqual(rm.decision([[2, 2]], False), "TURN 2,2")

    def test_rule_specific_overline(self):
        for rule, expected in (("standard", False), ("freestyle", True)):
            grid = [[0]*15 for _ in range(15)]
            for i in (0, 1, 2, 3, 5):
                grid[0][i] = 1
            self.assertIs(rm.place(grid, [4, 0], 1, rule), expected)

    def test_foul_not_win(self):
        grid = [[0]*15 for _ in range(15)]
        for x, y in ((6, 7), (8, 7), (7, 6), (7, 8)):
            grid[y][x] = 1
        with self.assertRaisesRegex(ValueError, "double_three"):
            rm.place(grid, [7, 7], 1, 'renju')
        self.assertEqual(grid[7][7], 0)

    def test_bad_openings(self):
        for items in ([], [[[-1, 2]]], [[[4, 15]]], [[[1, True]]], [[[1, 3.0]]],
                      [[[2, 2], [2, 2]]], [OPEN, [[14-y, x] for x, y in OPEN]],
                      [OPEN + [[10, 7], [3, 3], [11, 7]]]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                rm.fixtures(opening_set(items), "standard", False)
        with self.assertRaisesRegex(ValueError, "five pairs"):
            rm.fixtures(opening_set([OPEN]), "standard", True)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            rm.parse(b'{"x":1,"x":2}')

    def test_summary_does_not_treat_draw_or_fault_as_win(self):
        row = rm.report("test", {}, ["win", "loss", "draw", "invalid"], 10)
        self.assertEqual((row["wins"], row["completed"], row["invalid"]), (1, 3, 1))
        self.assertEqual(row["state"], "invalid")


@unittest.skipUnless(sys.platform == "linux", "native protocol tests require Linux")
class Lifecycle(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.d = Path(work.name)
        self.out = self.d / "result"
        self.opening = self.d / "opening.json"
        self.opening.write_bytes(opening_set([OPEN]))
        self.config = self.d / "config"
        self.config.mkdir()
        self.a = argparse.Namespace(baseline=self.d / "ref", candidate=self.d / "variant",
                                    config_dir=self.config, threads=1, hash_kib=32768,
                                    mode="diagnostic", rule="standard", turn_ms=500, margin_ms=10,
                                    output=self.out, openings=self.opening, stop_after=None,
                                    allow_selfplay=False, prepare_only=False, resume=False,
                                    manifest_sha256=None)
        for name in [*rm.PINNED, rm.MODEL]:
            (self.config / name).write_bytes(name.encode())
        for obj, replacements in (
            (rm.PINNED, {f: rm.sha(f.encode()) for f in rm.PINNED}),
            (rm.CLASSICAL, {"0.44.01": rm.sha(rm.MODEL.encode())}),
        ):
            ctx = patch.dict(obj, replacements)
            ctx.start()
            self.addCleanup(ctx.stop)
        self.write_brain(self.a.baseline, "ref")
        self.write_brain(self.a.candidate, "ok")

    @staticmethod
    def write_brain(path, fault):
        path.write_text(f"#!{sys.executable}\nfault = {fault!r}\n" + BRAIN)

    def run_match(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return rm.run(self.a)

    def read(self, filename):
        return json.loads((self.out / filename).read_bytes())

    def test_pair_clock_and_roles(self):
        self.assertEqual(self.run_match(), 0)
        result = self.read("summary.json")
        self.assertEqual((result["wins"], result["losses"]), (1, 1))
        for n in [1, 2]:
            path = self.out / f"game-{n:03}.jsonl"
            self.assertEqual(rm.filehash(path), result["files"][path.name])
            rows = [json.loads(line) for line in path.read_bytes().splitlines()]
            self.assertEqual(rows[0]["candidate_color"], n)
            self.assertEqual(rows[-1]["plies"], 9)
            moves = [r for r in rows if r["t"] == "move"]
            self.assertEqual([r["color"] for r in moves], [1, 2, 1])
            self.assertEqual(rows[7]["command"], "TURN 3,3")
            for r in moves:
                self.assertEqual(r["elapsed_ns"], r["read_ns"] - r["start_ns"])
                self.assertLessEqual(r["elapsed_ns"], 500 * rm.NS)
        self.a.resume = True
        with self.assertRaisesRegex(ValueError, "closed"):
            self.run_match()

    def test_soft_fence_retry_never_reissues_move(self):
        self.write_brain(self.a.candidate, "drop")
        self.assertEqual(self.run_match(), 0)
        rows = [json.loads(r) for r in (self.out / "game-001.jsonl").read_bytes().splitlines()]
        self.assertEqual(rows[4]["about_sent"], 2)
        self.assertEqual(rows[4]["about_seen"], 1)
        self.assertEqual(sum(r["t"] == "intent" for r in rows), 3)

    def test_invalid_never_scores_or_resumes(self):
        for fault in ("wrong", "bad", "occupied", "double", "stderr", "extra", "no_nnue",
                      "timeout", "warning"):
            with self.subTest(fault=fault):
                self.a.resume = False
                self.out = self.a.output = self.d / fault
                self.write_brain(self.a.candidate, fault)
                self.assertEqual(self.run_match(), 2)
                row = self.read("summary.json")
                self.assertEqual((row["wins"], row["losses"], row["draws"],
                                  row["completed"], row["invalid"]), (0, 0, 0, 0, 1))
                self.assertFalse((self.out / "game-002.jsonl").exists())
                self.a.resume = True
                with self.assertRaisesRegex(ValueError, "closed"):
                    self.run_match()

    def test_resume_preserves_first_game_and_requires_anchor(self):
        self.a.prepare_only = True
        self.assertEqual(self.run_match(), 0)
        self.assertFalse(list(self.out.glob("game-*")))
        self.a.prepare_only, self.a.resume = False, True
        self.a.manifest_sha256 = "bad"
        with self.assertRaisesRegex(ValueError, "wrong manifest pin"):
            self.run_match()
        self.a.manifest_sha256 = rm.filehash(self.out / "manifest.json")
        self.a.stop_after = 1
        self.assertEqual(self.run_match(), 0)
        first = (self.out / "game-001.jsonl").read_bytes()
        self.assertEqual(self.read("status.json")["state"], "paused")
        self.a.stop_after = None
        self.a.turn_ms += 1
        with self.assertRaisesRegex(ValueError, "changed"):
            self.run_match()
        self.a.turn_ms -= 1
        self.assertEqual(self.run_match(), 0)
        self.assertEqual(first, (self.out / "game-001.jsonl").read_bytes())

    def test_changed_journal_or_torn_turn_blocks_resume(self):
        self.a.stop_after = 1
        self.assertEqual(self.run_match(), 0)
        self.a.resume, self.a.stop_after = True, None
        (self.out / "game-002.jsonl").write_bytes(b'{"t":"start"')
        with self.assertRaisesRegex(ValueError, "uncommitted"):
            self.run_match()
        with (self.out / "game-001.jsonl").open("ab") as f:
            f.write(b"bad\n")
        with self.assertRaisesRegex(ValueError, "changed or torn"):
            self.run_match()

    def test_contended_lock(self):
        self.a.prepare_only = True
        self.run_match()
        self.a.prepare_only, self.a.resume = False, True
        with (self.out / ".lock").open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError):
                self.run_match()

    def test_formal_gate_and_selfplay_guard(self):
        self.a.candidate = self.a.baseline
        with self.assertRaisesRegex(ValueError, "identical"):
            self.run_match()
        self.a.mode, self.a.prepare_only = "acceptance", True
        with self.assertRaisesRegex(ValueError, "20s"):
            self.run_match()
        self.a.turn_ms = 20000
        self.a.allow_selfplay = True
        with self.assertRaisesRegex(ValueError, "no self-play"):
            self.run_match()
        self.assertFalse(self.out.exists())

    def test_full_synthetic_acceptance_lifecycle(self):
        # Deliberately forced boards verify accounting, not playing strength.
        pairs = [OPEN[:-1] + [[1, y]] for y in (3, 4, 5, 6, 7)]
        self.opening.write_bytes(opening_set(pairs))
        self.a.turn_ms, self.a.margin_ms = 20000, 500
        self.a.mode = "acceptance"
        with self.assertRaisesRegex(ValueError, "prepare"):
            self.run_match()
        self.a.prepare_only = True
        self.assertEqual(self.run_match(), 0)
        self.a.prepare_only = False
        self.a.resume = True
        with self.assertRaisesRegex(ValueError, "prepare"):
            self.run_match()
        self.a.manifest_sha256 = rm.filehash(self.out / "manifest.json")
        self.assertEqual(self.run_match(), 0)
        summary = self.read("summary.json")
        self.assertEqual((summary["planned"], summary["completed"], summary["invalid"]),
                         (10, 10, 0))
        self.assertEqual((summary["wins"], summary["losses"]), (5, 5))
        self.assertEqual(len((self.out / ".lock").read_bytes().splitlines()), 10)
        self.assertEqual(self.read("manifest.json")["engine_ms"], 19500)

    def test_first_use_cannot_overwrite_existing_output(self):
        self.out.mkdir()
        p = self.out / "manifest.json"
        p.write_text("keep me")
        with self.assertRaises(FileExistsError):
            self.run_match()
        self.assertEqual(p.read_text(), "keep me")

    def test_late_complete_line_is_rejected_even_if_available(self):
        engine = object.__new__(rm.Engine)
        engine.line = lambda deadline: (deadline + 1, "3,3")
        with self.assertRaisesRegex(ValueError, "after deadline"):
            engine.receive(500 * rm.NS, [])

    def test_config_drift(self):
        (self.config / "config.toml").write_text("changed")
        with self.assertRaisesRegex(ValueError, "network hash"):
            self.run_match()


if __name__ == "__main__":
    unittest.main()
