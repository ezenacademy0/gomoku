"""Synthetic swaps, ownership changes & reply tampering. Never used as match data."""
from pathlib import Path
from copy import deepcopy
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
import rapfi_swap2_match as runner
import empty_series as series
import verify_empty_match as check
import verify_rapfi as v
from rapfi_match import pack, sha

PIN = "3"*64
CLOCK = dict(about_seen=1, about_sent=1, marker="MESSAGE Transposition table full: 0.0%")
STONES = [[6,7],[6,4],[4,2],[0,0],[7,7],[1,0],[8,7],[2,0],[9,7],[3,0],[10,7]]
CASES = (("SWAP",), ("0,0",), ("0,0 7,7","SWAP"), ("0,0 7,7","1,0"))


def fixture():
    starts = [dict(id="swap2-empty-01", moves=[])]
    raw = pack(dict(variant="swap2", pairs=1, starts=starts))
    m = dict(variant="swap2", rule="standard", size=15, **check.SWAP2,
             openings=starts, openings_sha256=sha(raw), turn_ms=500, margin_ms=150,
             engine_ms=350, threads=1, hash_kib=131072, strength=100, pondering=False,
             cpus=[0], baseline_sha256=check.STOCK, nonce="c"*64,
             assets={**v.FIXED_ASSETS, "model210901.bin":runner.core.CLASSICAL["0.44.01"]},
             created_utc="2026-12-12T00:00:00+00:00")
    return m, raw


def synthetic(m, n, choices, uniform=False, pin=PIN):
    negotiation = iter([check.BOOK[0], *choices])
    rows = [series.header(m,pin,n)]
    journal = series.Journal(None,m,rows[0])
    journal.write = rows.append

    def intent(command, **info):
        rows.append(dict(t="intent", command=command, **info))

    journal.intend = intent

    class Stub:
        def __init__(self,role):
            self.role = role
            label = " Gomoku-Lab 1" if role == "candidate" else ""
            identity = f'name="Rapfi", version="0.44.01 TEST{label}", author="Synthetic", country="test"'
            rows.append(dict(t="ready", role=role, about=identity, commands=runner.core.commands(m),
                             messages=["MESSAGE Load config from config.toml",
                                       "MESSAGE Evaluator set to mix9svq.",
                                       "MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4",
                                       "MESSAGE Evaluator Eval[Black]: 0",
                                       "MESSAGE Transposition table cleared."]))

        def timed(self, text, messages):
            moment = 2*len(rows)
            return dict(reply=text, messages=messages, start_ns=moment,
                        read_ns=moment+1, elapsed_ns=1, **CLOCK)

        def negotiate(self, command):
            messages = []
            if self.role=="candidate" and not journal.moves:
                if uniform:
                    messages = ["MESSAGE SWAP2_PICK uniform 0 0"]
                else:
                    messages = [f"MESSAGE SWAP2_RISK {i} 7 {i*i}" for i in range(9)]
                    messages += ["MESSAGE SWAP2_PICK ranked 0 9"]
            return self.timed(next(negotiation),messages)

        def reset(self):
            return dict(t="reset", role=self.role, command=runner.reset_command(self.role), reply="OK",
                        messages=["MESSAGE Transposition table cleared."], **CLOCK)

        def move(self, command):
            xy = STONES[len(journal.moves)]
            return dict(xy=xy, **self.timed("%d,%d"%tuple(xy),[]))

    engines = {role:Stub(role) for role in v.ROLES}
    result, reason = runner.play(journal, engines)
    for role in v.ROLES:
        rows.append(dict(t="close", role=role, clean=True, exit=0, stderr_sha256=v.EMPTY_DIGEST))
    rows.append(dict(t="end", result=result, reason=reason, plies=len(journal.moves)))
    return rows


def encode(rows):
    return b"".join(map(pack,rows))



class NativeSwap2Tests(unittest.TestCase):
    def test_book_and_source_pins(self):
        for name, pin in check.SWAP2["code"].items():
            self.assertEqual(sha((ROOT/"tools"/name).read_bytes()),pin)
        self.assertEqual(len(set(check.BOOK)),9)

    def test_every_owner_transition(self):
        m,raw = fixture()
        check.validate(m,raw)
        for n in (1,2):
            for i, choices in enumerate(CASES):
                with self.subTest(seat=n,choices=choices):
                    rows = synthetic(m,n,choices)
                    game = check.replay(encode(rows),m,PIN,n,{})
                    self.assertEqual(game["candidate_seat"],n)
                    color = 3-n if i in (0,3) else n
                    self.assertEqual(game["candidate_color"],color)
                    self.assertEqual(game["proposal"],"ranked" if n==1 else "stock")
                    self.assertEqual(game["result"],"win" if color==1 else "loss")
                    self.assertEqual(game["plies"],11)
                    self.assertEqual(sum(r["t"]=="intent" and r["command"].startswith("BOARD")
                                         for r in rows),2)

    def test_fallback_is_recorded_not_replaced(self):
        m,_ = fixture()
        rows = synthetic(m,1,CASES[0],uniform=True)
        self.assertEqual(check.replay(encode(rows),m,PIN,1,{})["proposal"],"uniform")

    def test_illegal_opening_or_occupied(self):
        m,_ = fixture()
        for choices in (("6,7",), ("0,1 0,1",), ("0,0 7,7","SWAP SWAP"),
                        ("1,3 2,4 3,4",), ("0,0 7,7","0,0"), ("15,1",), ("01,1",)):
            with self.subTest(choices=choices), self.assertRaises(ValueError):
                synthetic(m,1,choices)
        with self.assertRaises(ValueError):
            runner.exchange(0,"SWAP","candidate")

    def test_evidence_corruption(self):
        m,_ = fixture()
        ref = synthetic(m,1,CASES[-1])
        for index, row in enumerate(ref):
            updates = {"intent":{"command":"BEGIN"}, "choice":{"elapsed_ns":False},
                       "reset":{"command":"RESTART"}, "ownership":{"candidate_color":1},
                       "move":{"role":"other"}, "end":{"result":"win"}}
            if row["t"] in updates:
                with self.subTest(index=index), self.assertRaises(ValueError):
                    rows = deepcopy(ref)
                    rows[index].update(updates[row["t"]])
                    check.replay(encode(rows),m,PIN,1,{})
        for index, update in ((0,dict(candidate_color=1)), (4,dict(reply=check.BOOK[2])),
                              (4,dict(messages=[])), (4,dict(start_ns=0, read_ns=500000001,
                                                           elapsed_ns=500000001)),
                              (6,dict(reply="0,0 0,0")), (8,dict(reply="0,0"))):
            with self.subTest(index=index,update=update), self.assertRaises(ValueError):
                rows = deepcopy(ref)
                rows[index].update(update)
                check.replay(encode(rows),m,PIN,1,{})

    def test_series_does_not_assume_color_balance(self):
        m,raw = fixture()
        pre = sha(pack(m))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out/"manifest.json").write_bytes(pack(m))
            (out/"openings.json").write_bytes(raw)
            files,ledger={},[]
            for n in (1,2):
                name = f"game-{n:03d}.jsonl"
                blob = encode(synthetic(m,n,CASES[n-1],pin=pre))
                (out/name).write_bytes(blob)
                files[name] = sha(blob)
                ledger.append(dict(file=name,sha256=sha(blob),manifest_sha256=pre))
            (out/".lock").write_bytes(encode(ledger))
            with (out/".lock").open("rb") as handle:
                self.assertEqual(series.previous(out,handle,m,pre),(files,["loss","loss"]))
            summary = dict(runner.core.report(pre,files,["loss","loss"],2),mode=m["mode"],
                           variant="swap2",native_stock=True,qualification=False)
            (out/"summary.json").write_bytes(pack(summary))
            proof = check.audit(out,pre,sha(pack(summary)))
            self.assertEqual((proof["candidate_black"],proof["candidate_white"]),(0,2))
            self.assertIs(proof["qualification"],False)
            for key in ("qualification","native_stock"):
                bad = dict(summary,**{key:not summary[key]})
                (out/"summary.json").write_bytes(pack(bad))
                with self.assertRaises(ValueError):
                    check.audit(out,pre,sha(pack(bad)))


if __name__ == "__main__":
    unittest.main()
