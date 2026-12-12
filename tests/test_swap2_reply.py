"""Synthetic decisions and mutation rejection. Does not launch a Rapfi process."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_swap2_reply import profile
from grade_swap2_native import ROOT, book
from swap2_reply_policy import (COUNT, EXTRA_CAP, board_key, cell, compare, decode, direct_policy,
                                fixtures, judge_target, moves, utility, validate)
from verify_swap2_reply import canonical, verify

PIN = "a"*64  # artificial, never claimed as an actual build
POOL = book(ROOT / "Rapfi/search/opening.cpp")


def text(p):
    return "%d,%d" % p


def event(label, depth, window):
    return [label, str(depth)] + [str(n) for row in window for n in row]


def observation(h, depth, values, normal=False):
    a, b = [n for n in range(225) if decode(n) not in h][:2]
    row = dict(ns=400_000_000, answer=text(decode(a)), depth=depth,
               window=[[v, a, b] for v in values], events=[], empty_tt=True)
    if normal:
        row["pos"] = h
    elif values[-1] < 0:
        row["answer"] = "SWAP"
    return row


def sample(i, h):
    offer = i == 0
    val = [-20, 16, -30, 24] if offer else [-5]*4 if i == 1 else [2]*4
    base = observation(h, 10, val)
    on = deepcopy(base)
    on["events"] = [event("SWAP2_DIRECT", 10, on["window"])]
    confirm, judge = None, {}
    if offer:
        _, a, b = base["window"][1]
        on["answer"] = " ".join(map(text, (decode(a), decode(b))))
        confirm = observation(h+(decode(a), decode(b)), 8, [1, -2, 3, 4], True)
        on["events"] += [["SWAP2_PROBE", "8", str(a), str(b), "19900"],
                         event("SWAP2_EXTRA", 8, confirm["window"])]
        for role, q in (("base", base), ("on", on)):
            pos, d = judge_target(h, q["answer"])
            judge[role] = observation(pos, d, [50]*4 if role == "base" else [2]*4, True)
    kind = "offer" if offer else "swap" if i == 1 else "keep"
    on["events"].append(["SWAP2_REPLY", str(len(h)), "better" if offer else "direct", kind])
    row = dict(t="paired", index=i, h=h, kind=kind, base=base, off=deepcopy(base), on=on,
               confirm=confirm, judge=judge)
    if i < 3 or i == 48:
        before = h+moves(h, on["answer"])
        other = observation(before, 6, [-1]*4, not offer)
        reply = moves(before, other["answer"])
        cold = observation(before+reply, 6, [2]*4, True)
        row["handoff"] = dict(opponent=other, retained={k:v for k,v in cold.items() if k != "pos"},
                              command=("TURN "+text(reply[0])) if reply else "YXNBEST 1",
                              depth=6, cold=cold, checked_against_fresh_board=True)
    return row


def receipt():
    rows = [sample(i, h) for i, h in enumerate(fixtures(POOL))]
    first = rows[0]["on"]
    timed = [deepcopy(first), rows[48]["on"]]
    timed[0]["events"][1][-1] = "120"
    stopped = deepcopy(rows[0]["base"])
    stopped["events"] = [first["events"][0], ["SWAP2_REPLY", "3", "stopped", "keep"]]
    edge = dict(t="edge", tagged=first, untagged=first, after_stop=first,
                unranked=" ".join(map(text, POOL[0])), timed=timed, stopped=stopped,
                rejected=["ERROR Swap2 synthetic"]*6)
    final = dict(t="result", kinds=["keep", "offer", "swap"], games=0,
                 qualification=False, **compare(rows))
    return [profile(PIN), *rows, edge, final]


class Cases(unittest.TestCase):
    def test_geometric_distinctions(self):
        h = ((3, 1), (4, 2), (5, 2))
        self.assertEqual(board_key(h), board_key(tuple((14-x, y) for x, y in h)))
        self.assertNotEqual(board_key(h), board_key(tuple((x+1, y) for x, y in h)))
        self.assertNotEqual(board_key(h), board_key((h[1], h[0], h[2])))
        seq = fixtures(POOL)
        self.assertEqual([len(h) for h in seq], [3]*48+[5]*16)
        keys = [board_key(h[:3]) for h in POOL + seq + fixtures(POOL, coverage=True)]
        self.assertEqual(len(set(keys)), 9+COUNT+EXTRA_CAP)

    def test_decisions(self):
        h = ((7, 7), (6, 6), (8, 5))
        w = [[v, 1, 2] for v in [-20, 16, -30, 24]]
        self.assertEqual(direct_policy(h, 10, w), (False, -24, (1, 2)))
        self.assertEqual(direct_policy(h+((0, 0), (3, 0)), 10, w), (False, -24, None))
        self.assertEqual(direct_policy(h, 6, w), (False, -24, None))
        w[0][0] = 29500
        self.assertEqual(direct_policy(h, 10, w), (False, None, None))
        w = [[v, 1, 2] for v in [22, 10, 8, -1]]
        self.assertFalse(direct_policy(h, 10, w)[0])
        w[0][1] = 13
        self.assertTrue(direct_policy(h, 10, w)[0])
        self.assertRaises(ValueError, direct_policy, h, 10, w[:3])
        self.assertRaises(ValueError, moves, h, "7,7 0,0")
        self.assertRaises(ValueError, moves, h+((1, 0), (2, 0)), "3,0 4,0")
        self.assertRaises(ValueError, moves, h, "3,0 3,0")
        self.assertEqual(cell(decode(224)), 224)

    def test_offer(self):
        h = ((7, 7), (6, 6), (8, 5))
        row = sample(0, h)
        def check(r):
            return validate(h, r["base"], r["off"], r["on"], r["confirm"])
        self.assertEqual(check(row), "offer")
        for field, value in (("empty_tt", False), ("ns", 20_000_000_001), ("answer", "SWAP")):
            q = deepcopy(row)
            q["on"][field] = value
            self.assertRaises(ValueError, check, q)
        q = deepcopy(row)
        q["on"]["events"][1][-1] = "20000"
        self.assertRaises(ValueError, check, q)
        q = deepcopy(row)
        q["confirm"]["pos"] = h
        self.assertRaises(ValueError, check, q)
        q = deepcopy(row)
        q["on"]["events"][2][-3] = "24"
        q["confirm"]["window"][-1][0] = 24
        self.assertRaises(ValueError, check, q)  # tie does not offer
        q["on"]["answer"] = q["base"]["answer"]
        q["on"]["events"][-1][2:] = ["decline", "keep"]
        self.assertEqual(check(q), "keep")

    def test_ownership(self):
        h = ((7, 7), (6, 6), (8, 5))
        for ans, expected in (("SWAP", 9), ("2,0", 9), ("2,0 3,0", -9)):
            pos, d = judge_target(h, ans)
            judge = observation(pos, d, [-9]*4, True)
            self.assertEqual(utility(h, ans, judge), expected)
            judge["depth"] += 1
            self.assertRaises(ValueError, utility, h, ans, judge)

    def test_receipt_replay_and_mutations(self):
        rows = receipt()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"fixture.jsonl"
            def replay(r):
                p.write_bytes("".join(canonical(x)+"\n" for x in r).encode())
                return verify(p, ROOT/"Rapfi/search/opening.cpp", PIN)
            result = replay(rows)
            self.assertEqual(result["by_depth"]["14"]["net"], 48)
            self.assertFalse(result["positive_screen"])
            self.assertRaises(ValueError, replay, rows[:-1])
            for key, field, value in ((0, "qualification", True), (1, "index", 1),
                                      (1, "kind", "swap"), (-1, "games", 1)):
                x = deepcopy(rows)
                x[key][field] = value
                self.assertRaises(ValueError, replay, x)
            x = deepcopy(rows)
            x[1]["handoff"]["command"] = "TURN 0,0"
            self.assertRaises(ValueError, replay, x)
            x = deepcopy(rows)
            x[1]["judge"]["base"]["window"][-1][0] = -3
            self.assertRaises(ValueError, replay, x)


if __name__ == "__main__":
    unittest.main()
