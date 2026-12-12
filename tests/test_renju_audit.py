"""Small synthetic adjudication, R1, and evidence tests. Never invokes an engine."""
from __future__ import annotations

from collections import Counter
from itertools import islice
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import audit_renju_screen as r1
import renju_trace as trace
import verify_rapfi as v
import verify_renju_match as verifier
from renju_trace import packed
from verify_rapfi import digest


P = (7,7)
CROSS = {(6,7),(8,7),(7,6),(7,8)}
SINGLE = {(4,7)}
H = {(x,7) for x in (3,4,5,6,8)}
STRIPE = {(7,y) for y in (4,5,6,8)}
OTHER = {(9,6),(9,8),(8,6),(10,8)}


class Legality(unittest.TestCase):
    def check(self, black, white, p, color, expected):
        for mirror in (False,True):
            for turn in range(4):
                def transform(pt):
                    x,y = pt
                    if mirror:
                        x = 14-x
                    for _ in range(turn):
                        x,y = 14-y,x
                    return x,y
                stones = {1:set(map(transform,black)),2:set(map(transform,white))}
                before = {k:set(value) for k,value in stones.items()}
                self.assertEqual(trace.agree(stones,transform(p),color),
                                 (expected,trace.SPANS[expected]))
                self.assertEqual(before,stones)

    def test_exact_five_priority_both_colors(self):
        self.check(H,set(),P,1,"overline")
        self.check(set(),H,P,2,"win")
        self.check(H|STRIPE,set(),P,1,"win")
        self.check(STRIPE | {(x,7) for x in (3,4,6,9,10)},set(),P,1,"win")
        self.check(CROSS|{(i,i) for i in (4,5,6,8)},set(),P,1,"win")

    def test_deduplicate_stones_not_endpoints_or_directions(self):
        self.check({(5,7),(6,7),(8,7)},set(),P,1,"legal")
        self.check({(x,7) for x in (3,4,6,9,10)},set(),P,1,"double_four")
        self.check(CROSS|{(5,7),(7,5)},set(),P,1,"double_four")
        self.check(CROSS,set(),P,1,"double_three")
        self.check(CROSS,{(5,7)},P,1,"legal")
        self.check(CROSS|{(3,7),(11,7)},set(),P,1,"legal")
        self.check({(0,7),(1,7),(2,6),(2,8)},set(),(2,7),1,"legal")
        self.check({P},set(),P,2,"occupied")

    def test_three_cannot_extend_to_concurrent_win_or_foul(self):
        # (4,7) blocks an open four via (5,7); only (9,7) remains.
        for ys,kind in (((5,6,8,9),"win"), ((5,6,8),"double_four"), ((4,5,6,8,9),"overline")):
            b = CROSS|{(9,y) for y in ys}
            self.check(b|{P},SINGLE,(9,7),1,kind)
            self.check(b,SINGLE,P,1,"legal")

    def test_nested_double_three_reverses_legality(self):
        b = CROSS|OTHER
        self.check(b|{P},SINGLE,(9,7),1,"double_three")
        self.check(b,SINGLE,P,1,"legal")
        # Block one of the nested three's extensions. The only other one
        # (9,9) makes two fours, so (9,7) becomes legal, making P a real 3x3.
        b |= {(8,9),(10,9),(12,9)}
        w = SINGLE|{(9,4)}
        self.check(b|{P,(9,7)},w,(9,9),1,"double_four")
        self.check(b|{P},w,(9,7),1,"legal")
        self.check(b,w,P,1,"double_three")

    def test_trace_not_a_tournament_or_match(self):
        def replay(moves,**extra):
            return trace.review(packed(dict(rule="renju",size=15,moves=moves,**extra)))
        win = [[7,7],[0,0],[6,7],[2,0],[8,7],[4,0],[9,7],[6,0],[5,7]]
        out = replay(win)
        self.assertEqual(out["terminal"],"black-five")
        self.assertFalse(out["match_score"])
        for moves in ([],[[1,2]],[[7,7],[7,7]],[[7,7],"PASS"],[[7,7],[True,3]],
                      [[7,7],[-1,8]],[[7,7],[15,8]],win+[[3,4]]):
            self.assertRaises(v.BadRecord,replay,moves)
        self.assertRaises(v.BadRecord,replay,win,swap=True)
        self.assertRaises(v.BadRecord,replay,win,opening="RIF")

    def test_disagreement_does_not_use_majority(self):
        with patch.object(trace.span,"classify",return_value="win"):
            self.assertRaises(v.BadRecord,trace.Position,[[7,7]])


def messages():
    return ["MESSAGE Load config from config.toml","MESSAGE Evaluator set to mix9svq.",
            *["MESSAGE mix9svq nnue: load weight from "+n for n in v.NETWORKS["renju"]],
            "MESSAGE mix9svq nnue: weight loaded in 1 ms","MESSAGE Evaluator Eval[Black]: 0",
            "MESSAGE Transposition table cleared."]


def about():
    return 'name="Rapfi", version="0.44.01 (synthetic)", author="test", country="test"'


def reply(xy,i,lines=None):
    return dict(xy=list(xy),reply="%d,%d"%tuple(xy),messages=lines or [],start_ns=100*i,
                read_ns=100*i+42,elapsed_ns=42,about_sent=1,about_seen=1,
                marker="MESSAGE Transposition table full: 0.0%")


def close(role):
    return dict(t="close",role=role,stderr_sha256=digest(b""),exit=0,clean=True)


def depth(d,x):
    return f"MESSAGE Depth {d}-15 | Eval {x} | Time 1ms"


def stock_trace(folder, root, protocol, blocked):
    # Synthetic seed/stock replies only. No real opening data involved.
    seed = b"synthetic".ljust(32,b"!")
    extra = packed([])
    reg = dict(format="renju-r1-registration",protocol_sha256=digest(protocol),
               seed_sha256=digest(seed),blocked_sha256=digest(blocked),additional_sha256=digest(extra),
               code={k:h for k,h in verifier.CODE.items() if k!="rapfi_renju_match.py"},
               stock_sha256=r1.STOCK,assets=r1.DEV_ASSETS,max_depth=13,profile=dict(r1.PROFILE,cpus=[6]))
    rh = digest(packed(reg))
    rows = [dict(t="r1",registration_sha256=rh)]
    chosen,entries,groups,extra_seen = [],[],Counter(),False
    for i,(k,key,moves,_) in enumerate(islice(r1.proposals(seed,set()),40),1):
        group = len(moves)%2
        groups[group] += 1
        score = 125 if groups[group]==1 else -140
        lines = [depth(7,55),depth(10,-350),depth(13,score)]
        rows += [dict(t="intent",trial=i,k=k,key=key),
                 dict(t="result",trial=i,about=about(),setup=messages(),
                      decision=reply([0,0],i,lines),close=close("baseline"))]
        if groups[group]<=2 or not extra_seen:
            extra_seen |= groups[group]>2
            chosen.append(dict(trial=i,k=k,depths=[55,-350,score]))
            entries.append(dict(id=f"r1-{k:06d}",moves=moves))
        if groups[0]>=2 and groups[1]>=2 and extra_seen:
            break
    if len(entries)!=5:
        raise AssertionError("insufficient synthetic coverage")
    raw = packed(dict(rule="renju",size=15,openings=entries))
    journal = b"".join(map(packed,rows))
    receipt = dict(format="renju-r1-receipt",registration_sha256=rh,journal_sha256=digest(journal),
                   state="complete",trials=i,counts=dict(early=0,mate=0,eligible=i,outside=0),
                   chosen=chosen,split_sha256=digest(raw))
    for name,data in (("seed.bin",seed),("protocol.md",protocol),("additional.json",extra),
                      ("blocked.json",blocked),("registration.json",packed(reg)),
                      ("stock.jsonl",journal),("receipt.json",packed(receipt)),("openings.json",raw)):
        (folder/name).write_bytes(data)
    (root/"screen-registration.json").write_bytes(packed(reg))
    (root/"screen-receipt.json").write_bytes(packed(receipt))
    return entries,dict(registration_sha256=rh,receipt_sha256=digest(packed(receipt)))


def moves_for(state, winning):
    line = iter((x,0) for x in range(5))
    distraction = iter((x,14) for x in (0,3,6,9,12))
    while state.terminal is None:
        color = 1+len(state.history)%2
        yield list(next(line if winning==color else distraction))


def simulate(m,mh,n,outcome):
    entry = m["openings"][(n-1)//2]
    state = trace.Position(entry["moves"])
    candidate = 1+(n-1)%2
    winner = candidate if outcome=="win" else 3-candidate
    rows = [dict(t="start",game=n,manifest_sha256=mh,opening_id=entry["id"],candidate_color=candidate),
            dict(t="opening",plies=len(state.history),position_sha256=state.digest())]
    for role in v.ROLES:
        rows.append(dict(t="ready",role=role,commands=v.commands(m),about=about(),messages=messages()))
    used = set()
    for i,pt in enumerate(moves_for(state,winner),1):
        color = 1+len(state.history)%2
        role = "candidate" if candidate==color else "baseline"
        common = dict(color=color,role=role,ply=1+len(state.history))
        cmd = v.next_command(state.history,role not in used)
        rows.append(dict(t="intent",command=cmd,**common))
        if outcome=="invalid":
            break
        rows += [dict(t="move",**common,**reply(pt,i)),state.place(pt)]
        used.add(role)
    rows += [close(role) for role in v.ROLES]
    rows.append(dict(t="end",result=outcome,plies=len(state.history),
                     reason="five" if outcome!="invalid" else "pass or timeout"))
    return rows


class Wire(unittest.TestCase):
    def setup_series(self,results,study=False,tamper=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        folder = root/"study"
        screen,mode = None,verifier.DIAG
        entries = [dict(id="wire",moves=[[7,7],[8,7]])]
        if study:
            folder.mkdir()
            # Use test-only pins; no media, engines or real stock evidence.
            protocol = b"synthetic, not an engine test"
            blocked = packed(sorted(digest(packed(i)) for i in range(1948)))
            for attr,value in (("PROTOCOL",digest(protocol)),("BLOCKED",digest(blocked))):
                handle = patch.object(r1,attr,value)
                handle.start()
                self.addCleanup(handle.stop)
            entries,screen = stock_trace(folder,root,protocol,blocked)
            mode = verifier.STUDY
        openings = packed(dict(rule="renju",size=15,openings=entries))
        m = dict(schema=3,rule="renju",size=15,openings=entries,mode=mode,code=verifier.CODE,
                 semantics=dict(verifier.SEMANTICS),screen=screen,openings_sha256=digest(openings),
                 baseline_sha256=r1.STOCK,candidate_sha256="c"*64,assets=r1.DEV_ASSETS,
                 created_utc="2026-12-12T00:00:00+00:00",nonce="7"*64,cpus=[1],threads=1,
                 strength=100,pondering=False,turn_ms=20000,margin_ms=500,engine_ms=19500,hash_kib=32768)
        mh = digest(packed(m))
        (root/"manifest.json").write_bytes(packed(m))
        (root/"openings.json").write_bytes(openings)
        files,ledger = {},[]
        for n,result in enumerate(results,1):
            rows = simulate(m,mh,n,result)
            if n==1 and tamper:
                tamper(rows)
            raw = b"".join(map(packed,rows))
            name = f"game-{n:03d}.jsonl"
            files[name] = digest(raw)
            (root/name).write_bytes(raw)
            ledger.append(packed(dict(manifest_sha256=mh,file=name,sha256=files[name])))
        (root/".lock").write_bytes(b"".join(ledger))
        invalid = results.count("invalid")
        s = dict(schema=3,mode=mode,manifest_sha256=mh,files=files,planned=2*len(entries),
                 wins=results.count("win"),losses=results.count("loss"),draws=0,
                 completed=len(results)-invalid,invalid=invalid,state="invalid" if invalid else "complete")
        (root/"summary.json").write_bytes(packed(s))
        pins = dict(manifest_sha256=mh,summary_sha256=digest(packed(s)),
                    openings_sha256=digest(openings))
        if study:
            pins.update(screen_registration_sha256=screen["registration_sha256"],
                        screen_receipt_sha256=screen["receipt_sha256"],screen_dir=folder)
        return root,pins

    def test_no_diagnostic_promotion_or_v1_downgrade(self):
        path,pins = self.setup_series(["win","win"])
        report = verifier.audit(path,**pins)
        self.assertEqual((report["wins"],report["completed"]),(2,2))
        self.assertFalse(report["pinned_move_only_threshold_met"])
        self.assertFalse(report["rif_acceptance"])
        self.assertRaises(v.BadRecord,v.audit,path)

    def test_quarantine_refuses_retry(self):
        path,pins = self.setup_series(["invalid"])
        got = verifier.audit(path,**pins)
        self.assertEqual((got["wins"],got["invalid"],got["completed"]),(0,1,0))
        path,pins = self.setup_series(["invalid","win"])
        self.assertRaises(v.BadRecord,verifier.audit,path,**pins)

    def test_resealed_tampering_fails(self):
        for mutate in (lambda x:x[1].update(plies=0),lambda x:x[2]["messages"].pop(2),
                       lambda x:x[3]["messages"].pop(4),
                       lambda x:x[2]["commands"].__setitem__(1,"INFO rule 1"),
                       lambda x:x[4].update(role="candidate" if x[4]["role"]=="baseline" else "baseline"),
                       lambda x:x[5].update(reply="PASS"),lambda x:x[6].update(accepted=1),
                       lambda x:x[6].update(position_sha256="a"*64),lambda x:x[6].update(span="win"),
                       lambda x:x[6].update(windows="illegal"),lambda x:x.pop(6),
                       lambda x:x[-1].update(result="draw")):
            path,pins = self.setup_series(["win","loss"],tamper=mutate)
            self.assertRaises(v.BadRecord,verifier.audit,path,**pins)

    def test_pinned_threshold_never_rif(self):
        path,pins = self.setup_series(["win"]*9+["loss"],study=True)
        self.assertFalse(verifier.audit(path)["pinned_move_only_threshold_met"])
        got = verifier.audit(path,**pins)
        self.assertTrue(got["stock_screen_replayed"])
        self.assertTrue(got["pinned_move_only_threshold_met"])
        self.assertFalse(got["rif_acceptance"])
        self.assertFalse(got["execution_provenance_verified"])
        without_study = {k:v for k,v in pins.items() if k!="screen_dir"}
        self.assertFalse(verifier.audit(path,**without_study)["pinned_move_only_threshold_met"])
        (pins["screen_dir"]/"stock.jsonl").write_bytes(b"forged\n")
        self.assertRaises(v.BadRecord,verifier.audit,path,**pins)

    def test_nine_wins_plus_invalid_is_not_ten(self):
        path,pins = self.setup_series(["win"]*9+["invalid"],study=True)
        got = verifier.audit(path,**pins)
        self.assertFalse(got["pinned_move_only_threshold_met"])
        self.assertEqual((got["completed"],got["invalid"]),(9,1))

    def test_mate_anywhere_and_depth_gates(self):
        happy = [depth(7,350),depth(10,-350),depth(13,-75)]
        self.assertEqual(r1.gate(happy)[0],"eligible")
        self.assertEqual(r1.gate(happy[:-1])[0],"early")
        self.assertEqual(r1.gate([depth(3,"+M2")]+happy)[0],"mate")
        self.assertEqual(r1.gate(happy+["MESSAGE Speed 2 | Depth 13-16 | Eval -M8 |"])[0],"mate")
        self.assertEqual(r1.gate(happy[:-1]+[depth(13,251)])[0],"outside")
        self.assertRaises(v.BadRecord,r1.gate,happy+happy)


if __name__=="__main__":
    unittest.main()
