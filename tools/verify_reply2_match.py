#!/usr/bin/env python3
"""Read-only, no engine/runner import: audit native Reply-v2 seat, decision, clock and game receipts."""
import argparse
from collections import Counter
import json
from pathlib import Path

import verify_rapfi as v
from verify_rapfi import require, fields, read, digest, parse
from verify_empty_match import BOOK, COMMON, STOCK, boundary
from verify_reply2_opening import point, response

MODE = "swap2-reply2-native-500ms"
CANDIDATE = "f6e9198208de5c909abfa60b2e04a8b78c8d4ebad77348262249fa4bd50d415e"
CODE = {**COMMON,"rapfi_reply2_match.py":"80274a5e254919f370f2b9e237a99d6b35f59c5e84a4f5694cee3cdc2fea8898"}
PLAN = [dict(id="swap2-empty-01",moves=[])]


def validate(m, raw):
    fields(m, schema=42, mode=MODE, variant="swap2", size=15, rule="standard",
           opponent="stock-native-swap2", candidate="lab1-reply2-native",
           candidate_sha256=CANDIDATE, baseline_sha256=STOCK, code=CODE,
           threads=1, hash_kib=16384, turn_ms=500, engine_ms=350, margin_ms=150,
           openings=PLAN, openings_sha256=digest(raw))
    require(len(m["cpus"])==1 and v.exact(parse(raw),dict(variant="swap2",pairs=1,starts=PLAN)),
            "expected one CPU, no opening, no move or seed selection")
    require(v.MODEL_VERSIONS.get(m["assets"]["model210901.bin"])=="0.44.01", "model mismatch")
    # Reuse the immutable independent verifier's machine/asset checks. Never
    # reinterpret this as a v1 game: it has different negotiation and evidence.
    common = {k:r for k,r in m.items() if k not in ("variant","opponent","candidate")}
    template = dict(rule="standard",size=15,openings=[dict(id="empty", moves=[])])
    data = json.dumps(template).encode()
    common.update(schema=1, mode="diagnostic", code=v.V1_CODE,
                  openings=template["openings"], openings_sha256=digest(data))
    v.validate_manifest(common,data)



def shape(row):
    """Disallow hidden extra commands or a second clock on an otherwise valid record."""
    observation = " reply messages start_ns read_ns elapsed_ns idle_ns about_seen about_sent marker"
    schemas = {
        "start": "manifest_sha256 game opening_id candidate_seat",
        "ready": "role about commands messages",
        "intent": "role command "+("before" if "before" in row else "color ply"),
        "choice": "role before info"+observation,
        "ownership": "candidate_seat candidate_color black plies",
        "reset": "role command"+observation,
        "move": "role color ply xy"+observation,
        "close": "role exit clean stderr_sha256",
        "end": "result reason plies",
    }
    require(row.get("t") in schemas and set(row)=={"t",*schemas[row["t"]].split()}, "extra or missing fields")


def timed(row, last, ms):
    a,b,c,d = [row[k] for k in ("start_ns","read_ns","elapsed_ns","idle_ns")]
    require(all(type(vv) is int for vv in (a,b,c,d)) and last<=a<b<=d
            and 0<c==b-a<=ms*1_000_000, "overlapping or expired clock")
    boundary(row)
    return d


def opening(rest, seat, stones, moves):
    first = v.ROLES[2-seat]
    second = v.ROLES[seat-1]
    k = last = peak = 0
    decisions = []
    for actor in (first,second,first):
        h = len(moves)
        require(h in (0,3,5) and k+1<len(rest), "missing opening response")
        pre = "INFO swap2_reply 2\n" if actor=="candidate" else ""
        body = "".join("%d,%d,%d\n"%(*p,1+(i&1)) for i,p in enumerate(moves))
        cmd = pre+"INFO show_detail 2\nSWAP2BOARD\n"+body+"DONE"
        fields(rest[k],t="intent",command=cmd,before=h,role=actor)
        row = rest[k+1]
        fields(row,t="choice",before=h,role=actor)
        last = timed(row,last,500)
        peak = max(peak,row["elapsed_ns"])
        text = row["reply"]
        require(type(text) is str and (h or text in BOOK), "non-book or malformed proposal")
        decisions.append(response(row,moves))
        k += 2
        if text=="SWAP":
            require(h>0, "initial exchange")
            black = actor
            break
        places = list(map(point,text.split(" ")))
        require(len(places) in {0:{3},3:{1,2},5:{1}}[h], "illegal count")
        for p in places:
            require(not v.play(stones,p,1+len(moves)%2,"standard"), "terminal in negotiation")
            moves.append(p)
        if len(places)==1:
            black = second if actor==first else first
            break
    else:
        raise ValueError("missing final color")
    color = 1 if black=="candidate" else 2
    require(k+2<len(rest), "missing board reset")
    fields(rest[k],t="ownership",candidate_seat=seat,candidate_color=color,
           black=black,plies=len(moves))
    k += 1
    for role in v.ROLES:
        pre = "INFO swap2_reply 0\n" if role=="candidate" else ""
        reset = pre+"INFO show_detail 0\nINFO rule 1\nYXHASHCLEAR\nRESTART"
        row = rest[k]
        fields(row,t="reset",role=role,reply="OK",command=reset,
               marker="MESSAGE Transposition table full: 0.0%")
        last = timed(row,last,30000)
        require("MESSAGE Transposition table cleared." in row["messages"]
                and not any("SWAP2_" in s for s in row["messages"]), "not a clean reset")
        k += 1
    return k,last,peak,color,decisions


def replay(blob, m, pin, game, versions):
    require(blob.endswith(b"\n"), "torn game")
    rows = [parse(line) for line in blob[:-1].split(b"\n")]
    require(2<=len(rows)<=460 and game in (1,2), "invalid game")
    seat = game  # Exactly 2 games. Seat is deliberately not a final color.
    fields(rows[0],t="start",manifest_sha256=pin,game=game,
           opening_id="swap2-empty-01",candidate_seat=seat)
    require(len(rows[0])==5 and not any(r["t"] in ("start","end") for r in rows[1:-1]),
            "ambiguous opening or concatenated record")
    end = rows[-1]
    fields(end,t="end")
    if end["result"]=="invalid":
        require(type(end["reason"]) is str and end["reason"] and type(end["plies"]) is int
                and 0<=end["plies"]<=225, "invalid game lacks quarantine reason")
        return dict(game=game,candidate_seat=seat,result="invalid",reason=end["reason"])
    require(len(rows)>=21, "incomplete game")
    for row in rows:
        shape(row)
    for j,role in enumerate(v.ROLES):
        about = v.setup(rows[j+1],role,m)
        require(versions.setdefault(role,about)==about, "build changed between seats")
        require(("Gomoku-Lab 1 Swap2Reply-v2" in about)==(role=="candidate")
                and ("Gomoku-Lab" in about)==(role=="candidate"), "wrong binary identity")
        fields(rows[j-3], t="close",role=role,exit=0,clean=True,stderr_sha256=v.EMPTY_DIGEST)
    rest = rows[3:-3]
    stones,moves = {1:set(),2:set()},[]
    k,last,peak,color,choices = opening(rest,seat,stones,moves)
    prefix = moves.copy()
    winner,used = None,set()
    while k<len(rest):
        require(k+1<len(rest) and winner is None and len(moves)<225, "missing or post-terminal move")
        to_move = 1+len(moves)%2
        role = "candidate" if color==to_move else "baseline"
        meta = dict(role=role,color=to_move,ply=len(moves)+1)
        fields(rest[k],t="intent",command=v.next_command(moves,role not in used),**meta)
        row = rest[k+1]
        p = v.check_move(row,meta,last,500)
        last = timed(row,last,500)
        require(not any("SWAP2_" in s for s in row["messages"]), "negotiation leaked into play")
        peak = max(peak,row["elapsed_ns"])
        if v.play(stones,p,to_move,"standard"):
            winner = to_move
        moves.append(p)
        used.add(role)
        k += 2
    require(used==set(v.ROLES) and (winner is not None or len(moves)==225), "nonterminal draw")
    result = "draw" if winner is None else "win" if winner==color else "loss"
    fields(end,result=result,plies=len(moves),reason="five" if winner else "full")
    return dict(game=game,candidate_seat=seat,candidate_color=color,opening=prefix,
                choices=choices,peak_decision_ns=peak,result=result,plies=len(moves))


def audit(folder, pre, post, **paths):
    require(folder.is_dir() and not folder.is_symlink(), "bad output path")
    raw, tail = read(folder/"manifest.json"), read(folder/"summary.json")
    require(digest(raw)==pre and digest(tail)==post, "pre/post evidence mismatch")
    m,s = parse(raw),parse(tail)
    validate(m,read(folder/"openings.json"))
    checked = v.verify_inputs(m,**paths)
    fields(s, manifest_sha256=pre,variant="swap2",mode=MODE,native_stock=True,
           qualification=False,planned=2)
    require(set(s)==set("manifest_sha256 variant mode native_stock qualification planned files wins "
                        "losses draws invalid completed state".split()), "unexpected result field")
    raw_ledger = read(folder/".lock")
    require(raw_ledger.endswith(b"\n"), "torn ledger")
    ledger = [parse(line) for line in raw_ledger[:-1].split(b"\n")]
    require(1<=len(ledger)<=2 and len(ledger)==len(s["files"])
            and set(s["files"])=={p.name for p in folder.glob("game-*")}, "missing or extra game")
    versions, games = {}, []
    for i,row in enumerate(ledger,1):
        name = f"game-{i:03d}.jsonl"
        blob = read(folder/name,64<<20)
        require(digest(blob)==s["files"][name], "journal changed")
        fields(row,file=name,sha256=digest(blob),manifest_sha256=pre)
        require(len(row)==3,"unexpected ledger field")
        game = replay(blob,m,pre,i,versions)
        require(game["result"]!="invalid" or i==len(ledger), "game after technical invalid")
        games.append(game)
    scores = Counter(g["result"] for g in games)
    valid = [g for g in games if g["result"]!="invalid"]
    fields(s,wins=scores["win"],losses=scores["loss"],draws=scores["draw"],invalid=scores["invalid"],
           completed=len(valid),state="invalid" if scores["invalid"] else "complete")
    require(len(valid)==2 or scores["invalid"]==1, "incomplete trial")
    color_counts = Counter(g["candidate_color"] for g in valid)
    active = [c for g in valid for c in g["choices"] if c["role"]=="candidate" and c["before"]]
    return dict(mode=MODE,qualification=False,execution_attested=False,
                audit="quarantine" if scores["invalid"] else "consistent",
                checked_inputs=checked,manifest_sha256=pre,summary_sha256=post,
                games=games,planned=2,completed=len(valid),wins=s["wins"],losses=s["losses"],
                draws=s["draws"],invalid=s["invalid"],candidate_black=color_counts[1],
                candidate_white=color_counts[2],candidate_receiver_decisions=len(active),
                candidate_audits_started=sum(bool(c["stages"]) for c in active),
                candidate_clock_fallbacks=sum(c["status"]=="clock" for c in active),
                candidate_incomplete_fallbacks=sum(c["status"]=="incomplete" for c in active),
                candidate_pair_offers=sum(c["status"]=="better" for c in active),
                candidate_overrides=sum(c.get("changed_from_direct",False) for c in active),
                distinct_H3=len({tuple(g["opening"][:3]) for g in valid}))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--manifest-sha256",required=True)
    p.add_argument("--summary-sha256",required=True)
    for flag in ("baseline","candidate","code","assets"):
        p.add_argument("--"+flag,type=Path)
    a = p.parse_args()
    print(json.dumps(audit(a.folder,a.manifest_sha256,a.summary_sha256,baseline=a.baseline,
                           candidate=a.candidate,assets=a.assets,code=a.code),indent=2))
