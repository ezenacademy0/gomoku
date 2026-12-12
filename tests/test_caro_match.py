"""Synthetic wire records: no engine, executable, or network required."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import caro_match as cm
import rapfi_match as wire

SPEC = json.loads((ROOT / "openings/caro-probe.json").read_text())
FIXTURES = {entry["id"]: entry for entry in SPEC["openings"]}


def config():
    return dict(schema=1, rule="standard", strength=100, pondering=False, cpus=[0],
                baseline_sha256="a" * 64, candidate_sha256="a" * 64,
                assets={**wire.PINNED, wire.MODEL: wire.CLASSICAL["0.44.01"]},
                turn_ms=500, engine_ms=350, hash_kib=131072, threads=1)


class Actor:
    def __init__(self, root, role, settings):
        self.role, self.m = role, settings

    def setup(self):
        return dict(t="ready", role=self.role, commands=wire.commands(self.m),
                    about='name="Rapfi", version="0.44.01 SYNTHETIC", author="unit", country="test"',
                    messages=["MESSAGE Load config from config.toml",
                              "MESSAGE Evaluator set to mix9svq.",
                              "MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4",
                              "MESSAGE Evaluator Eval[Black]: synthetic",
                              "MESSAGE Transposition table cleared."])

    def move(self, command):
        start = wire.now()
        return dict(xy=[1, 1], reply="1,1", messages=[], start_ns=start, read_ns=start + 1,
                    elapsed_ns=1, about_seen=1, about_sent=1,
                    marker="MESSAGE Transposition table full: 0.0%")

    def close(self):
        return dict(t="close", role=self.role, exit=0, clean=True, stderr_sha256=wire.EMPTY)


class CaroMatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.log = Path(tmp.name) / "test.jsonl"

    def fake(self, mode, fixture):
        header = dict(t="caro-adapter-v1", rule=cm.caro.RULE, qualified=False, native_caro=False,
                      fixtures=dict(SPEC, openings=[FIXTURES[fixture]]), code=cm.sources(),
                      mode=mode, proposer=config(), policies={"baseline":"forced","candidate":"fork3"})
        with self.log.open("xb") as f, patch.object(wire, "Engine", Actor), \
                patch.object(wire, "check_stage"):
            wire.append(f, header)
            for case, opening in cm.schedule(header):
                cm.play_case(self.log.parent, header, case, opening, f)
            wire.append(f, {"t": "complete"})
        return [json.loads(s) for s in self.log.read_text().splitlines()]

    def test_probe_never_scores(self):
        rows = self.fake("probe", "real-fork")
        turns = [x for x in rows if x["t"] == "turn"]
        self.assertEqual(turns[0]["command"], turns[1]["command"])
        self.assertEqual(turns[0]["choice"]["xy"], [1, 1])
        self.assertEqual(turns[1]["choice"]["xy"], [7, 7])
        report = cm.audit(self.log)
        self.assertFalse(report["qualified"])
        self.assertFalse(report["native_caro"])
        self.assertEqual(report["games"], 0)
        self.assertEqual(report["candidate_results"], [])
        self.assertEqual(report["overrides"], {"candidate:forced-win-in-three": 1})

    def test_colors_and_refuse_tampering(self):
        rows = self.fake("pair", "board-edge")
        report = cm.audit(self.log)
        self.assertEqual(report["games"], 2)
        self.assertEqual(report["candidate_results"], ["win", "loss"])
        i = next(i for i, r in enumerate(rows) if r["t"] == "turn")
        for change in (
            lambda q: q[0].update(native_caro=True),
            lambda q: q[0].update(qualified=True),
            lambda q: q[0]["proposer"].update(candidate_sha256="b"*64),
            lambda q: q[0]["proposer"].update(rule="freestyle"),
            lambda q: q[0]["policies"].update(baseline="fork3"),
            lambda q: q[1].update(candidate_color=2),
            lambda q: q[i].update(command="TURN 1,1"),
            lambda q: q[i]["raw"].update(messages=["MESSAGE fallback to classical"]),
            lambda q: q[i]["choice"].update(xy=[1, 1]),
            lambda q: q[i]["choice"]["placed"].update(win=False),
            lambda q: q[i]["raw"].update(xy=[0, 7], reply="0,7"),
            lambda q: q[i].update(stop_ns=q[i]["start_ns"] + 501_000_000),
            lambda q: q[i+1].update(clean=False),
            lambda q: q.pop(),
            lambda q: q.append({"t":"extra"}),
        ):
            damaged = deepcopy(rows)
            change(damaged)
            self.log.write_bytes(b"".join(map(wire.pack, damaged)))
            with self.assertRaises(ValueError):
                cm.audit(self.log)

    def test_invalid_proposal_not_replaced_by_forced_win(self):
        actor = Actor(None, "candidate", config())
        original = actor.move
        h = FIXTURES["board-edge"]["moves"]
        with patch.object(actor, "move", side_effect=lambda cmd:
                          dict(original(cmd), xy=[0, 7], reply="0,7")):
            with self.assertRaises(ValueError):
                cm.take(actor, h, "fork3")

    def test_two_roles_receive_corrected_history_not_native_history(self):
        actor = Actor(None, "baseline", config())
        h = FIXTURES["unique-shared-cap"]["moves"]
        response = cm.take(actor, h, "forced")
        self.assertEqual(response["choice"]["xy"], [8, 7])
        corrected = h + [[8, 7], [10, 10]]
        expected = cm.take(actor, corrected, "forced")["command"]
        self.assertTrue(expected.startswith("BOARD\n3,7,2\n2,7,1\n"))
        self.assertTrue(expected.endswith("8,7,1\n10,10,2\nDONE"))
        self.assertNotIn("\n1,1,", expected)

    def test_no_fallback_on_timeout(self):
        actor = Actor(None, "candidate", config())
        h = FIXTURES["board-edge"]["moves"]
        with patch.object(wire, "now", side_effect=[100, 200, 500_000_101]):
            with self.assertRaisesRegex(ValueError, "timeout"):
                cm.take(actor, h, "fork3")


if __name__ == "__main__":
    unittest.main()
