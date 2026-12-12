"""Synthetic replay only. Generated moves are never counted as native branch coverage."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from grade_swap2_native import ROOT, book
from swap2_reply_policy import decode, moves
from swap2_reply2_policy import (CAP, GENERATE, H3, MIX, PER, WHITE, Design, audit, schedule,
                                 side, statuses)
from verify_swap2_reply2 import decision, replay, seed_row

PRE = ((7,7),(6,6),(9,10))
POOL = book(ROOT/"Rapfi/search/opening.cpp")


def pt(n):
    return "%d,%d" % decode(n)


def fake(h, d, values, first=None, normal=True):
    legal = [n for n in range(225) if decode(n) not in h]
    a = first if first is not None else legal[0]
    b = next(n for n in legal if n != a)
    row = dict(depth=d, answer=pt(a) if normal or values[-1] >= 0 else "SWAP",
               window=[[s,a,b] for s in values], ns=120_000_000, events=[], empty_tt=True)
    if normal:
        row["pos"] = h
    return row


def win(tag, r):
    return [tag,str(r["depth"])] + [str(n) for triple in r["window"] for n in triple]


def draft(long=False):
    h = PRE+((10,12),(14,14)) if long else PRE
    actor = fake(h, 10, [40,45,41,25], 1, False)
    actor["window"][0][1] = 5
    fixed = h+(decode(1),)
    locked = fake(fixed, 9, [90,70,80,-25], 2)
    refs = dict(lock=locked)
    actor["events"] = [win("SWAP2_DIRECT", actor),
                       ["SWAP2_START","lock","9","1","-1","45","19940"],
                       win("SWAP2_LOCK", locked), ["SWAP2_FLOORS","-90","-45","1"]]
    if long:
        actor["answer"] = "SWAP"
        actor["events"].append(["SWAP2_REPLY","5","locked","swap"])
    else:
        # A deliberately unattractive generator score. It must never price
        # the pair; the ordinary fresh confirmation below is controlling.
        g = fake(fixed, 5, [200]*4, 3)
        q = fake(fixed+(decode(3),), 8, [7,-12,-11,9], 4)
        refs.update(balance=g, confirm=q)
        actor["answer"] = "1,0 3,0"
        actor["events"] += [["SWAP2_START","balance","5","1","-1","60","19925"],
                            win("SWAP2_BALANCE", g),
                            ["SWAP2_START","confirm","8","1","3","70","19915"],
                            win("SWAP2_EXTRA", q), ["SWAP2_REPLY","3","better","offer"]]
    return h, actor, refs


def handover(opponent_swaps):
    h, on, ref = draft()
    before = h + moves(h, on["answer"])
    other = fake(before,6,[-1 if opponent_swaps else 1]*4,normal=False)
    action = moves(before, other["answer"])
    after = before+action
    cold = fake(after,6,[1]*4)
    follow = dict(opponent=other, command=("TURN "+other["answer"]) if action else "YXNBEST 1",
                  retained={k:v for k,v in cold.items() if k != "pos"}, cold=cold,
                  depth=6, checked_against_fresh_board=True)
    seed = dict(group="coverage", index=0, h=h)
    row = dict(t="observation", **seed, on=on, ref=ref, judge={}, kind="offer",
               handoff=follow, owner=dict(seat=2, final_color="white" if opponent_swaps else "black"))
    return row, seed


class Cases(unittest.TestCase):
    def test_complete_design_without_engines(self):
        design, other = Design(POOL), Design(POOL)
        for group, i in schedule():
            h = design.prefix(group,i)
            generation = []
            depths = [] if group == MIX[0] else [GENERATE]
            if group == MIX[1] and i >= H3:
                depths += [WHITE, GENERATE]
            for d in depths:
                evidence = fake(h,d,[0]*4)
                generation.append(evidence)
                h += moves(h, evidence["answer"])
            design.include(h)
            row = dict(t="input",group=group,index=i,h=h,generation=generation)
            seed_row(row, group, i, other)
        self.assertEqual(len(design.seen), 201+2*PER+CAP)
        self.assertEqual(design.seen, other.seen)

    def test_only_a_real_commitment_or_sign_conflict_triggers(self):
        h, on, ref = draft()
        self.assertTrue(audit(on["window"]))
        self.assertEqual(statuses(on["window"], ref["lock"]["window"]), (-90,-45,True))
        self.assertFalse(audit([[v,1,2] for v in [0,3,5,1]]))
        self.assertTrue(audit([[v,1,2] for v in [-1,3,5,1]]))
        self.assertFalse(audit([[v,1,2] for v in [-1,3,5,29500]]))
        self.assertEqual(replay(h,on,ref), "offer")
        self.assertEqual(replay(*draft(True)), "swap")
        self.assertEqual(side(h, "SWAP", None), dict(seat=2, final_color="black"))
        self.assertEqual(side(draft(True)[0],"1,0",None), dict(seat=1,final_color="white"))

    def test_clocks_and_resets(self):
        h, on, ref = draft()
        for at, new in [(1,"20000"),(4,"19940"),(6,"19916"),(6,"39")]:
            broken = deepcopy(on)
            broken["events"][at][-1] = new
            self.assertRaises(ValueError,replay,h,broken,ref)
        broken = deepcopy(on)
        broken["empty_tt"] = False
        self.assertRaises(ValueError,replay,h,broken,ref)
        for key in ("lock","balance","confirm"):
            bad = deepcopy(ref)
            bad[key]["pos"] = h
            self.assertRaises(ValueError,replay,h,on,bad)

    def test_ties_and_wrong_roots(self):
        h, on, ref = draft()
        q = ref["confirm"]
        q["window"][0][0] = 45
        on["events"][7] = win("SWAP2_EXTRA", q)
        self.assertRaises(ValueError,replay,h,on,ref)
        on["answer"] = "SWAP"
        on["events"][-1] = ["SWAP2_REPLY","3","decline","swap"]
        self.assertEqual(replay(h,on,ref), "swap")
        on["events"][6][4] = "2"  # actual PV B5 instead of the generated one
        self.assertRaises(ValueError,replay,h,on,ref)

    def test_downstream_ownership_not_seat(self):
        colors = set()
        for opponent_swaps in (False,True):
            row, seed = handover(opponent_swaps)
            decision(row,seed,set(),colors)
            bad = deepcopy(row)
            bad["owner"]["seat"] = 1
            self.assertRaises(ValueError,decision,bad,seed,set(),set())
            bad = deepcopy(row)
            bad["handoff"]["command"] = "TURN 14,14"
            self.assertRaises(ValueError,decision,bad,seed,set(),set())
        self.assertEqual(colors, {"black","white"})


if __name__ == "__main__":
    unittest.main()
