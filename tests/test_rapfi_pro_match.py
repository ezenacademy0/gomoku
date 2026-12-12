"""Synthetic Pro adapter tests only. No engine calls and no playable scores."""
from pathlib import Path
from copy import deepcopy
import json
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
import rapfi_pro_match as runner
import verify_empty_match as checker
from rapfi_match import pack, sha
import verify_rapfi as v

MOVES = [[7,7], [0,0], [11,7], [1,1], [8,7], [1,0], [9,7], [0,1], [10,7]]
PIN = "4"*64
CLOCK = dict(about_seen=1, about_sent=1, marker="MESSAGE Transposition table full: 0.0%")


def fixture(variant):
    starts = [dict(id=f"{variant}-empty-01", moves=[])]
    raw = pack(dict(variant=variant, pairs=1, starts=starts))
    m = dict(schema=5, mode=checker.PRO["mode"], rule="standard", size=15, variant=variant,
             openings=starts, openings_sha256=sha(raw), turn_ms=500, margin_ms=150,
             engine_ms=350, threads=1, hash_kib=131072, strength=100, pondering=False,
             cpus=[0], code=checker.PRO["code"], baseline_sha256=checker.STOCK,
             candidate_sha256=checker.PRO["candidate_sha256"], candidate="lab1-native-YX",
             opponent="stock-standard-with-external-B3-mask", nonce="b"*64,
             assets={**v.FIXED_ASSETS, "model210901.bin":runner.core.CLASSICAL["0.44.01"]},
             created_utc="2026-12-12T00:00:00+00:00")
    return m, raw


def synthetic(m, n, pin=PIN):
    rows = [runner.core.fixture(m, pin, n)[0]]
    for role in v.ROLES:
        label = " Gomoku-Lab 1" if role == "candidate" else ""
        identity = f'name="Rapfi", version="0.44.01 TEST{label}", author="Synthetic", country="test"'
        rows.append(dict(t="ready", role=role, about=identity, commands=runner.core.commands(m),
                         messages=["MESSAGE Load config from config.toml",
                                   "MESSAGE Evaluator set to mix9svq.",
                                   "MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4",
                                   "MESSAGE Evaluator Eval[Black]: 0",
                                   "MESSAGE Transposition table cleared."]))
    for ply, xy in enumerate(MOVES, 1):
        color = 1+(ply-1)%2
        role = "candidate" if n==color else "baseline"
        info = dict(ply=ply, role=role, color=color)
        cmd = runner.request(m["variant"], role, MOVES[:ply-1])
        rows.append(dict(t="intent", command=cmd, **info))
        rows.append(dict(t="move", xy=xy, reply="%d,%d"%tuple(xy), messages=[],
                         start_ns=2*ply, read_ns=2*ply+1, elapsed_ns=1, **CLOCK, **info))
        if role=="baseline" and ply==3:
            rows.append(dict(t="restore", role=role, after_ply=3, command=runner.RESET,
                             messages=[], **CLOCK))
    for role in v.ROLES:
        rows.append(dict(t="close", role=role, clean=True, exit=0, stderr_sha256=v.EMPTY_DIGEST))
    rows.append(dict(t="end", result="win" if n==1 else "loss", plies=9, reason="five"))
    return rows


def encoded(rows):
    return b"".join(map(pack, rows))


class AdapterTests(unittest.TestCase):
    def test_sources_pinned(self):
        for k, pin in checker.PRO["code"].items():
            self.assertEqual(sha((ROOT/"tools"/k).read_bytes()), pin)

    def test_general_wire_and_roles(self):
        for variant in runner.RADIUS:
            m, raw = fixture(variant)
            checker.validate(m, raw)
            for n in (1,2):
                rows = synthetic(m,n)
                record = checker.replay(encoded(rows),m,PIN,n,{})
                self.assertEqual(record["opening"], list(map(tuple,MOVES[:3])))
                self.assertEqual(record["result"],"win" if n==1 else "loss")
                self.assertEqual(sum(r["t"]=="restore" for r in rows), n-1)
                self.assertEqual(rows[3]["command"], "BEGIN")
                self.assertEqual(rows[7]["command"].count("YXBLOCK"), n-1)
                event = rows[5 if n==2 else 7]
                self.assertTrue(event["command"].endswith("\nYXPRO" if variant=="pro" else "\nYXLONGPRO"))

    def test_square_edges_and_mask(self):
        for variant in runner.RADIUS:
            legal, total = 0, 0
            cmd = runner.request(variant, "baseline", MOVES[:2])
            mask = cmd.split("YXBLOCK\n",1)[1].split("\nDONE",1)[0].splitlines()
            for x in range(15):
                for y in range(15):
                    with self.subTest(variant=variant,x=x,y=y):
                        blocked = checker.inside(variant,x,y)
                        self.assertEqual(f"{x},{y}" in mask, blocked)
                        if blocked:
                            with self.assertRaises(ValueError):
                                runner.opening_check(variant, 3, [x,y])
                        else:
                            runner.opening_check(variant, 3, [x,y])
                            legal+=1
                        total+=1
            self.assertEqual(total,225)
            self.assertEqual(legal,200 if variant=="pro" else 176)

    def test_reject_b3_and_mask_tampering(self):
        m,_ = fixture("long-pro")
        for n in (1,2):
            ref=synthetic(m,n)
            for index,xy in ((4,[6,6]), (6,[7,7]), (8,[10,10])):
                rows=deepcopy(ref)
                rows[index].update(xy=xy,reply="%d,%d"%tuple(xy))
                with self.assertRaises(ValueError):
                    checker.replay(encoded(rows),m,PIN,n,{})
            for index in (3,5,7):
                rows=deepcopy(ref)
                rows[index]["command"]+="\nABOUT"
                with self.assertRaises(ValueError):
                    checker.replay(encoded(rows),m,PIN,n,{})
        rows = synthetic(m,2)
        del rows[9]
        with self.assertRaises(ValueError):
            checker.replay(encoded(rows),m,PIN,2,{})

    def test_no_upgrade_to_acceptance(self):
        m, raw = fixture("pro")
        for k,bad in (("mode","acceptance"),("variant","long-pro"),("opponent","native"),
                      ("candidate_sha256",checker.STOCK),("threads",2),("rule","freestyle")):
            with self.assertRaises(ValueError):
                checker.validate(dict(m,**{k:bad}),raw)

    def test_clock_and_summary(self):
        m,raw=fixture("long-pro")
        bad=synthetic(m,1)
        bad[4].update(start_ns=0, read_ns=500_000_001, elapsed_ns=500_000_001)
        with self.assertRaises(ValueError):
            checker.replay(encoded(bad),m,PIN,1,{})
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/"manifest.json").write_bytes(pack(m))
            (folder/"openings.json").write_bytes(raw)
            pre=sha(pack(m))
            files={}
            ledger=[]
            for n in (1,2):
                name=f"game-{n:03d}.jsonl"
                data=encoded(synthetic(m,n,pre))
                (folder/name).write_bytes(data)
                files[name]=sha(data)
                ledger.append(dict(manifest_sha256=pre,file=name,sha256=files[name]))
            (folder/".lock").write_bytes(encoded(ledger))
            s=dict(runner.core.report(pre,files,["win","loss"],2),mode=runner.MODE,
                   variant=m["variant"],native_stock=False,qualification=False)
            (folder/"summary.json").write_bytes(pack(s))
            verdict=checker.audit(folder,pre,sha(pack(s)))
            self.assertEqual(verdict["distinct_three_stone_shapes"],1)
            self.assertIs(verdict["qualification"],False)
            for k in ("native_stock","qualification"):
                altered=dict(s,**{k:True})
                (folder/"summary.json").write_bytes(pack(altered))
                with self.assertRaises(ValueError):
                    checker.audit(folder,pre,sha(pack(altered)))


if __name__ == "__main__":
    unittest.main()
