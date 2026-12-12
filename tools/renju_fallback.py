#!/usr/bin/env python3
"""Synthetic ordinary Renju root legality diagnostic. No game or acceptance result.

Run 'host' without an engine, 'run' only with independently pinned local builds,
or 'verify' to recompute the host classifications and audit logged observations.
Uses 0-based x,y; each real history starts Black at the center.
"""
from __future__ import annotations

import argparse
from collections import Counter
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import tempfile

import rapfi_match as core
import renju_trace as trace
import verify_rapfi as v
from verify_rapfi import require as need

LAB = "6600175b328f9b3cec60ef4f399b29545da3473c939dbd1f24524647e649d52b"
PINS = {**v.V1_CODE,
        "renju_trace.py":"92f79598921ff0e56797f07c33ce2064574554ffd0256f04d5ccd8c126367210",
        "verify_rapfi.py":"f42158798ac64435b861d48e4afc9d01f6934f4e99afbf1fdb86aa1fc9ca6710"}
CENTER = (7,7)
A = (0,0)
FALLBACK = (4,0)
REJECT = "ERROR No eligible placement."
BLACK = (CENTER,(5,5),(1,0),(2,0),(3,0),(0,1),(0,2),(0,3))
WHITE = ((14,0),(10,14),(14,10),(6,13),(1,1),(2,2),(3,3),(4,4))
REMOTE = ((0,0),(14,0),(0,14),(14,14),(0,3),(0,11),(14,3),(14,11),
          (3,14),(11,14),(3,0),(11,0))
PROFILE = dict(rule="renju",size=15,turn_ms=500,engine_ms=350,margin_ms=150,
               threads=1,hash_kib=131072,strength=100,pondering=False,schema=1)
ASSETS = {**v.FIXED_ASSETS,"model210901.bin":core.CLASSICAL["0.44.01"]}


def ordered(points):
    return sorted(points,key=lambda p:(p[1],p[0]))


def weave(black,white):
    need(len(black)==len(white) and black[0]==CENTER,"expected Black to move")
    return [list(p) for pair in zip(black,white) for p in pair]


def transform(p,n):
    x,y = p
    if n>=4:
        x,y = y,x
    for _ in range(n%4):
        x,y = 14-y,x
    return x,y


def hidden_hole():
    # Stripe has two Blacks per consecutive four and >=2 of each color in
    # every five-window. The final Black stone (2,0) creates BB B . BB.
    # Two separate peripheral White substitutions preserve parity.
    black = {p for p in v.CELLS if (p[0]+2*p[1])%4<2}
    black -= {(8,0),(8,14)}
    white = v.CELLS - black - {(3,0),(2,0)}
    return weave([CENTER,*ordered(black-{CENTER}),(2,0)],ordered(white))


def legal_order(black,white):
    """For a prescribed final diagram, first reachable order only, no engine."""
    black = set(black)
    need(CENTER in black and not black.intersection(white),"overlapping fixture")
    whites = list(white)+[p for p in REMOTE if p not in black and p not in white]
    whites = whites[:len(black)]
    @lru_cache(maxsize=None)
    def first(done):
        if done==black:
            return ()
        i = len(done)
        state = {1:set(done),2:set(whites[:i])}
        for p in ([CENTER] if not i else ordered(black-done)):
            if trace.agree(state,p,1)[0]!="legal":
                continue
            after = {1:state[1]|{p},2:state[2]}
            if trace.agree(after,whites[i],2)[0]!="legal":
                continue
            path = first(done|{p})
            if path is not None:
                return (p,*path)
        return None
    route = first(frozenset())
    need(route is not None,"no legal history for fixed control")
    return weave(route,whites)


@lru_cache(maxsize=None)
def diagram(raw):
    history = core.parse(raw)
    state = trace.Position(history).stones if history else {1:set(),2:set()}
    need(len(history)%2==0,"expected Black turn")
    cells = ordered(v.CELLS-state[1]-state[2])
    labels = {p:trace.agree(state,p,1)[0] for p in cells}
    white_wins = [p for p in cells if trace.agree(state,p,2)[0]=="win"]
    return state,labels,white_wins


def prove_corner():
    state,labels,white_wins = diagram(core.pack(weave(BLACK,WHITE)))
    need(white_wins==[A] and labels[A]=="double_four" and labels[FALLBACK]=="legal",
         "not the corner trap")
    need(next(iter(labels))==A and "win" not in labels.values(),"bad first empty or winning defense")
    # Prove that the fallback changes legality only. All legal Black plays
    # are nonterminal, and White still wins on A1 against every one.
    for p,label in labels.items():
        if label=="legal":
            stones = {1:state[1]|{p},2:state[2]}
            need(trace.agree(stones,A,2)[0]=="win","unexpected saving move")
    return dict(black_choices=dict(Counter(labels.values())),white_wins=[list(A)],
                every_legal_black_move_allows_immediate_white_win=True)


def scenarios():
    # mode: map only, coordinate, explicitly rejected. Mask controls are
    # patch-only; do not force a baseline through known unsafe negative paths.
    for n in range(8):
        moves = [list(transform(p,n)) for p in weave(BLACK,WHITE)]
        yield "corner-%d"%n,moves,transform(A,n),"double_four","move",None
    yield "legal-block",weave((*BLACK[:-1],(12,3)),WHITE),A,"legal","move",None
    h = {(x,7) for x in (2,3,4,5,7)}
    yield "overline",legal_order(h,[(1,7)]),(6,7),"overline","map",None
    priority = h|{(6,y) for y in (4,5,6,8)}
    yield "priority",legal_order(priority,[(1,7)]),(6,7),"win","move",None
    line = {(x,7) for x in (4,5,7,10,11)}
    yield "line-four",legal_order(line,[]),(8,7),"double_four","map",None
    base = {(5,7),CENTER,(6,6),(6,8)}
    yield "cross",legal_order(base,[]),(6,7),"double_three","map",None
    first = base|{(8,6),(8,8),(7,6),(9,8)}
    yield "nested-fake",legal_order(first,[(3,7)]),(6,7),"legal","map",None
    second = first|{(7,9),(9,9),(11,9)}
    yield "nested-real",legal_order(second,[(3,7),(8,4)]),(6,7),"double_three","map",None
    yield "only-overline",hidden_hole(),(3,0),"overline","reject",None
    for name,free,mode in (("only-legal",{FALLBACK},"move"),("only-remote",{(0,14)},"move"),
                           ("only-foul",{A},"reject"),("all-masked",set(),"reject")):
        yield name,weave(BLACK,WHITE),A,"double_four",mode,free
    yield "masked-center",[],CENTER,"legal","reject",v.CELLS-{CENTER}


def plan():
    proof = prove_corner()
    cases = []
    for name,hist,p,expected,mode,free in scenarios():
        state,labels,white = diagram(core.pack(hist))
        need(labels[p]==expected,name+": wrong host classification")
        if name=="legal-block":
            need(white==[A] and "win" not in labels.values(),"not a forced legal block")
        if name=="priority":
            need([q for q,t in labels.items() if t=="win"]==[p],"not a unique exact five")
        if name.startswith("corner-"):
            need(white==[p],"wrong opponent threat")
        forbidden = [list(q) for q,k in labels.items() if k not in ("legal","win")]
        mask = [list(q) for q in labels if free is not None and q not in free]
        eligible = [q for q,k in labels.items() if k in ("legal","win")
                    and (free is None or q in free) and (hist or q==CENTER)]
        if mode=="reject":
            need(not eligible,"negative control allows placement")
        if name=="only-overline":
            need(len(hist)==224 and len(labels)==1 and forbidden==[list(p)],"one-hole witness")
        cases.append(dict(name=name,moves=hist,check=list(p),expected=expected,
                          forbidden=forbidden,mask=mask,mode=mode,
                          roles=["candidate"] if free is not None or mode=="reject"
                                else ["baseline","candidate"]))
    return dict(scope="ordinary-renju-root-safety",games=0,acceptance=False,proof=proof,cases=cases)

def commands(case):
    hist = case["moves"]
    show = "YX"+core.decision(hist,True) if hist else "YXBOARD\nDONE"
    result = [show+"\nYXSHOWFORBID"]
    if case["mode"]=="map":
        return result
    mask = case["mask"]
    prefix = "YXBLOCK\n"+"".join("%d,%d\n"%tuple(p) for p in mask)+"DONE\n" if mask else ""
    result.append(prefix+core.decision(hist,True))
    if case["mode"]=="reject":
        result.append("YXSHOWFORBID")
    return result


def exchange(engine,command):
    messages = []
    start = core.now()
    limit = start+PROFILE["turn_ms"]*core.NS
    engine.send(command,limit)
    result = engine.receive(limit,messages)
    need(result,"timeout")
    finish,reply = result
    marker = engine.fence(messages)
    return dict(command=command,reply=reply,messages=messages,start_ns=start,
                read_ns=finish,elapsed_ns=finish-start,**marker)


def forbids(text):
    need(re.fullmatch(r"FORBID (?:[0-9]{4})*\.",text),"bad forbid list")
    raw = text[7:-1]
    points = [(int(raw[i:i+2]),int(raw[i+2:i+4])) for i in range(0,len(raw),4)]
    need(len(set(points))==len(points) and set(points)<=v.CELLS,"bad forbid cell")
    return [list(p) for p in ordered(points)]


def audit(row,case,role,last):
    need(row["case"]==case["name"] and row["role"]==role,"wrong identity")
    v.setup(row["ready"],role,dict(**PROFILE,assets=ASSETS))
    need(v.exact(row["close"],dict(t="close",role=role,exit=0,clean=True,stderr_sha256=core.EMPTY)),
         "unclean process")
    need([r["command"] for r in row["queries"]]==commands(case),"command mismatch")
    for q in row["queries"]:
        v.check_messages(q["messages"])
        start,end = q["start_ns"],q["read_ns"]
        need(all(type(q[k]) is int for k in ("start_ns","read_ns","elapsed_ns","about_seen","about_sent"))
             and last<=start<end and end-start==q["elapsed_ns"]<=PROFILE["turn_ms"]*core.NS,
             "clock error")
        need(1<=q["about_seen"]<=q["about_sent"] and core.HASH.fullmatch(q["marker"]),"reply boundary")
        last = end
    shown = forbids(row["queries"][0]["reply"])
    need(shown==case["forbidden"],case["name"]+": forbid-map mismatch")
    if case["mode"]=="map":
        return last,"map"
    reply = row["queries"][1]["reply"]
    if case["mode"]=="reject":
        need(reply==REJECT and forbids(row["queries"][2]["reply"])==shown,
             case["name"]+": expected no-placement error and unchanged forbid map")
        return last,"explicit-error"
    need(core.COORD.fullmatch(reply),"unexpected move reply")
    p = tuple(map(int,reply.split(",")))
    _,labels,_ = diagram(core.pack(case["moves"]))
    need(p in labels and list(p) not in case["mask"],"occupied or masked reply")
    if case["name"].startswith("corner-"):
        need(p==next(q for q,s in labels.items() if role=="baseline" or s=="legal"),
             "unpredicted fallback selection")
        if role=="baseline":
            return last,labels[p]
    elif case["name"] in ("legal-block","priority"):
        need(list(p)==case["check"],"missed legal defense or unique win")
    need(labels[p] in ("legal","win"),"forbidden reply")
    return last,labels[p]


def header(plan_sha,candidate_sha,cpu):
    need(type(cpu) is int and cpu>=0 and v.is_sha(candidate_sha) and candidate_sha!=LAB,"profile")
    code = {Path(m.__file__).name:core.filehash(Path(m.__file__))
            for m in (core,core.renju_referee,v,trace)}
    need(code==PINS,"harness drift")
    return dict(t="registration",scope="ordinary-renju-root-safety",games=0,
                plan_sha256=plan_sha,profile=PROFILE,cpus=[cpu],assets=ASSETS,
                baseline_sha256=LAB,candidate_sha256=candidate_sha,
                harness_sha256=core.filehash(Path(__file__)),code=code)


def intent(case,role):
    return dict(t="intent",case=case["name"],role=role,queries=commands(case))


def run(a,study):
    cpus = sorted(os.sched_getaffinity(0))
    need(len(cpus)==1,"pin to a single logical CPU")
    meta = header(a.plan_sha256,a.candidate_sha256,cpus[0])
    config = argparse.Namespace(baseline=a.lab1,candidate=a.candidate,config_dir=a.runtime,
                                mode="diagnostic",allow_selfplay=False,**PROFILE)
    m = core.inputs(config,core.pack(dict(rule="renju",size=15,openings=[dict(id="init",moves=[])])))
    v.fields(m,**PROFILE,assets=ASSETS,cpus=cpus,code=v.V1_CODE,
             baseline_sha256=LAB,candidate_sha256=a.candidate_sha256)
    with a.log.open("xb") as f:
        core.append(f,meta)
        try:
            with tempfile.TemporaryDirectory(dir=a.log.resolve().parent) as tmp:
                root = Path(tmp)
                core.stage(root,config,m)
                for case in study["cases"]:
                    for role in case["roles"]:
                        core.check_stage(root,m)
                        core.append(f,intent(case,role))
                        engine = core.Engine(root,role,m)
                        try:
                            ready = engine.setup()
                            v.setup(ready,role,m)
                            queries = [exchange(engine,cmd) for cmd in commands(case)]
                        finally:
                            close = engine.close()
                        core.append(f,dict(t="result",case=case["name"],role=role,
                                           ready=ready,queries=queries,close=close))
                core.check_stage(root,m)
            need(meta==header(a.plan_sha256,a.candidate_sha256,cpus[0]),"harness changed")
            core.append(f,dict(t="end",games=0))
        except BaseException as exc:
            core.append(f,dict(t="invalid",cause=type(exc).__name__,games=0))
            raise
    print("observations SHA-256:",core.filehash(a.log))


def verify(a,study):
    raw = v.read(a.log,32<<20)
    need(v.digest(raw)==a.log_sha256,"wrong log seal")
    rows = [v.parse(line) for line in raw.splitlines()]
    need(raw==b"".join(map(core.pack,rows)) and v.exact(rows[0],
         header(a.plan_sha256,a.candidate_sha256,rows[0]["cpus"][0])),"unregistered inputs")
    cursor = iter(rows[1:]); last = 0
    events = []
    counts = {role:Counter() for role in core.ROLES}
    for case in study["cases"]:
        for role in case["roles"]:
            need(v.exact(next(cursor),intent(case,role)),"missing or reordered request")
            row = next(cursor)
            need(row["t"]=="result","missing result")
            last,label = audit(row,case,role,last)
            counts[role][label] += 1
            events.append(dict(case=case["name"],role=role,label=label,
                               reply=row["queries"][1]["reply"] if case["mode"]!="map" else None))
    need(v.exact(next(cursor),dict(t="end",games=0)) and next(cursor,None) is None,"bad EOF")
    print(json.dumps(dict(scope=study["scope"],proof=study["proof"],games=0,acceptance=False,
                          plan_sha256=a.plan_sha256,log_sha256=a.log_sha256,counts=counts,
                          records=events),indent=2,sort_keys=True))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    cmd = ap.add_subparsers(dest="action",required=True)
    host = cmd.add_parser("host")
    host.add_argument("--save",type=Path)
    live = cmd.add_parser("run")
    read = cmd.add_parser("verify")
    for p in (live,read):
        p.add_argument("--plan-sha256",required=True)
        p.add_argument("--candidate-sha256",required=True)
        p.add_argument("--log",type=Path,required=True)
    for name in ("lab1","candidate","runtime"):
        live.add_argument("--"+name,type=Path,required=True)
    read.add_argument("--log-sha256",required=True)
    args = ap.parse_args()
    study = plan()
    raw = core.pack(study)
    if args.action=="host":
        if args.save:
            core.once(args.save,raw)
        print(json.dumps(dict(plan_sha256=v.digest(raw),cases=len(study["cases"]),
                              games=0,proof=study["proof"]),sort_keys=True))
    else:
        need(v.digest(raw)==args.plan_sha256,"host fixture plan mismatch")
        (run if args.action=="run" else verify)(args,study)


if __name__=="__main__":
    main()
