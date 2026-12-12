#!/usr/bin/env python3
"""Smoke-test a composed Lab 2 binary via the real protocol. No scored matches."""
from argparse import ArgumentParser, Namespace
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import rapfi_match as core
from rapfi_match import need
import tail_study as tail
import verify_standard_counterfour as four
import verify_renju_endpoint as renju
import check_pro as pro

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "tests"))
import verify_standard_proof as proof

OLD = "831f0cd6c4be8706d7864a4c1bea078d28c9d9ac638969cfcce8aa21162d0bbf"
STOCK = "ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
VERSION = 'Gomoku-Lab 2 RC1"'


def check_tails(args):
    # The old minimax was exhaustive. Reuse only its pinned choices, not any win/loss tally.
    prior = (ROOT/"analysis/tail-oracle-audit.json").read_bytes()
    need(core.sha(prior)==OLD,"changed independent tail reference")
    data = tail.positions(ROOT)
    result = []
    for rule in tail.RULES:
        refs = core.parse(prior)["rules"][rule]["cases"]
        need(len(refs)==len(data)==12,"missing tail fixture")
        request = Namespace(baseline=args.stock, candidate=args.engine, config_dir=args.runtime,
                            rule=rule, mode="diagnostic", allow_selfplay=False, threads=1,
                            turn_ms=500, margin_ms=150, hash_kib=131072)
        blank = core.pack(dict(rule=rule,size=15,openings=[dict(id="setup",moves=[])]))
        m = core.inputs(request,blank)
        need(m["assets"]==tail.profiles()["assets"] and m["candidate_sha256"]==args.sha256
             and m["baseline_sha256"]==STOCK,"profile changed")
        with TemporaryDirectory() as path:
            home=Path(path)
            core.stage(home,request,m)
            for ref,(game,holes,moves) in zip(refs,data):
                need((game,holes)==(ref["game"],ref["holes"]), "wrong tail ordering")
                core.check_stage(home,m)
                engine=core.Engine(home,"candidate",m)
                try:
                    ready=engine.setup()
                    need(VERSION in ready["about"],"not this variant")
                    reply=engine.move(core.decision(moves,True))
                finally:
                    close=engine.close()
                need(close==dict(t="close",role="candidate",exit=0,clean=True,stderr_sha256=core.EMPTY),
                     "unhealthy engine exit")
                x,y=reply["xy"]
                need(0<=x<15 and 0<=y<15 and [x,y] not in moves, "illegal tail move")
                d=ref["choices"][str(y*15+x)]
                claims=[a for a in reply["messages"] if a.startswith("MESSAGE Tail oracle")]
                need(len(claims)==1 and not any("Standard proof" in a for a in reply["messages"]),
                     "missing or overlapping proof")
                match=tail.MARK.fullmatch(claims[0])
                need(match, "malformed tail result")
                n,v,calls,ms=map(int,match.groups())
                need(n==holes and v==d==ref["distance"] and calls>0 and 0<=ms<=350 and
                     0<reply["elapsed_ns"]<=500000000, "tail reference mismatch")
                result.append(dict(game=game,holes=n,rule=rule,choice=[x,y],distance=d,
                                   marker=claims[0],elapsed_ns=reply["elapsed_ns"]))
            core.check_stage(home,m)
    return result


def run(args):
    # Resolve before clients change their working directory to the runtime.
    args.stock, args.engine, args.runtime = args.stock.resolve(), args.engine.resolve(), args.runtime.resolve()
    need(len(os.sched_getaffinity(0))==1, "pin the entire check to one CPU")
    need(core.filehash(args.engine)==args.sha256 and core.filehash(args.stock)==STOCK,
         "binary digest changed")
    config=args.runtime/"config.toml"
    report=dict(scope="combined regression only",games=0,qualification=False,
                cpu=sorted(os.sched_getaffinity(0)),threads=1,
                builds=dict(stock=STOCK,candidate=args.sha256),reference_sha256=OLD,
                tails=check_tails(args),proofs=[],short_fallbacks=[])
    proof_line=proof.fixture()
    for turn in range(8):
        coords=[proof.transform(p,turn) for p in proof_line]
        hit=proof.run(args.engine,config,coords[:-1],ms=3000)
        need(VERSION in hit["identity"] and hit["move"]==coords[-1] and
             "proof" in hit and hit["proof"]["plies_at_most"]==29, "long proof regression")
        report["proofs"].append(hit)
        short=proof.run(args.engine,config,coords[:-1],ms=350)
        need(VERSION in short["identity"] and "proof" not in short,"short proof was not disabled")
        report["short_fallbacks"].append(dict(**short,same_target=short["move"]==coords[-1]))
    four.prove()
    report["counterfours"]=[four.analyze(args.engine,config,i) for i in range(8)]
    need(all(q["score"] in ("+M3","+M5","+M7") for q in report["counterfours"]),
         "counterfour regression")
    renju.prove()
    rr=report["renju"]=renju.check_engine(args.engine,config)
    need(all(q["correct"]==8 for q in rr.values()), "stale Renju endpoint")
    report["openings"]=pro.run(args.stock,args.engine,args.runtime,True)
    need(core.filehash(args.engine)==args.sha256 and core.filehash(args.stock)==STOCK,
         "binary changed during test")
    return report


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--engine",required=True,type=Path)
    p.add_argument("--sha256",required=True)
    p.add_argument("--stock",required=True,type=Path)
    p.add_argument("--runtime",required=True,type=Path)
    try:
        print(json.dumps(run(p.parse_args()),sort_keys=True,indent=2))
    except (OSError,ValueError,RuntimeError,KeyError,TypeError) as err:
        p.error(str(err))
