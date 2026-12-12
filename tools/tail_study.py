#!/usr/bin/env python3
"""Probe late positions from the six complete development draws, not new games.

Re-check each response with a separately built literal minimax, not a search
score. Do not use any undisclosed acceptance position or perform adjudication.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import tempfile

import rapfi_match as core
from rapfi_match import need

ROOT = Path(__file__).resolve().parents[1]
LAB1 = "6600175b328f9b3cec60ef4f399b29545da3473c939dbd1f24524647e649d52b"
MANIFEST = "7f05996a99125e04a34bd8d32efedcec5a7bc46c6669c43553a06dbb30b39379"
SUMMARY = "58a5ccb57ad13d4621d92b324ded713df99a42c97f637066948f76dc654850de"
RULES = ("standard", "freestyle")
ARMS = ("baseline", "candidate")
TAG = {"baseline":"Gomoku-Lab 1", "candidate":"Gomoku-Lab 1 Tail-1"}
MARK = re.compile(r"MESSAGE Tail oracle \| Empty (\d+) \| Distance (-?\d+) \| Calls (\d+) \| Time (\d+)ms")
MODE = dict(schema=1, scope="historical-position-diagnostic", games=0, strength=100,
            hash_kib=131072, threads=1, turn_ms=500, margin_ms=150,
            source_manifest_sha256=MANIFEST, source_summary_sha256=SUMMARY)


def positions(root):
    d = root/"benchmarks/lab1-dev-500-2t"
    need(core.filehash(d/"manifest.json")==MANIFEST and core.filehash(d/"summary.json")==SUMMARY,
         "requires the published 8-game development series")
    m = core.parse((d/"manifest.json").read_bytes())
    summary = core.parse((d/"summary.json").read_bytes())
    output = []
    for f,digest in sorted(summary["files"].items()):
        need(re.fullmatch(r"game-00[1-8]\.jsonl",f) and core.filehash(d/f)==digest, "source record")
        log = [core.parse(s) for s in (d/f).read_bytes().splitlines()]
        if log[-1]["reason"]!="full":
            continue
        need(log[-1]["result"]=="draw" and log[-1]["plies"]==225, "source draw")
        start = next(v["moves"] for v in m["openings"] if v["id"]==log[0]["opening_id"])
        moves = start + [v["xy"] for v in log if v["t"]=="move"]
        need(len(moves)==225, "source moves")
        for rule in RULES:
            core.board(moves,rule)
        for holes in (14,9):
            output.append((log[0]["game"],holes,moves[:-holes]))
    need(len(output)==12, "expected 6 full boards")
    return output


def profiles():
    return dict(**MODE, harness_sha256=core.filehash(Path(core.__file__)),
                study_sha256=core.filehash(Path(__file__)),
                assets={**core.PINNED,core.MODEL:core.CLASSICAL["0.44.01"]})


def order(idx):
    # Both arms get six first starts per rule, three at each board fill.
    return ARMS[::-1] if (idx//2 + idx%2)%2 else ARMS


def frame(rule, game, holes, moves, arm):
    return dict(rule=rule, game=game, holes=holes, prefix_sha256=core.sha(core.pack(moves)), role=arm)


def run(a):
    data=positions(a.root)
    cpus=sorted(os.sched_getaffinity(0))
    need(len(cpus)==1,"pin the entire process to one CPU")
    pins=dict(baseline=core.filehash(a.lab1),candidate=core.filehash(a.tail))
    need(pins["baseline"]==LAB1 and pins["candidate"]!=LAB1,"Lab1 / Tail-1 pair required")
    with a.output.open("xb") as log:
        core.append(log,dict(**profiles(),cpus=cpus,builds=pins))
        for rule in RULES:
            p=argparse.Namespace(baseline=a.lab1,candidate=a.tail,config_dir=a.runtime,rule=rule,
                                 mode="diagnostic",allow_selfplay=False,threads=1,turn_ms=500,
                                 hash_kib=131072,margin_ms=150)
            blank=core.pack(dict(rule=rule,size=15,openings=[dict(id="setup",moves=[])]))
            m=core.inputs(p,blank)
            need(m["assets"]==profiles()["assets"] and all(m[r+"_sha256"]==pins[r] for r in ARMS),
                 "runtime changed")
            with tempfile.TemporaryDirectory(dir=a.output.resolve().parent) as stage:
                home=Path(stage)
                core.stage(home,p,m)
                for k,(game,holes,moves) in enumerate(data):
                    for arm in order(k):
                        core.check_stage(home,m)
                        proc=core.Engine(home,arm,m)
                        try:
                            ready=proc.setup()
                            need(TAG[arm]+'", author=' in ready["about"],"wrong engine")
                            move=proc.move(core.decision(moves,True))
                            need(move["xy"] not in moves,"occupied square")
                        finally:
                            close=proc.close()
                        need(close["clean"] and close["exit"]==0 and close["stderr_sha256"]==core.EMPTY,
                             "engine exit or stderr")
                        core.append(log,dict(**frame(rule,game,holes,moves,arm),ready=ready,move=move,close=close))
                core.check_stage(home,m)
    print("study sha256:",core.filehash(a.output))


def literal(program, positions):
    # No position, rule or engine supplied by a log controls the invoked command.
    lines=[]
    for rule in RULES:
        for game,holes,moves in positions:
            board=core.board(moves,rule)
            lines.append(rule+" "+"".join(str(x) for row in board for x in row)+"\n")
    p=subprocess.run([program.resolve()], input="".join(lines).encode(),check=True,
                     capture_output=True,timeout=300)
    need(not p.stderr,"unexpected reference diagnostics")
    results=[core.parse(r) for r in p.stdout.splitlines()]
    need(len(results)==len(lines), "literal output count")
    return iter(results)


def integer(v,low,high):
    return type(v) is int and low<=v<=high


def verify(a):
    raw=a.log.read_bytes()
    need(core.sha(raw)==a.sha256,"study hash")
    events=[core.parse(s) for s in raw.splitlines()]
    need(len(events)==49 and b"".join(map(core.pack,events))==raw,"48 calls and canonical header")
    h=events[0]
    need(core.pack({k:h[k] for k in profiles()})==core.pack(profiles()), "study profile or dependencies")
    need(set(h["builds"])==set(ARMS) and h["builds"]["baseline"]==LAB1 and
         re.fullmatch(r"[0-9a-f]{64}",h["builds"]["candidate"]) and h["builds"]["candidate"]!=LAB1,
         "distinct programs")
    need(len(h["cpus"])==1 and integer(h["cpus"][0],0,65535),"single CPU")
    logs=iter(events[1:])
    data=positions(a.root)
    results=literal(a.literal,data)
    report=dict(scope=MODE["scope"],games=0,study_sha256=a.sha256,builds=h["builds"],
                reference_sha256=core.filehash(a.literal),engine_calls=len(events)-1,rules={})
    for rule in RULES:
        times={r:[] for r in ARMS}
        correct=Counter()
        outcomes=Counter()
        children=0
        hits=0
        same=0
        cases=[]
        for k,(game,holes,moves) in enumerate(data):
            ref=next(results)
            legal={str(i) for i in range(225) if [i%15,i//15] not in moves}
            need(set(ref["choices"])==legal and all(integer(v,-holes,holes) for v in ref["choices"].values())
                 and integer(ref["distance"],-holes,holes),"reference legal set")
            best=ref["distance"]
            case=dict(game=game,holes=holes,distance=best,choices=ref["choices"])
            children+=ref["children"]
            outcomes["win" if best>0 else "loss" if best<0 else "draw"]+=1
            for arm in order(k):
                e=next(logs)
                expected=frame(rule,game,holes,moves,arm)
                need(core.pack({x:e[x] for x in expected})==core.pack(expected),"order or position")
                ready=e["ready"]
                need(ready["role"]==arm and TAG[arm]+'", author=' in ready["about"]
                     and core.ABOUT.fullmatch(ready["about"]) and
                     ready["commands"]==core.commands(dict(**MODE,rule=rule,engine_ms=350)) and
                     all("MESSAGE mix9svq nnue: load weight from "+p in ready["messages"]
                         for p in core.NETWORKS[rule]), "engine profile")
                need(e["close"]==dict(t="close",role=arm,exit=0,clean=True,stderr_sha256=core.EMPTY),
                     "exit or stderr")
                z=e["move"]
                need(core.COORD.fullmatch(z["reply"]) and z["xy"]==list(map(int,z["reply"].split(",")))
                     and z["xy"] not in moves,"illegal reply")
                need(integer(z["elapsed_ns"],1,500000000) and z["elapsed_ns"]==z["read_ns"]-z["start_ns"]
                     and 1<=z["about_seen"]<=z["about_sent"] and core.HASH.fullmatch(z["marker"]),
                     "turn clock or queue fence")
                x,y=z["xy"]
                d=ref["choices"][str(y*15+x)]
                correct[arm]+=int(d==best)
                times[arm].append(z["elapsed_ns"])
                markers=[s for s in z["messages"] if s.startswith("MESSAGE Tail oracle")]
                need(len(markers)<=1 and (arm=="candidate" or not markers),"unexpected marker")
                if markers:
                    match=MARK.fullmatch(markers[0])
                    need(match,"malformed oracle marker")
                    n,claimed,calls,ms=map(int,match.groups())
                    need(n==holes and claimed==d==best and 1<=calls and ms<=350,
                         "engine certificate conflicts with literal minimax")
                    hits+=1
                case[arm]=dict(xy=[x,y],distance=d,elapsed_ns=z["elapsed_ns"],oracle=bool(markers))
            same+=int(case["baseline"]["xy"]==case["candidate"]["xy"])
            cases.append(case)
        report["rules"][rule]=dict(cases=cases,positions=len(cases),literal_children=children,
                                    outcomes=outcomes,optimal_distance=correct,oracle_hits=hits,same=same,
                                    median_ms={r:round(statistics.median(t)/1e6,3) for r,t in times.items()})
    print(json.dumps(report,indent=2,sort_keys=True))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=ROOT)
    sub=p.add_subparsers(dest="mode",required=True)
    live=sub.add_parser("run")
    for arg in ("lab1","tail","runtime","output"):
        live.add_argument("--"+arg,type=Path,required=True)
    offline=sub.add_parser("verify")
    offline.add_argument("log",type=Path)
    offline.add_argument("--sha256",required=True)
    offline.add_argument("--literal",type=Path,required=True)
    args=p.parse_args()
    (run if args.mode=="run" else verify)(args)
