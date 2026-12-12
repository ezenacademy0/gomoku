#!/usr/bin/env python3
"""Known-position diagnostic for Standard proof and defensive root shield. No game score."""
import argparse
from pathlib import Path
import os
import tempfile

import rapfi_match as core
from rapfi_match import need

ROOT = Path(__file__).resolve().parents[1]
HISTORY = "f9a4cce234f15c9ccfdcc8492676529850a189e7caf795e4f0df8dc3b4017d17"
MANIFEST = "7f05996a99125e04a34bd8d32efedcec5a7bc46c6669c43553a06dbb30b39379"
STOCK_LAB = "6600175b328f9b3cec60ef4f399b29545da3473c939dbd1f24524647e649d52b"


def transform(p, i):
    x,y=p
    if i>=4:
        x=14-x
    for _ in range(i%4):
        x,y=14-y,x
    return [x,y]


def prefix():
    file=ROOT/"benchmarks/lab1-dev-500-2t/game-005.jsonl"
    need(core.filehash(file)==HISTORY and core.filehash(file.parent/"manifest.json")==MANIFEST,
         "requires pinned development game and manifest")
    data=[core.parse(line) for line in file.read_bytes().splitlines()]
    run=core.parse((file.parent/"manifest.json").read_bytes())
    fixed=next(r["moves"] for r in run["openings"] if r["id"]==data[0]["opening_id"])
    sequence=fixed+[r["xy"] for r in data if r["t"]=="move"]
    need(len(sequence)==100 and sequence[70:72]==[[3,11],[8,9]],"changed development sequence")
    core.board(sequence[:72],"standard")
    return sequence[:72]


def launch(a, label, path, poses, fn):
    blank=core.pack(dict(rule="standard",size=15,openings=[dict(id="setup",moves=[])]))
    settings=argparse.Namespace(baseline=path,candidate=path,config_dir=a.runtime,mode="diagnostic",
                                rule="standard",allow_selfplay=True,threads=1,turn_ms=a.turn_ms,
                                hash_kib=131072,margin_ms=a.margin_ms)
    m=core.inputs(settings,blank)
    need(m["assets"][core.MODEL]==core.CLASSICAL["0.44.01"],"requires matching dev runtime")
    need(m["baseline_sha256"]==a.pins[label],"binary changed during study")
    with tempfile.TemporaryDirectory(dir=a.output.parent) as tmp:
        stage=Path(tmp)
        core.stage(stage,settings,m)
        for n,i,history in poses:
            core.check_stage(stage,m)
            proc=core.Engine(stage,"baseline",m)
            try:
                ready=proc.setup()
                identity={"lab1":"Gomoku-Lab 1","cert":"Gomoku-Lab 1 Cert-1",
                          "shield":"Gomoku-Lab 1 Cert Shield"}[label]
                need(identity+'", author=' in ready["about"],"wrong engine")
                row=proc.move(core.decision(history,True))
                need(row["xy"] not in history,"occupied move")
            finally:
                close=proc.close()
            need(close["clean"] and close["exit"]==0 and close["stderr_sha256"]==core.EMPTY,
                 "unclean exit")
            markers=[s for s in row["messages"] if s.startswith(("MESSAGE Standard shield",
                                                                 "MESSAGE Standard proof"))]
            mapped=next((x,y) for x in range(15) for y in range(15)
                        if transform([x,y],i)==row["xy"])
            event=dict(engine=label, binary_sha256=m["baseline_sha256"], about=ready["about"],
                       before=n, symmetry=i, prefix_sha256=core.sha(core.pack(history)),
                       selected="%s%d"%(chr(65+mapped[0]),mapped[1]+1),
                       elapsed_ns=row["elapsed_ns"], reply_xy=row["xy"], markers=markers,
                       close=close, about_seen=row["about_seen"], queue_marker=row["marker"],
                       final=[s for s in row["messages"] if s.startswith("MESSAGE Speed ")])
            fn(event)
        core.check_stage(stage,m)


def run(a):
    s=prefix()
    samples=[(n,i,[transform(p,i) for p in s[:n]]) for n in (70,71) for i in range(8)]
    panels=[("lab1",a.lab1),("cert",a.cert),("shield",a.shield)]
    a.pins={name:core.filehash(path) for name,path in panels}
    need(len(set(a.pins.values()))==3 and a.pins["lab1"]==STOCK_LAB,
         "require pinned Lab 1 and two distinct experimental builds")
    affinity=sorted(os.sched_getaffinity(0))
    need(len(affinity)==1,"pin this test to one available CPU")
    with a.output.open("xb") as stream:
        core.append(stream,dict(mode="development-positions-only",turn_ms=a.turn_ms,margin_ms=a.margin_ms,
                                threads=1,hash_kib=131072,rule="standard",games=0,cpus=affinity,
                                history_sha256=HISTORY,manifest_sha256=MANIFEST,builds=a.pins,
                                script_sha256=core.filehash(Path(__file__)),
                                harness_sha256=core.filehash(Path(core.__file__)),
                                assets={**core.PINNED,core.MODEL:core.CLASSICAL["0.44.01"]}))
        # Shift order by orientation to avoid always measuring one build first.
        for i in range(8):
            for label,path in panels[i%3:]+panels[:i%3]:
                launch(a,label,path,[s for s in samples if s[1]==i],lambda row:core.append(stream,row))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ("lab1","cert","shield","runtime","output"):
        p.add_argument("--"+flag,type=Path,required=True)
    p.add_argument("--turn-ms",type=int,default=500)
    p.add_argument("--margin-ms",type=int,default=150)
    p.add_argument("--root",type=Path,default=ROOT,help="source root with the development logs")
    args=p.parse_args()
    ROOT=args.root.resolve()
    run(args)
