#!/usr/bin/env python3
"""Depth-1 Renju counter-four ablation through PBrain. No scored games.
Use only trusted local binaries. Independent witness proof is separate.
"""
import argparse
import json
import os
from pathlib import Path
import re
import tempfile

import rapfi_match as io
import verify_rapfi as v
from verify_rapfi import require as check

PROFILE = dict(rule="renju", size=15, turn_ms=3000, margin_ms=200, engine_ms=2800,
               strength=100, threads=1, hash_kib=32768, schema=1, pondering=False)
ASSETS = {**v.FIXED_ASSETS, "model210901.bin": io.CLASSICAL["0.44.01"]}
PINS = {**v.V1_CODE, "verify_rapfi.py":"f42158798ac64435b861d48e4afc9d01f6934f4e99afbf1fdb86aa1fc9ca6710"}
STOCK = "ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
RC1 = "f2ac731523b96654130ed7dc21880b2b179802c244c8535568f380d139404bcd"
PATCH = "e68d5a8d41ad39b067bcb33c133da7284f71ad7824710f2a6e491217287256d9"
PREFIX = ((7,7),(3,7),(8,3),(8,4),(5,8),(8,5),(6,8),(8,6),(7,8),
          (0,0),(9,8),(0,3),(10,8),(0,6),(4,7),(1,12),(5,7),(13,13))
CONTROL = {(9,8):(10,13), (10,8):(14,10)}
VERSIONS = {"stock":'VNNI)"', "rc1":' Gomoku-Lab 2 RC1"', "trial":' Gomoku-Lab 2 RC1 QCounter-1"'}
REPLY = re.compile(r"MESSAGE \(([12])\) ([+-]?M?[0-9]+) \| 1-([0-9]+) \| ([A-O](?:1[0-5]|[1-9]))(?: .*)?")


def transform(p, code):
    x, y = reversed(p) if code & 1 else p
    return (14 - x if code & 2 else x, 14 - y if code & 4 else y)


def name(p):
    x, y = p
    return chr(65+x)+str(y+1)


def cases():
    for kind, changes in [("foul", {}), ("control", CONTROL)]:
        for n in range(8):
            history = [transform(changes.get(p,p), n) for p in PREFIX]
            attack, other = transform((6,7), n), transform((8,7), n)
            check(len(set(history + [attack, other])) == 20, "bad geometry")
            yield dict(case=f"{kind}-{n}", moves=[list(p) for p in history],
                       attack=list(attack), other=list(other))


def command(c):
    # Block root alternatives only. No restriction on the resulting line.
    free = {tuple(c["attack"]), tuple(c["other"])}
    occupied = set(map(tuple, c["moves"]))
    mask = sorted(v.CELLS - occupied - free)
    check(len(mask)==205, "wrong width")
    return "\n".join(["INFO max_depth 1","INFO start_depth 1","YX"+io.decision(c["moves"],True),
                      "YXBLOCK", *[f"{x},{y}" for x,y in mask], "DONE", "YXNBEST 2"])


def decode(c, response):
    lines = [s for s in response["messages"] if s.startswith("MESSAGE (")]
    parsed = [REPLY.fullmatch(s) for s in lines]
    if not (len(parsed)==2 and all(parsed) and [m[1] for m in parsed]==["1","2"]):
        return None
    targets = [name(c["attack"]), name(c["other"])]
    if set(m[4] for m in parsed)!=set(targets) or parsed[0][4]!=name(response["xy"]):
        return None
    attack, = [m for m in parsed if m[4]==targets[0]]
    return dict(score=attack[2], rank=int(attack[1]), choice=response["xy"])


def meta(candidate, cpu):
    check(type(cpu) is int and cpu>=0 and v.is_sha(candidate) and candidate not in (STOCK, RC1),
          "distinct candidate and pinned CPU required")
    code = {Path(m.__file__).name:io.filehash(Path(m.__file__)) for m in (io,io.renju_referee,v)}
    check(code==PINS, "wire drift")
    return dict(t="header", format="renju-qcounter-v1", cpu=cpu, profile=PROFILE, assets=ASSETS,
                stock=STOCK, rc1=RC1, trial=candidate, patch=PATCH, code=code,
                harness=io.filehash(Path(__file__)), cases=list(cases()),
                games=0, acceptance=False, depth=1)


def intent(c, tag):
    return dict(t="intent", case=c["case"], build=tag, command=command(c))


def play(a):
    cpus = sorted(os.sched_getaffinity(0))
    check(len(cpus)==1,"use one logical CPU")
    header = meta(a.candidate_sha256,cpus[0])
    with a.log.open("xb") as f:
        io.append(f,header)
        try:
            for tag in VERSIONS:
                side = "baseline" if tag=="stock" else "candidate"
                setup = argparse.Namespace(baseline=a.stock, candidate=a.trial if tag=="trial" else a.rc1,
                                           config_dir=a.runtime, mode="diagnostic",
                                           allow_selfplay=False, **PROFILE)
                m = io.inputs(setup,io.pack(dict(rule="renju", size=15, openings=[dict(id="init",moves=[])])))
                v.fields(m, **PROFILE, assets=ASSETS, cpus=cpus, code=v.V1_CODE,
                         baseline_sha256=STOCK, candidate_sha256=header["trial" if tag=="trial" else "rc1"])
                with tempfile.TemporaryDirectory(dir=a.log.resolve().parent) as tmp:
                    root=Path(tmp)
                    io.stage(root,setup,m)
                    for c in cases():
                        io.check_stage(root,m)
                        entry=intent(c,tag)
                        io.append(f,entry)
                        runner=io.Engine(root,side,m)
                        try:
                            ready=runner.setup()
                            v.setup(ready,side,m)
                            check(VERSIONS[tag] in ready["about"],"unexpected engine identity")
                            res=dict(t="move",**runner.move(entry["command"]))
                        finally:
                            end=runner.close()
                        io.append(f,dict(t="reply",case=c["case"],build=tag,ready=ready,result=res,close=end))
                    io.check_stage(root,m)
            check(v.exact(header,meta(a.candidate_sha256,cpus[0])),"changed harness")
            io.append(f,dict(t="end", games=0, requests=48))
        except BaseException as e:
            io.append(f,dict(t="invalid", cause=type(e).__name__))
            raise
    print("QCounter SHA-256:",io.filehash(a.log))


def score(records):
    expected=[c["case"] for c in cases()]
    check(list(records)==expected and all(list(e)==list(VERSIONS) for e in records.values()),
          "missing case or build")
    foul = [records[k] for k in expected[:8]]
    controls = [records[k] for k in expected[8:]]
    missing = sum(e is None for t in records.values() for e in t.values())
    def mate(t,k):
        return t[k] is not None and t[k]["score"]=="-M4"
    observed = {k:sum(mate(t,k) for t in foul) for k in VERSIONS}
    unchanged = sum(t["rc1"] is not None and t["trial"] is not None and
                    t["rc1"]["score"]==t["trial"]["score"] and not mate(t,"trial")
                    for t in controls)
    def switches(group):
        return sum(t["rc1"] is not None and t["trial"] is not None and
                   t["rc1"]["choice"]!=t["trial"]["choice"] for t in group)
    return dict(missing=missing, foul_minus_m4=observed, control_equal_not_m4=unchanged,
                rc1_choice_changes=dict(foul=switches(foul),control=switches(controls)),
                protocol_gate=not missing and observed["trial"]==unchanged==8 and observed["rc1"]<8)


def verify(a):
    raw=v.read(a.log, 16 << 20)
    check(v.digest(raw)==a.log_sha256,"unregistered receipt")
    rows=[v.parse(s) for s in raw.splitlines()]
    check(len(rows)==98 and raw==b"".join(map(io.pack,rows)),"torn or extra record")
    check(v.exact(rows[0],meta(a.candidate_sha256,rows[0]["cpu"])),"wrong plan")
    check(v.exact(rows[-1],dict(t="end",games=0,requests=48)),"failed or incomplete")
    records={c["case"]:{} for c in cases()}
    stream=iter(rows[1:-1])
    last=0
    for tag in VERSIONS:
        side="baseline" if tag=="stock" else "candidate"
        for c in cases():
            check(v.exact(next(stream),intent(c,tag)),"wrong command, case or order")
            row=next(stream)
            v.fields(row,t="reply",case=c["case"],build=tag)
            v.setup(row["ready"],side,dict(**PROFILE,assets=ASSETS))
            check(VERSIONS[tag] in row["ready"]["about"],"wrong version")
            check(v.exact(row["close"],dict(t="close",role=side,exit=0,clean=True,stderr_sha256=io.EMPTY)),
                  "unclean shutdown")
            r=row["result"]
            choice=v.check_move(r,{},last,PROFILE["turn_ms"])
            check(list(choice) in (c["attack"],c["other"]),"unexpected root move")
            last=r["read_ns"]
            records[c["case"]][tag]=decode(c,r)
    print(json.dumps(dict(observations=records,summary=score(records),sha256=a.log_sha256,
                          games=0,qualification=False,independent_proof_required=True),
                     sort_keys=True,ensure_ascii=False,indent=2))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_subparsers(dest="action",required=True)
    for mode in ("run","verify"):
        sub=modes.add_parser(mode)
        sub.add_argument("--candidate-sha256",required=True)
        sub.add_argument("--log",type=Path,required=True)
        if mode=="run":
            for key in ("stock","rc1","trial","runtime"):
                sub.add_argument("--"+key,type=Path,required=True)
        else:
            sub.add_argument("--log-sha256",required=True)
    a=p.parse_args()
    (play if a.action=="run" else verify)(a)


if __name__=="__main__":
    main()
