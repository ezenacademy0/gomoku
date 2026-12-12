#!/usr/bin/env python3
"""Supplemental stock-only Renju checks. Same baseline cases, no game."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import tempfile

import renju_fallback as rf
from renju_fallback import core, v, need

STOCK = "ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
HOST = "2ce7846769e8fc2fd377d79622ab35b01a162a9d0faf78926a4edce0afc1387d"


def meta(a,cpu):
    head = rf.header(a.plan_sha256,STOCK,cpu)
    need(head.pop("candidate_sha256")==STOCK and head["harness_sha256"]==HOST,"source mismatch")
    return dict(head,scope="supplemental-renju-stock-only",baseline_sha256=STOCK,
                wrapper=core.filehash(Path(__file__)),cases=15)


def run(a,cases):
    cpus = sorted(os.sched_getaffinity(0))
    need(len(cpus)==1,"one CPU")
    start = meta(a,cpus[0])
    # Reuse the frozen stage integrity checks with two identical files.
    # Only baseline is ever invoked, once per pre-existing baseline case.
    config = argparse.Namespace(baseline=a.stock,candidate=a.stock,config_dir=a.runtime,
                                mode="diagnostic",allow_selfplay=True,**rf.PROFILE)
    raw = core.pack(dict(rule="renju",size=15,openings=[dict(id="init",moves=[])]))
    m = core.inputs(config,raw)
    v.fields(m,**rf.PROFILE,assets=rf.ASSETS,cpus=cpus,code=v.V1_CODE,
             baseline_sha256=STOCK,candidate_sha256=STOCK)
    with a.log.open("xb") as f:
        core.append(f,start)
        try:
            with tempfile.TemporaryDirectory(dir=a.log.resolve().parent) as temp:
                root = Path(temp)
                core.stage(root,config,m)
                for c in cases:
                    core.check_stage(root,m)
                    core.append(f,rf.intent(c,"baseline"))
                    player = core.Engine(root,"baseline",m)
                    try:
                        ready = player.setup()
                        v.setup(ready,"baseline",m)
                        queries = [rf.exchange(player,cmd) for cmd in rf.commands(c)]
                    finally:
                        close = player.close()
                    core.append(f,dict(t="result",case=c["name"],role="baseline",
                                       ready=ready,queries=queries,close=close))
                core.check_stage(root,m)
            need(start==meta(a,cpus[0]),"harness drift")
            core.append(f,dict(t="end",games=0))
        except BaseException as exc:
            core.append(f,dict(t="invalid",cause=type(exc).__name__,games=0))
            raise
    print(core.filehash(a.log))


def verify(a,cases):
    raw = v.read(a.log,16<<20)
    need(v.digest(raw)==a.log_sha256,"log hash mismatch")
    rows = [v.parse(line) for line in raw.splitlines()]
    need(len(rows)==32 and raw==b"".join(map(core.pack,rows))
         and v.exact(rows[0],meta(a,rows[0]["cpus"][0])),"unregistered observations")
    events,last = [],0
    for i,c in enumerate(cases):
        want,got = rows[2*i+1:2*i+3]
        need(v.exact(want,rf.intent(c,"baseline")) and got["t"]=="result","wrong case")
        last,label = rf.audit(got,c,"baseline",last)
        events.append(dict(case=c["name"],label=label,
                           reply=got["queries"][1]["reply"] if c["mode"]!="map" else None))
    need(v.exact(rows[-1],dict(t="end",games=0)),"wrong end")
    print(json.dumps(dict(scope=rows[0]["scope"],games=0,acceptance=False,
                          stock_sha256=STOCK,plan_sha256=a.plan_sha256,
                          log_sha256=a.log_sha256,counts=Counter(e["label"] for e in events),
                          records=events),sort_keys=True,indent=2))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest="action",required=True)
    live = commands.add_parser("run")
    read = commands.add_parser("verify")
    for p in (live,read):
        p.add_argument("--plan-sha256",required=True)
        p.add_argument("--log",type=Path,required=True)
    live.add_argument("--stock",type=Path,required=True)
    live.add_argument("--runtime",type=Path,required=True)
    read.add_argument("--log-sha256",required=True)
    a = ap.parse_args()
    study = rf.plan()
    need(v.digest(core.pack(study))==a.plan_sha256,"plan mismatch")
    cases = [c for c in study["cases"] if "baseline" in c["roles"]]
    need(len(cases)==15,"wrong subset")
    (run if a.action=="run" else verify)(a,cases)


if __name__=="__main__":
    main()
