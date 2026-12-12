"""Pure synthetic controller and receipt tests. No engine or measured positions involved."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
import empty_series as series
import rapfi_reply2_match as runner
from rapfi_match import pack, sha
import verify_rapfi as v
import verify_reply2_match as check

PIN = "3"*64
CLOCK = dict(about_seen=1,about_sent=1,marker="MESSAGE Transposition table full: 0.0%")
STONES = [[6,7],[6,4],[4,2],[0,0],[7,7],[1,0],[8,7],[2,0],[9,7],[3,0],[10,7]]


def fixture():
    raw = pack(dict(variant="swap2",pairs=1,starts=check.PLAN))
    m = dict(variant="swap2", rule="standard", size=15, schema=42, mode=check.MODE,
             opponent="stock-native-swap2", candidate="lab1-reply2-native",
             candidate_sha256=check.CANDIDATE, code=check.CODE, openings=check.PLAN,
             openings_sha256=sha(raw), turn_ms=500, margin_ms=150, engine_ms=350,
             threads=1, hash_kib=16384, strength=100, pondering=False, cpus=[0],
             baseline_sha256=check.STOCK, nonce="c"*64,
             assets={**v.FIXED_ASSETS,"model210901.bin":runner.core.CLASSICAL["0.44.01"]},
             created_utc="2026-12-12T00:00:00+00:00")
    return m, raw


def coords(i):
    return "%d,%d"%(i%15,i//15)


def detail(window):
    lines = []
    for depth,(score,m,n) in enumerate([window[0],window[0],*window],2):
        lines.extend(["INFO PV 0","INFO NUMPV 1",f"INFO DEPTH {depth}",f"INFO SELDEPTH {depth}",
                      "INFO NODES 10","INFO TOTALNODES 20","INFO TOTALTIME 5","INFO SPEED 500",
                      f"INFO EVAL {score}","INFO WINRATE 0.5",f"INFO BESTLINE {coords(m)} {coords(n)}",
                      "INFO PV DONE"])
    return lines


def event(name,depth,window):
    return f"MESSAGE SWAP2_{name} {depth} "+" ".join(str(v) for row in window for v in row)


def reply(h,role,text,branch):
    if not h:
        return [],[]
    root = [[-12 if text=="SWAP" else 12,0 if h==3 else 1,112 if h==3 else 113]]*4
    if role=="baseline":
        return detail(root),[]
    if branch=="native":
        action = "swap" if text=="SWAP" else "keep"
        return detail(root),[event("DIRECT",7,root),f"MESSAGE SWAP2_REPLY 3 native {action}"]
    root = [[40,15,112],[45,0,112],[41,0,112],[25,0,112]]
    lock = [[s,113,2] for s in (90,70,80,-25)]
    msgs = [event("DIRECT",7,root),"MESSAGE SWAP2_START lock 6 0 -1 20 315",
            event("LOCK",6,lock),"MESSAGE SWAP2_FLOORS -90 -45 1"]
    if branch=="clock":
        msgs.append("MESSAGE SWAP2_REPLY 3 clock keep")
    elif branch=="incomplete":
        msgs = msgs[:2]+[event("LOCK",5,lock),"MESSAGE SWAP2_REPLY 3 incomplete keep"]
    else:
        accept = branch=="offer"
        msgs.extend(["MESSAGE SWAP2_START balance 5 0 -1 30 305",
                     event("BALANCE",5,[[6,112,1]]*4),
                     "MESSAGE SWAP2_START confirm 5 0 112 40 295",
                     event("EXTRA",5,[[7 if accept else 45,1,113]]*4),
                     "MESSAGE SWAP2_REPLY 3 "+("better offer" if accept else "decline swap")])
    return detail(root),msgs


def synthetic(m,n,choices,branch="native",pin=PIN):
    negotiation = iter([check.BOOK[0],*choices])
    rows = [series.header(m,pin,n)]
    journal = series.Journal(None,m,rows[0])
    journal.write = rows.append

    def intent(command,**info):
        rows.append(dict(t="intent",command=command,**info))

    journal.intend = intent

    class Stub:
        def __init__(self,role):
            self.role = role
            label = " Gomoku-Lab 1 Swap2Reply-v2" if role=="candidate" else ""
            identity = f'name="Rapfi", version="0.44.01 TEST{label}", author="Synthetic", country="test"'
            rows.append(dict(t="ready",role=role,about=identity,commands=runner.core.commands(m),
                             messages=["MESSAGE Load config from config.toml",
                                       "MESSAGE Evaluator set to mix9svq.",
                                       "MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4",
                                       "MESSAGE Evaluator Eval[Black]: 0",
                                       "MESSAGE Transposition table cleared."]))

        def timed(self,text,messages):
            t = 100_000_000*len(rows)
            return dict(reply=text,messages=messages,start_ns=t,read_ns=t+70_000_000,
                        elapsed_ns=70_000_000,idle_ns=t+71_000_000,**CLOCK)

        def negotiate(self,command):
            text = next(negotiation)
            info,messages = reply(len(journal.moves),self.role,text,branch)
            return dict(info=info,**self.timed(text,messages))

        def reset_opening(self):
            return dict(t="reset",role=self.role,command=runner.reset_command(self.role),
                        **self.timed("OK",["MESSAGE Transposition table cleared."]))

        def move(self,command):
            xy = STONES[len(journal.moves)]
            return dict(xy=xy,**self.timed("%d,%d"%tuple(xy),[]))

    engines = {role:Stub(role) for role in v.ROLES}
    result,reason = runner.play(journal,engines)
    for role in v.ROLES:
        rows.append(dict(t="close",role=role,clean=True,exit=0,stderr_sha256=v.EMPTY_DIGEST))
    rows.append(dict(t="end",result=result,reason=reason,plies=len(journal.moves)))
    return rows


def encode(rows):
    return b"".join(map(pack,rows))


class ReplyPairTests(unittest.TestCase):
    def test_frozen_inputs(self):
        m,raw = fixture()
        check.validate(m,raw)
        self.assertEqual(runner.BINARY,check.CANDIDATE)
        self.assertEqual(runner.MODE,check.MODE)
        for file,pin in m["code"].items():
            self.assertEqual(sha((ROOT/"tools"/file).read_bytes()),pin)
        for delta in (dict(threads=2),dict(hash_kib=131072),dict(cpus=[1,2]),dict(turn_ms=501),
                      dict(seed=1),dict(candidate_sha256=check.STOCK),dict(pondering=True)):
            with self.subTest(delta=delta),self.assertRaises(ValueError):
                check.validate(dict(m,**delta),raw)

    def test_direct_and_offer_ownership(self):
        m,_ = fixture()
        for n,choices,branch,color in (
            (1,("SWAP",),"native",2),(1,("0,0",),"native",1),
            (2,("SWAP",),"native",1),(2,("0,0",),"native",2),
            (2,("0,0 7,7","SWAP"),"offer",2),(2,("0,0 7,7","1,0"),"offer",1),
            (2,("SWAP",),"decline",1),(2,("0,0",),"incomplete",2),(2,("0,0",),"clock",2)):
            with self.subTest(seat=n,choices=choices,branch=branch):
                rows = synthetic(m,n,choices,branch)
                game = check.replay(encode(rows),m,PIN,n,{})
                self.assertEqual((game["candidate_seat"],game["candidate_color"]),(n,color))
                self.assertEqual(game["result"],"win" if color==1 else "loss")
                self.assertEqual(game["plies"],11)
                self.assertEqual(sum(r["t"]=="intent" and r["command"].startswith("BOARD")
                                     for r in rows),2)
                status = "stock" if n==1 else "better" if branch=="offer" else branch
                self.assertEqual(game["choices"][1]["status"],status)
                self.assertEqual(game["choices"][1].get("changed_from_direct",False),
                                 branch in ("offer","decline"))

    def test_unreplaced_faults(self):
        m,_ = fixture()
        for choices in (("6,7",),("0,0 0,0",),("0,0 7,7","SWAP SWAP"),
                        ("1,2 2,3 3,4",),("0,0 7,7","0,0"),("15,1",),("01,1",)):
            with self.subTest(choices=choices),self.assertRaises(ValueError):
                synthetic(m,2,choices)
        with self.assertRaises(ValueError):
            runner.exchange(0,"SWAP","candidate")
        short = [series.header(m,PIN,1),dict(t="end",result="invalid",plies=0,reason="timeout")]
        self.assertEqual(check.replay(encode(short),m,PIN,1,{})["result"],"invalid")

    def test_transcript_mutations(self):
        m,_ = fixture()
        ref = synthetic(m,2,("0,0 7,7","SWAP"),"offer")
        for i,row in enumerate(ref):
            change = {"start":{"candidate_seat":1},"ready":{"commands":[]},
                      "intent":{"command":"BEGIN"},"choice":{"elapsed_ns":False},
                      "ownership":{"candidate_color":1},"reset":{"command":"RESTART"},
                      "move":{"role":"other"},"close":{"exit":1},"end":{"result":"win"}}
            with self.subTest(index=i),self.assertRaises(ValueError):
                rows = deepcopy(ref)
                rows[i].update(change[row["t"]])
                check.replay(encode(rows),m,PIN,2,{})
        for index,bad in ((0,dict(candidate_color=2)),(4,dict(reply=check.BOOK[1])),
                          (6,dict(before=5)),(6,dict(reply="0,0 7,6")),(6,dict(command="BEGIN")),
                          (6,dict(messages=[])),(6,dict(info=ref[6]["info"][:-1])),
                          (6,dict(marker="MESSAGE Transposition table full: 9.0%")),
                          (6,dict(start_ns=550_000_000,read_ns=1_050_000_001,
                                  elapsed_ns=500_000_001,idle_ns=1_050_000_002)),
                          (6,dict(idle_ns=850_000_000)),(8,dict(reply="0,0"))):
            with self.subTest(index=index,bad=bad),self.assertRaises(ValueError):
                rows = deepcopy(ref)
                rows[index].update(bad)
                check.replay(encode(rows),m,PIN,2,{})
        for j,line in ((1,"MESSAGE SWAP2_START lock 6 0 -1 20 350"),
                       (1,"MESSAGE SWAP2_START lock 6 0 -1 20 312"),
                       (3,"MESSAGE SWAP2_FLOORS -90 -45 0"),
                       (4,"MESSAGE SWAP2_START balance 5 0 -1 30 315"),
                       (6,"MESSAGE SWAP2_START confirm 5 0 111 40 295"),
                       (7,event("EXTRA",5,[[45,1,113]]*4)),
                       (8,"MESSAGE SWAP2_REPLY 3 clock offer")):
            with self.subTest(event=j),self.assertRaises(ValueError):
                rows = deepcopy(ref)
                rows[6]["messages"][j] = line
                check.replay(encode(rows),m,PIN,2,{})
        rows = deepcopy(ref)
        rows[6]["info"][-4] = "INFO EVAL -25"
        with self.assertRaises(ValueError):
            check.replay(encode(rows),m,PIN,2,{})

    def test_two_white_losses_stand(self):
        m,raw = fixture()
        pre = sha(pack(m))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out/"manifest.json").write_bytes(pack(m))
            (out/"openings.json").write_bytes(raw)
            files,ledger = {},[]
            for n,choice in enumerate(("SWAP","0,0"),1):
                name = f"game-{n:03d}.jsonl"
                blob = encode(synthetic(m,n,(choice,),pin=pre))
                (out/name).write_bytes(blob)
                files[name] = sha(blob)
                ledger.append(dict(file=name,sha256=sha(blob),manifest_sha256=pre))
            (out/".lock").write_bytes(encode(ledger))
            summary = dict(runner.core.report(pre,files,["loss","loss"],2),mode=m["mode"],
                           variant="swap2",native_stock=True,qualification=False)
            (out/"summary.json").write_bytes(pack(summary))
            proof = check.audit(out,pre,sha(pack(summary)))
            self.assertEqual((proof["candidate_black"],proof["candidate_white"]),(0,2))
            self.assertEqual((proof["candidate_receiver_decisions"],proof["candidate_overrides"]),(1,0))
            self.assertEqual(proof["distinct_H3"],1)
            self.assertIs(proof["qualification"],False)
            for update in (dict(qualification=True),dict(native_stock=False),dict(wins=2),
                           dict(planned=3),dict(files={**files,"game-003.jsonl":PIN})):
                bad = dict(summary,**update)
                (out/"summary.json").write_bytes(pack(bad))
                with self.assertRaises(ValueError):
                    check.audit(out,pre,sha(pack(bad)))
            (out/"summary.json").write_bytes(pack(summary))
            (out/"game-001.jsonl").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                check.audit(out,pre,sha(pack(summary)))


if __name__=="__main__":
    unittest.main()
