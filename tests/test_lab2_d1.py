"""Inert examples only: no stock process, actual split, seed or candidate."""
from argparse import Namespace
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import lab2_d1 as d

# Deliberately NOT from the D1 generator. Only test control flow and the wire schema.
def samples():
    pts = [[i%7,(3*i+2*(i//7))%11] for i in range(14)]
    return [(i,pts[:i]) for i in range(10,14)]


def trace(val):
    return [f"MESSAGE Depth {n}-20 | Eval {val} | Time 1ms |" for n in (7,10,13,18)]


class DiagnosticTests(TestCase):
    def test_finite_and_capped(self):
        self.assertEqual(d.classify(trace(60),1),("finite",60))
        self.assertEqual(d.classify(trace(-250),1),("finite",-250))
        for stage,val in ((0,54),(0,271),(1,59),(1,-251),(2,351),(3,24),(3,321)):
            self.assertEqual(d.classify(trace(val)[:3 if not stage else 4],stage)[0],"outside")
        self.assertEqual(d.classify(trace(100)[:3],1)[0],"incomplete")
        self.assertEqual(d.classify(trace(100)[:3],0),("finite",100))
        with self.assertRaises(ValueError):
            d.classify(trace(100),0)

    def test_mate_at_any_iteration_or_footer(self):
        for tok in ("+M21","-M*","M4"):
            lines = trace(100)
            lines[0] = lines[0].replace("100",tok)
            self.assertEqual(d.classify(lines,2)[0],"mate")
            self.assertEqual(d.classify(trace(100)+[
                f"MESSAGE Speed 1 | Depth 18-22 | Eval {tok} | Node 1"],1)[0],"mate")
        for bad in ("MESSAGE Depth broken","MESSAGE warning","MESSAGE Depth 9-9 | Eval 3 |"):
            with self.assertRaises(ValueError):
                d.classify(trace(100)+[bad],2)

    def test_first_balanced_set(self):
        data = [([[0,0]]*n,100) for n in (10,12,14,11)]
        self.assertIsNone(d.balanced(data))
        self.assertEqual([len(p) for p in d.balanced(data+[([[0,0]]*13,100)])],[10,12,11,13])

    def test_d13_response_never_enters_split(self):
        follow = [[14,14],[14,13]]
        def probe(k,pos,stage):
            self.assertEqual(pos[k:],follow[:max(0,stage-1)])
            return "finite",100,[[13,13],*follow,[13,12]][stage]
        with patch.object(d,"stream",return_value=samples()):
            split,counts = d.choose(None,None,probe)
        self.assertEqual(counts["eligible"],4)
        self.assertEqual([o["moves"] for o in d.parse(split)["openings"]],[p for _,p in samples()])

    def test_child_mate_prevents_split(self):
        def probe(k,pos,stage):
            return ("mate" if k==10 and stage==3 else "finite"),100,[14,stage]
        with patch.object(d,"stream",return_value=samples()):
            split,counts = d.choose(None,None,probe)
        self.assertIsNone(split)
        self.assertEqual(counts["after2_mate"],1)

    def test_v1_binding_and_rc1_compatibility(self):
        entries = [dict(id=f"fake-{k}",moves=pos) for k,pos in samples()]
        raw = d.pack(dict(rule="standard",size=15,openings=entries))
        m = dict(d.MATCH,openings=entries,openings_sha256=d.sha(raw),cpus=[1,2],
                 nonce="4"*64,created_utc="2026-12-12T00:00:00Z")
        d.verify.validate_manifest(m,raw)
        self.assertIn("INFO timeout_turn 2800",d.core.commands(m))
        self.assertIn("INFO thread_num 2",d.core.commands(m))
        self.assertIn("INFO hash_size 131072",d.core.commands(m))
        about = 'name="Rapfi", version="0.44.01 (test) Gomoku-Lab 2 RC1", author="a", country="b"'
        self.assertIsNotNone(d.core.ABOUT.fullmatch(about))
        with self.assertRaises(ValueError):
            d.verify.validate_manifest(dict(m,mode="acceptance"),raw)

    def test_pause_and_replay_no_duplicate_probes(self):
        calls = []
        def query(pos,stage):
            calls.append(stage)
            return dict(work_ns=20)
        def adjudicate(row,pos,stage,profile):
            return "finite",100,[14,stage]
        with TemporaryDirectory() as tmp, patch.object(d,"exclusions",return_value=set()), \
             patch.object(d,"stream",side_effect=lambda *args:samples()), \
             patch.object(d,"adjudicate",side_effect=adjudicate):
            a = Namespace(folder=Path(tmp),registration="8"*64,max_new=2)
            with (a.folder/"stock.jsonl").open("a+b") as f:
                partial = d.reconstruct(a,None,{},f,query)
                self.assertEqual(partial[1]["state"],"paused")
                a.max_new = None
                replayed = d.reconstruct(a,None,{},f,query)
                self.assertEqual(replayed[1]["state"],"complete")
                self.assertEqual(calls,[0,1,2,3]*4)
                self.assertEqual(d.reconstruct(a,None,{},f,None),replayed)
                d.core.append(f,dict(extra=True))
                with self.assertRaises(ValueError):
                    d.reconstruct(a,None,{},f,None)
