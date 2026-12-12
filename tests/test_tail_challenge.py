"""Synthetic C1 unit tests. Never invoke a player or the literal C++ program."""
from collections import Counter
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tail_challenge as c
import tail_challenge_study as s


def case(kind,side,rule):
    return dict(kind=kind,side=side,rule=rule)


def response(role="candidate"):
    settings = dict(s.PROFILE,rule="standard",assets=s.ASSETS)
    return dict(t="observation",ready=dict(t="ready",role=role,commands=s.v.commands(settings),
         about='name="Rapfi", version="0.44.01 '+s.TAGS[role]+'", author="test", country="test"',
         messages=["MESSAGE Load config from config.toml","MESSAGE Evaluator set to mix9svq.",
                   "MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4",
                   "MESSAGE mix9svq nnue: weight loaded in 1ms",
                   "MESSAGE Evaluator Eval[Black]: 0","MESSAGE Transposition table cleared."]),
         move=dict(xy=[0,0],reply="0,0",start_ns=100,read_ns=140,elapsed_ns=40,
                   about_seen=1,about_sent=1,marker="MESSAGE Transposition table full: 1.0%",
                   messages=[]),close=dict(t="close",role=role,exit=0,
                                          clean=True,stderr_sha256=s.v.EMPTY_DIGEST))


class Decisions(unittest.TestCase):
    def test_schedule_and_balanced_process_order(self):
        slots = list(c.slots())
        self.assertEqual(len(slots),22)
        groups = Counter()
        for _,kind,side,rules in slots:
            for rule in rules:
                groups[rule,side,s.arm_order(case(kind,side,rule))[0]] += 1
        self.assertEqual(len(groups),8)
        self.assertEqual(set(groups.values()),{3})

    def test_history_geometry(self):
        for name,kind,side,rules in c.slots():
            fixed,allowed,keys = c.motif(kind,side)
            self.assertTrue(all(fixed[k]==0 for k in keys))
            self.assertTrue(all(len(w)==5 and w in c.FIVES for w in allowed))
            for n in range(c.ATTEMPTS):
                board = c.construct(name,kind,side,n)
                if board:
                    break
            self.assertIsNotNone(board,name)
            g,h,_ = board
            self.assertEqual(c.history_grid(h,side),g)
            self.assertEqual(h[0],[7,7])
            self.assertEqual(g.count(0),11+(side==2)+2*(kind=="delay"))
            for rule in rules:
                self.assertEqual([n for row in s.core.board(h,rule) for n in row],g)
            self.assertEqual(c.canonical(g),c.canonical([3-v if v else 0 for v in reversed(g)]))

    def test_history_rejects_old_terminal_and_repeats(self):
        # Final position could disguise an earlier exact five as a six.
        h = [[7,7],[0,2],[8,7],[2,2],[9,7],[4,2],[10,7],[6,2],[11,7],[8,2],[12,7]]
        h += [[0,0]]*(211-len(h))
        with self.assertRaisesRegex(ValueError,"earlier terminal"):
            c.history_grid(h,2)
        h = [[7,7]]*212
        for invalid in (h,[[7,7],[True,7]]+h[2:],[[0,0]]+h[1:]):
            self.assertRaises(ValueError,c.history_grid,invalid,1)
        self.assertRaisesRegex(ValueError,"wrong mover",c.history_grid,h,2)

    def test_best_distance_not_raw_order(self):
        self.assertEqual(sorted([-2,-6,0,5,1,7],key=c.value,reverse=True),[1,5,7,0,-6,-2])
        g = [0]*7+[1]*218
        r = dict(choices={str(i):x for i,x in enumerate([-6,-2,-4,-2,-2,-2,-2])},
                 children=100,distance=-6)
        c.check_result(g,r)
        self.assertTrue(c.qualifies("delay",[0],"standard",r))
        for x in (-2,-3,True):
            self.assertRaises(ValueError,c.check_result,g,dict(r,distance=x))
        r["choices"]["1"] = -3
        self.assertRaises(ValueError,c.check_result,g,r)

    def test_motif_gates_do_not_accept_a_flat_draw(self):
        flat = dict(choices={"0":0,"1":0},distance=0)
        for kind in c.KINDS+("edge",):
            for rule in c.MODES:
                self.assertFalse(c.qualifies(kind,[0,1],rule,flat))
        correct = dict(choices={"0":0,"1":-4},distance=0)
        self.assertTrue(c.qualifies("edge",[0,1],"standard",correct))
        self.assertFalse(c.qualifies("edge",[0,1],"freestyle",correct))
        self.assertTrue(c.qualifies("edge",[0,1],"freestyle",
                                    dict(choices={"0":0,"1":1},distance=1)))

    def test_marker_and_result_are_separate(self):
        item = dict(rule="standard",moves=[None]*214,
                    reference=dict(choices={"0":-4,"1":-6},distance=-6))
        e = response()
        got = s.evaluate(e,item,"candidate",0)
        self.assertTrue(got["optimal_outcome"])
        self.assertFalse(got["optimal_distance"])
        self.assertIsNone(got["oracle_agrees"])
        e["move"]["messages"] = ["MESSAGE Tail oracle | Empty 11 | Distance -4 | Calls 1 | Time 1ms"]
        self.assertFalse(s.evaluate(e,item,"candidate",0)["oracle_agrees"])
        e["move"]["messages"] *= 2
        self.assertRaises(ValueError,s.evaluate,e,item,"candidate",0)

    def test_invalid_reply_or_profile_never_scored(self):
        item = dict(rule="standard",moves=[None]*214,reference=dict(choices={"0":0},distance=0))
        for update in (lambda e:e["move"].update(reply="PASS"),
                       lambda e:e["move"].update(xy=[1,0],reply="1,0"),
                       lambda e:e["move"].update(elapsed_ns=500000001,read_ns=500000101),
                       lambda e:e["ready"]["commands"].__setitem__(1,"INFO rule 4"),
                       lambda e:e["ready"]["messages"].pop(2),
                       lambda e:e["close"].update(clean=False)):
            raw = copy.deepcopy(response())
            update(raw)
            self.assertRaises(ValueError,s.evaluate,raw,item,"candidate",0)


if __name__=="__main__":
    unittest.main()
