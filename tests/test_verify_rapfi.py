"""Synthetic evidence and tamper tests; never run an engine or score these as games."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import verify_rapfi as v


def packed(o):
    return (json.dumps(o, sort_keys=True, separators=(",", ":"))+"\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def draw_moves():
    # Along every axis this board has runs of length <=2. 113 black, 112 white.
    black = [(x, y) for x in range(15) for y in range(15) if (x+2*y) % 4 < 2]
    white = [(x, y) for x in range(15) for y in range(15) if (x+2*y) % 4 >= 2]
    return [p for pair in zip(black, white) for p in pair] + black[-1:]


def test_moves(win_color):
    if win_color is None:
        return draw_moves()
    line = [(x, 12) for x in range(5)]
    distractions = [(x, 14) for x in (2, 4, 6, 8, 10)]
    a, b = (line, distractions) if win_color == 1 else (distractions, line)
    return [p for pair in zip(a, b) for p in pair][:8+win_color]


def synthetic_rows(m, mh, number, result):
    entry = m["openings"][(number-1)//2]
    col = 1 + (number-1) % 2
    rows = [dict(t="start", manifest_sha256=mh, game=number, opening_id=entry["id"],
                 candidate_color=col)]
    if result == "invalid":
        return rows + [dict(t="end", result=result, reason="timeout", plies=len(entry["moves"]))]
    for role in ("baseline", "candidate"):
        rows.append(dict(t="ready", role=role, commands=v.commands(m),
                         about='name="Rapfi", version="0.44.01 (test)", author="test", country="test"',
                         messages=["MESSAGE Load config from config.toml",
                                   "MESSAGE Evaluator set to mix9svq.",
                                   "MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4",
                                   "MESSAGE Evaluator Eval[Black]: 0",
                                   "MESSAGE Transposition table cleared."]))
    history = list(entry["moves"])
    playto = col if result == "win" else 3-col if result == "loss" else None
    for i, (x, y) in enumerate(test_moves(playto)):
        color = len(history) % 2 + 1
        role = "candidate" if col == color else "baseline"
        cmd = f"TURN {history[-1][0]},{history[-1][1]}" if history else "BEGIN"
        if i < 2 and history:
            cmd = "BOARD\n" + "".join(f"{a},{b},{1 if j%2+1 == color else 2}\n"
                                        for j, (a, b) in enumerate(history)) + "DONE"
        common = dict(ply=len(history)+1, role=role, color=color)
        rows.append(dict(t="intent", command=cmd, **common))
        rows.append(dict(t="move", xy=[x, y], reply=f"{x},{y}", messages=[],
                         start_ns=1000+100*i, read_ns=1050+100*i, elapsed_ns=50,
                         about_seen=1, about_sent=1, marker="MESSAGE Transposition table full: 6.0%",
                         **common))
        history.append((x, y))
    for role in ("baseline", "candidate"):
        rows.append(dict(t="close", role=role, exit=0, clean=True, stderr_sha256=sha(b"")))
    return rows + [dict(t="end", result=result, reason="five" if playto else "full", plies=len(history))]


def build(where, results, *, mode="diagnostic", change_m=None, change_row=None, change_s=None,
          selfplay=False, pairs=None, release=False):
    # Every opening contains an even number of stones. Distinct distances resist D4 mapping.
    entries = [{"id":str(i), "moves":[] if i == 0 else [[2, 4], [2+i, 4]]}
               for i in range(pairs or ((len(results)+1)//2))]
    spec = {"openings": entries, "rule":"standard", "size":15}
    raw = packed(spec)
    m = dict(schema=1, mode=mode, openings_sha256=sha(raw), **spec,
             created_utc="2026-12-12T00:00:00+00:00", nonce="6"*64, cpus=[1, 2], threads=2,
             hash_kib=131072, strength=100, pondering=False, turn_ms=20000,
             margin_ms=500, engine_ms=19500, baseline_sha256="a"*64,
             candidate_sha256=("a" if selfplay else "b")*64,
             code=dict(v.V1_CODE),
             assets={**v.FIXED_ASSETS, "model210901.bin":list(v.MODEL_VERSIONS)[1]})
    if release:
        m.update(schema=2, mode="release-diagnostic", code=dict(v.V2_CODE),
                 baseline_release="250615", baseline_commit="1be1551ced57e38d53ed58f6d74bf6f8b4bdc230",
                 candidate_base_commit="1387d11312190ec66665d361ff07a7c70221b78a",
                 baseline_sha256=v.STABLE_SHA,
                 assets={"baseline":{**v.FIXED_ASSETS, "model210901.bin":list(v.MODEL_VERSIONS)[0]},
                         "candidate":m["assets"]})
    if change_m:
        change_m(m)
    mh = sha(packed(m))
    (where/"openings.json").write_bytes(raw)
    (where/"manifest.json").write_bytes(packed(m))
    files, ledger = {}, []
    for i, outcome in enumerate(results, 1):
        rows = synthetic_rows(m, mh, i, outcome)
        if release and outcome != "invalid":
            rows[1]["about"] = rows[1]["about"].replace("0.44.01", "0.43.01")
        if change_row and i == 1:
            change_row(rows)
        raw_game = b"".join(map(packed, rows))
        name = f"game-{i:03d}.jsonl"
        files[name] = sha(raw_game)
        (where/name).write_bytes(raw_game)
        ledger.append(packed(dict(file=name, sha256=files[name], manifest_sha256=mh)))
    (where/".lock").write_bytes(b"".join(ledger))
    invalid = results.count("invalid")
    s = dict(manifest_sha256=mh, files=files, invalid=invalid, wins=results.count("win"),
             losses=results.count("loss"), draws=results.count("draw"), planned=len(entries)*2,
             completed=len(results)-invalid, state="invalid" if invalid else "complete")
    if release:
        s.update(mode="release-diagnostic")
    if change_s:
        change_s(s)
    (where/"summary.json").write_bytes(packed(s))
    return mh, sha(packed(s))


class Replay(unittest.TestCase):
    def fixture(self, outcomes=("win", "loss"), **kwargs):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        path = Path(d.name)
        return path, *build(path, list(outcomes), **kwargs)

    def test_pinned_threshold_only_ten_complete_paired_games(self):
        root, mh, sh = self.fixture(["draw"]+["win"]*9, mode="acceptance")
        a = v.audit(root, mh, sh)
        self.assertEqual((a["black"], a["white"], a["wins"], a["draws"]), (5, 5, 9, 1))
        self.assertTrue(a["pinned_threshold_met"])
        self.assertFalse(a["execution_provenance_verified"])
        self.assertFalse(v.audit(root)["pinned_threshold_met"])
        root, mh, sh = self.fixture(["draw", "loss"]+["win"]*8, mode="acceptance")
        self.assertFalse(v.audit(root, mh, sh)["recorded_threshold_met"])

    def test_selfplay_and_diagnostic_never_marked_as_acceptance(self):
        p, a, b = self.fixture(["win"]*10, selfplay=True)
        self.assertFalse(v.audit(p, a, b)["recorded_threshold_met"])
        for kwargs in (dict(selfplay=True), dict(change_m=lambda m:m.update(turn_ms=500,engine_ms=300,margin_ms=200)),
                       dict(change_m=lambda m:m.update(margin_ms=501,engine_ms=19499))):
            p, a, b = self.fixture(["win"]*10, mode="acceptance", **kwargs)
            self.assertRaises(v.BadRecord, v.audit, p, a, b)

    def test_technical_fault_no_points_or_retries(self):
        p, a, b = self.fixture(["win", "invalid"], mode="acceptance", pairs=5)
        got = v.audit(p, a, b)
        self.assertEqual((got["completed"], got["wins"], got["invalid"], got["unstarted"]), (1, 1, 1, 8))
        self.assertFalse(got["recorded_threshold_met"])
        for results in (["invalid","win"], ["win"]):
            self.assertRaises(v.BadRecord, v.audit, *self.fixture(results))

    def test_reject_forged_fields_even_when_resealed(self):
        for mut in (lambda z:z[0].update(candidate_color=2), lambda z:z[0].update(game=True),
                    lambda z:z[1].update(commands=["START 15"]),
                    lambda z:z[1]["messages"].append("MESSAGE NNUE fallback"),
                    lambda z:z[1]["messages"].pop(2), lambda z:z[2].update(role="baseline"),
                    lambda z:z[2].update(about=z[2]["about"].replace("44", "43")),
                    lambda z:z[3].update(command="TURN 0,0"), lambda z:z[4].update(role="baseline"),
                    lambda z:z[4].update(color=True), lambda z:z[4].update(reply="8,8"),
                    lambda z:z[4].update(elapsed_ns=0), lambda z:z[4].update(about_seen=0),
                    lambda z:z[4].update(read_ns=20000001001, elapsed_ns=20000000001),
                    lambda z:z[5].update(command=z[5]["command"].replace(",2\n", ",1\n")),
                    lambda z:z[6].update(xy=z[4]["xy"], reply=z[4]["reply"]),
                    lambda z:z[8].update(start_ns=1000,read_ns=1050),
                    lambda z:z[-3].update(clean=False), lambda z:z[-2].update(exit=1),
                    lambda z:z[-1].update(result="draw"), lambda z:z.pop(-4),
                    lambda z:z.__delitem__(slice(-5,-3)), lambda z:z.insert(-1, z[-1].copy())):
            with self.subTest(mutation=mut.__code__.co_firstlineno):
                self.assertRaises(v.BadRecord, v.audit, *self.fixture(change_row=mut))

    def test_reject_forged_manifest_or_totals(self):
        for mutate in (lambda m:m.update(strength=90), lambda m:m.update(pondering=0),
                       lambda m:m.update(cpus=[1, 1]), lambda m:m.update(threads=3),
                       lambda m:m.update(candidate_sha256="G"*64), lambda m:m.update(assets={}),
                       lambda m:m["assets"].update({"config.toml":"3"*64}),
                       lambda m:m["code"].update({"unexpected.py":"f"*64})):
            self.assertRaises(v.BadRecord, v.audit, *self.fixture(change_m=mutate))
        self.assertRaises(v.BadRecord, v.audit, *self.fixture(change_s=lambda s:s.update(wins=2,losses=0)))

    def test_file_seals_and_inventory(self):
        root, mh, sh = self.fixture()
        self.assertRaises(v.BadRecord, v.audit, root, "d"*64, sh)
        self.assertRaises(v.BadRecord, v.audit, root, mh, "e"*64)
        self.assertRaises(v.BadRecord, v.audit, root, mh, sh, "0"*64)
        self.assertRaises(v.BadRecord, v.audit, root, baseline=root/"manifest.json")
        for name in ("game-001.jsonl", ".lock", "openings.json", "game-003.jsonl"):
            p, a, b = self.fixture()
            with (p/name).open("ab") as fh:
                fh.write(b" ")
            self.assertRaises(v.BadRecord, v.audit, p, a, b)
        self.assertRaises(v.BadRecord, v.parse, b'{"x":1,"x":2}')
        self.assertRaises(v.BadRecord, v.parse, b'{"x":NaN}')

    def test_release_diagnostic_isolated(self):
        args = self.fixture(["win"]*10, release=True)
        self.assertRaises(v.BadRecord, v.audit, *args)
        info = v.audit(*args, release=True)
        self.assertEqual(info["wins"], 10)
        self.assertFalse(info["recorded_threshold_met"])
        self.assertRaises(v.BadRecord, v.audit, *self.fixture(), release=True)
        for mutate in (lambda m:m.update(mode="acceptance"), lambda m:m.update(baseline_release="other"),
                       lambda m:m.update(baseline_sha256="d"*64),
                       lambda m:m["assets"].update(baseline=m["assets"]["candidate"]),
                       lambda m:m["code"].update({"rapfi_release_match.py":"1"*64})):
            self.assertRaises(v.BadRecord, v.audit, *self.fixture(release=True, change_m=mutate),
                              release=True)

    def test_pair_breakdown_never_counts_a_partial_or_invalid_pair(self):
        p, a, b = self.fixture(["win", "loss", "loss", "win", "win", "invalid"])
        got = v.audit(p, a, b)
        self.assertEqual(got["pairs"], dict(black_sweeps=1, white_sweeps=1, both_drawn=0,
                                            candidate_advantage=0, baseline_advantage=0))
        results = [dict(result=k) for k in ("win", "draw", "draw", "loss", "draw", "draw", "win")]
        self.assertEqual(v.paired_results(results), dict(black_sweeps=0, white_sweeps=0,
                         both_drawn=1, candidate_advantage=1, baseline_advantage=1))

    def test_no_translation_or_color_duplicate(self):
        points = [(4, 6), (6, 4), (4, 5), (8, 7)]
        rotated = [(y+1, 14-x) for x,y in points]
        self.assertEqual(v.board_key(points), v.board_key(rotated))
        self.assertEqual(v.board_key(points), v.board_key(points[1:]+points[:1]))
        self.assertNotEqual(v.board_key(points), v.board_key(points[:-1]))


class Rules(unittest.TestCase):
    def test_overline_exact_and_forbidden(self):
        horizontal = {(x, 7) for x in (3, 4, 5, 6, 8)}
        p = (7, 7)
        self.assertFalse(v.play({1:set(horizontal),2:set()}, p, 1, "standard"))
        self.assertTrue(v.play({1:set(horizontal),2:set()}, p, 1, "freestyle"))
        self.assertTrue(v.play({1:set(),2:set(horizontal)}, p, 2, "renju"))
        self.assertRaises(v.BadRecord, v.play, {1:set(horizontal),2:set()}, p, 1, "renju")
        exact = horizontal | {(7, y) for y in (4, 5, 6, 8)}
        self.assertTrue(v.play({1:exact,2:set()}, p, 1, "renju"))

    def test_double_threes_and_fours(self):
        cross = {(6,7), (8,7), (7,6), (7,8)}
        self.assertEqual(v.black_renju(cross, set(), (7,7)), "illegal")
        self.assertEqual(v.black_renju(cross, {(5,7)}, (7,7)), "play")
        recursive = cross | {(9,6), (9,8), (8,6), (10,8)}
        self.assertEqual(v.black_renju(recursive, {(4,7)}, (7,7)), "play")
        self.assertEqual(v.black_renju({(x,7) for x in (3,4,6,9,10)}, set(), (7,7)), "illegal")

    def test_optional_differential_black_placements(self):
        # Comparison test only. The auditor never imports this module itself.
        try:
            import renju_referee
        except ModuleNotFoundError:
            self.skipTest("runner referee not installed")
        rng = random.Random(15911306)
        expected = {"overline":"illegal", "double_three":"illegal", "double_four":"illegal",
                    "legal":"play", "win":"win"}
        for i in range(4096):
            p = (7,7) if i % 2 else (rng.randrange(15),rng.randrange(15))
            near = [(x,y) for x in range(15) for y in range(15) if (x,y) != p
                    and max(abs(x-p[0]),abs(y-p[1])) <= 4]
            rng.shuffle(near)
            n = rng.randrange(1, len(near)//2)
            black, white = set(near[:n]), set(near[n:n+rng.randrange(n+1)])
            grid = [[1 if (x,y) in black else 2 if (x,y) in white else 0 for x in range(15)]
                    for y in range(15)]
            ref = renju_referee.classify(grid, *p, 1)
            self.assertEqual(v.black_renju(black, white, p), expected[ref], i)


if __name__ == "__main__":
    unittest.main()
