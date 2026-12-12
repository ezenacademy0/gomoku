#!/usr/bin/env python3
"""Fresh-process C1 BOARD probes. Independent minimax selects positions first."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import statistics
import tempfile

import rapfi_match as core
import verify_rapfi as v
import tail_challenge as c
from tail_challenge import digest,need,pack

LAB = "6600175b328f9b3cec60ef4f399b29545da3473c939dbd1f24524647e649d52b"
TAIL = "036c6d30d4d0f160ba397a138dbd4208861b38a84f4f60f71aa8d903026eec34"
PINS = dict(baseline=LAB,candidate=TAIL)
ROLES = ("baseline","candidate")
TAGS = dict(baseline="Gomoku-Lab 1",candidate="Gomoku-Lab 1 Tail-1")
TRACE = re.compile(r"MESSAGE Tail oracle \| Empty (\d+) \| Distance (-?\d+) \| Calls (\d+) \| Time (\d+)ms")
PROFILE = dict(schema=1,size=15,threads=1,hash_kib=131072,strength=100,
               turn_ms=500,margin_ms=150,engine_ms=350,pondering=False)
ASSETS = {**v.FIXED_ASSETS,"model210901.bin":core.CLASSICAL["0.44.01"]}


def arm_order(case):
    # Each arm goes first six times per rule, three times per side.
    i = (c.KINDS+("edge",)).index(case["kind"])
    return ROLES[::-1] if (i+case["side"])%2==0 else ROLES


def sealed(path,pin,cap=8<<20):
    raw = v.read(path,cap)
    need(v.is_sha(pin) and digest(raw)==pin,"wrong seal: "+path.name)
    return raw


def load(a):
    raw = sealed(a.split,a.split_sha256)
    entries = v.parse(raw)
    cases = entries.pop("cases")
    need(pack(entries)==pack(c.source_pins(a.source)) and type(cases) is list and len(cases)==24,
         "not the registered C1 split")
    need(raw==pack(dict(entries,cases=cases)),"noncanonical split")
    journal = sealed(a.journal,a.journal_sha256)
    rows = iter(journal.splitlines(keepends=True))
    need(next(rows)==pack(dict(entries,t="registration")),"selection registration changed")
    expected,seen = [],set()
    for name,kind,side,rules in c.slots():
        for attempt in range(c.ATTEMPTS):
            common = dict(slot=name,attempt=attempt)
            obj = c.construct(name,kind,side,attempt)
            if obj is None:
                need(next(rows)==pack(dict(common,status="unsat-or-limit")),"unrecorded rejection")
                continue
            g,history,keys = obj
            h = digest(c.canonical(g))
            if h in seen:
                need(next(rows)==pack(dict(common,status="duplicate",geometry=h)),"duplicate board")
                continue
            seen.add(h)
            need(next(rows)==pack(dict(common,status="intent",geometry=h,history=digest(pack(history)))),
                 "unexpected minimax request")
            row = next(rows)
            scores = v.parse(row)["scores"]
            need(set(scores)==set(rules) and c.history_grid(history,side)==g,"wrong history")
            for rule in rules:
                c.check_result(g,scores[rule])
            selected = all(c.qualifies(kind,keys,r,scores[r]) for r in rules)
            need(row==pack(dict(common,status="selected" if selected else "outside",scores=scores)),
                 "selection differs")
            if selected:
                for rule in rules:
                    core.board(history,rule)
                    expected.append(dict(id=name+"-"+rule,kind=kind,rule=rule,side=side,
                                         geometry=h,moves=history,reference=scores[rule]))
                break
        else:
            raise ValueError("missing qualified slot")
    need(next(rows)==pack(dict(t="seal",split_sha256=a.split_sha256)) and next(rows,None) is None
         and v.exact(cases,expected),"wrong selected subset or trailing trials")
    return cases


def header(a,cpu):
    need(type(cpu) is int and cpu>=0,"single CPU")
    code = {Path(mod.__file__).name:core.filehash(Path(mod.__file__))
            for mod in (core,core.renju_referee,v,c)}
    for name,h in {**v.V1_CODE,
                   "verify_rapfi.py":"f42158798ac64435b861d48e4afc9d01f6934f4e99afbf1fdb86aa1fc9ca6710"}.items():
        need(code[name]==h,"driver source drift")
    code["tail_challenge_study.py"] = core.filehash(Path(__file__))
    return dict(t="start",scope="C1-synthetic-decisions-only",games=0,builds=PINS,
                split_sha256=a.split_sha256,journal_sha256=a.journal_sha256,code=code,assets=ASSETS,
                profile=PROFILE,cpus=[cpu],physical_boards=22,rule_cases=24,program_calls=48)


def intent(case,role):
    moves = case["moves"]
    command = core.decision(moves,True)
    need(command==v.next_command(list(map(tuple,moves)),True),"BOARD interpretation mismatch")
    return dict(t="intent",case=case["id"],role=role,rule=case["rule"],side=case["side"],
                history_sha256=digest(pack(moves)),board_command=command)


def evaluate(event,case,role,last):
    need(set(event)=={"t","ready","move","close"} and event["t"]=="observation","event schema")
    settings = dict(PROFILE,rule=case["rule"],assets=ASSETS)
    ready,move = event["ready"],event["move"]
    about = v.setup(ready,role,settings)
    need(TAGS[role]+'", author=' in about and
         any(s.startswith("MESSAGE mix9svq nnue: weight loaded in ") for s in ready["messages"]),
         "wrong engine or setup")
    need(v.exact(event["close"],dict(t="close",role=role,clean=True,exit=0,stderr_sha256=v.EMPTY_DIGEST)),
         "unclean engine exit")
    need(set(move)=={"xy","reply","messages","start_ns","read_ns","elapsed_ns","about_seen",
                     "about_sent","marker"},"move schema")
    x,y = v.check_move(dict(t="move",**move),{},last,500)
    ref = case["reference"]
    need(str(15*y+x) in ref["choices"],"occupied reply")
    d = ref["choices"][str(15*y+x)]
    top = ref["distance"]
    markers = [s for s in move["messages"] if s.startswith("MESSAGE Tail oracle")]
    need(len(markers)<=1 and (not markers or role=="candidate"),"ambiguous oracle output")
    certificate = None
    if markers:
        marker = TRACE.fullmatch(markers[0])
        need(marker,"malformed marker")
        n,claim,visits,ms = map(int,marker.groups())
        certificate = n==225-len(case["moves"]) and claim==d==top and visits>=1 and ms<=350
    return dict(xy=[x,y],distance=d,optimal_outcome=c.value(d)[0]==c.value(top)[0],
                optimal_distance=d==top,elapsed_ns=move["elapsed_ns"],oracle_agrees=certificate)


def run(a):
    cpus = sorted(os.sched_getaffinity(0))
    need(len(cpus)==1,"pin the study to one CPU")
    cases = load(a)
    meta = header(a,cpus[0])
    need(core.filehash(a.lab1)==LAB and core.filehash(a.tail)==TAIL,"unregistered binaries")
    with a.log.open("xb") as log:
        core.append(log,meta)
        last = 0
        try:
            args = argparse.Namespace(baseline=a.lab1,candidate=a.tail,config_dir=a.runtime,
                                     mode="diagnostic",allow_selfplay=False,**PROFILE)
            bundles = {}
            for rule in c.MODES:
                args.rule = rule
                fixture = pack(dict(rule=rule,size=15,openings=[dict(id="setup",moves=[])]))
                m = core.inputs(args,fixture)
                v.fields(m,**PROFILE,rule=rule,code=v.V1_CODE,assets=ASSETS,cpus=cpus,
                         baseline_sha256=LAB,candidate_sha256=TAIL)
                bundles[rule] = m
            with tempfile.TemporaryDirectory(dir=a.log.resolve().parent) as folder:
                root = Path(folder)
                core.stage(root,args,bundles["standard"])
                for case in cases:
                    m = bundles[case["rule"]]
                    for role in arm_order(case):
                        core.check_stage(root,m)
                        req = intent(case,role)
                        core.append(log,req)
                        player = core.Engine(root,role,m)
                        try:
                            ready = player.setup()
                            v.setup(ready,role,m)
                            move = player.move(req["board_command"])
                        finally:
                            close = player.close()
                        answer = dict(t="observation",ready=ready,move=move,close=close)
                        core.append(log,answer)
                        evaluate(answer,case,role,last)
                        last = move["read_ns"]
                core.check_stage(root,m)
            need(header(a,cpus[0])==meta and digest(a.split.read_bytes())==a.split_sha256
                 and digest(a.journal.read_bytes())==a.journal_sha256,"inputs drifted")
            core.append(log,dict(t="end",program_calls=48,games=0))
        except BaseException as error:
            core.append(log,dict(t="invalid",cause=type(error).__name__,games=0))
            raise
    print("C1 observations SHA-256:",core.filehash(a.log))


def report(cases,records,rule):
    group = [case for case in cases if case["rule"]==rule]
    need(len(group)==12 and len({case["geometry"] for case in group})==12,"rule case count")
    quality = {}
    for role in ROLES:
        rows = [records[e["id"]][role] for e in group]
        quality[role] = dict(optimal_outcome=sum(row["optimal_outcome"] for row in rows),
                             optimal_distance=sum(row["optimal_distance"] for row in rows),
                             oracle_markers=sum(row["oracle_agrees"] is not None for row in rows),
                             oracle_conflicts=sum(row["oracle_agrees"] is False for row in rows),
                             median_ms=round(statistics.median(row["elapsed_ns"] for row in rows)/1e6,3),
                             max_ms=max(row["elapsed_ns"] for row in rows)/1e6)
    comparisons = {}
    for metric in ("outcome","distance"):
        counts = Counter()
        for case in group:
            row = records[case["id"]]
            a,b = [c.value(row[role]["distance"]) for role in ROLES]
            if metric=="outcome":
                a,b = a[0],b[0]
            counts["candidate_better" if b>a else "baseline_better" if b<a else "equal"] += 1
        comparisons[metric] = dict(counts)
    return dict(cases=12,arms=quality,comparisons=comparisons)


def verify(a):
    cases = load(a)
    log = sealed(a.log,a.log_sha256,64<<20)
    records = {}
    events = [v.parse(line) for line in log.splitlines()]
    need(len(events)==98 and log==b"".join(map(pack,events)),"invalid/incomplete journal")
    need(v.exact(events[0],header(a,events[0]["cpus"][0])),"profile mismatch")
    stream,last = iter(events[1:-1]),0
    for case in cases:
        info = {"geometry":case["geometry"],"rule":case["rule"],"kind":case["kind"],
                "side":case["side"],"best":case["reference"]["distance"]}
        for role in arm_order(case):
            need(v.exact(next(stream),intent(case,role)),"wrong case, command or order")
            observed = next(stream)
            info[role] = evaluate(observed,case,role,last)
            last = observed["move"]["read_ns"]
        records[case["id"]] = info
    need(v.exact(events[-1],dict(t="end",program_calls=48,games=0)),"missing final receipt")
    rules = {r:report(cases,records,r) for r in c.MODES}
    conflicts = sum(rules[r]["arms"]["candidate"]["oracle_conflicts"] for r in c.MODES)
    print(json.dumps(dict(scope="C1-synthetic-decisions-only",games=0,physical_boards=22,
                          rule_cases=24,program_calls=48,acceptance=False,execution_attested=False,
                          split_sha256=a.split_sha256,journal_sha256=a.journal_sha256,
                          study_sha256=a.log_sha256,rules=rules,records=records),
                     sort_keys=True,indent=2))
    need(not conflicts,"one or more engine certificates disagree with the literal solver")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action",choices=["run","verify"])
    ap.add_argument("--source",type=Path,default=Path(__file__).resolve().parents[1]/"tests")
    for name in ("split","journal","log"):
        ap.add_argument("--"+name,type=Path,required=True)
        ap.add_argument("--"+name+"-sha256",required=name!="log")
    for name in ("lab1","tail","runtime"):
        ap.add_argument("--"+name,type=Path)
    args = ap.parse_args()
    if args.action=="run":
        need(args.lab1 and args.tail and args.runtime and not args.log_sha256,"engine paths required")
        run(args)
    else:
        need(args.log_sha256 and not (args.lab1 or args.tail or args.runtime),"supply hashes only")
        verify(args)


if __name__=="__main__":
    main()
