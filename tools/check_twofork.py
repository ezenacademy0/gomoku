#!/usr/bin/env python3
"""TwoFork-1 diagnostic: independent flat replay first, then matched cold engine actions."""
from argparse import ArgumentParser, Namespace
from collections import Counter
from hashlib import shake_256
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import rapfi_match as m
from rapfi_match import need

ROOT = Path(__file__).resolve().parents[1]
DEV = "e729b5659fe46b80d14b44d262b449ab43e11d9b33235f522c08e9832c4e0a4d"
BASE = "6600175b328f9b3cec60ef4f399b29545da3473c939dbd1f24524647e649d52b"
REG = re.compile(r"MESSAGE TwoFork \| Removed (\d+) \| Kept (\d+) \| Mask ([01]{225}) \| Time (\d+)ms")
RULES = ("standard","freestyle")
ALL = (1 << 225) - 1


def transform(moves, d):
    transformed=[]
    for x,y in moves:
        if d & 4: x,y=y,x
        transformed.append([14-x if d&1 else x,14-y if d&2 else y])
    return transformed


def public():
    raw=(ROOT/"openings/standard-development-v3.json").read_bytes()
    need(m.sha(raw)==DEV,"developer inputs changed")
    starts=m.parse(raw)["openings"]
    need(len(starts)==4 and starts[-1]["id"]=="stock-14-00050","unexpected fixtures")
    for d in range(8):
        yield f"focus-{d}", "standard", transform(starts[-1]["moves"], d)
    for rule in RULES:
        for row in starts[:3] if rule=="standard" else starts:
            yield f"{rule}-{row['id']}", rule, row["moves"]


def synthetic():
    # Public deterministic, disconnected from the evaluator and all match histories.
    for k in range(128):
        size=28+(k % 33)
        source=shake_256(b"TwoFork-1/static/"+k.to_bytes(2,"big")).digest(225*4)
        ordered=sorted(range(225),key=lambda p:(source[4*p:4*p+4],p))
        moves=[]
        # Skip occupied or terminal placements, never substitute a seed.
        for i in ordered:
            p=[i%15,i//15]
            board=m.board(moves,"freestyle")
            if not m.place(board,p,1+len(moves)%2,"freestyle"):
                moves.append(p)
            if len(moves)==size: break
        need(len(moves)==size,"cannot complete sample")
        yield f"synthetic-{k:03}",RULES[k%2],moves


def flat(history):
    board=["0"]*225
    for i,(x,y) in enumerate(history):
        q=x+15*y
        need(0<=x<15 and 0<=y<15 and board[q]=="0","input")
        board[q]=str(1+(i+len(history))%2)
    return "".join(board)


def kernel(exe):
    records=list(public())+list(synthetic())
    text=""
    for name,rule,history in records:
        m.board(history,rule)
        text+=f"{name} {int(rule=='standard')} {flat(history)}\n"
    raw=subprocess.run([str(exe.resolve())], input=text, capture_output=True, text=True,
                       check=True,timeout=120)
    need(not raw.stderr,"unexpected verifier stderr")
    lines=raw.stdout.splitlines()
    need(len(lines)==len(records)==143,"incomplete kernel")
    masks={}
    extended=Counter()
    for line,(name,rule,history) in zip(lines,records):
        label,bitstring,replies,count,*witnesses=line.split()
        need(label==name and re.fullmatch("[01]{225}",bitstring),"wrong kernel sequence")
        mask=int(bitstring,2)
        need(mask.bit_count()==len(witnesses)==int(count) and int(replies)>=0,"kernel totals")
        found=set()
        for w in witnesses:
            q=[int(x) for x in w.split(":")]
            need(len(q)==8 and len(set(q))==8 and all(0<=x<225 for x in q),"bad witness")
            need(q[0] not in found and (1<<q[0])&mask,"missing witness")
            found.add(q[0])
        masks[name]=mask
        tag="synthetic" if name.startswith("synthetic-") else "public"
        extended[tag+"_certified"]+=int(count)
        extended[tag+"_first_defenses"]+=int(replies)
        extended[tag+"_active"]+=int(bool(mask))
    return dict(boards=len(lines),counts=dict(extended),certificates_sha256=m.sha(raw.stdout.encode())), masks, raw.stdout


def schedule():
    for n in (1,9):
        for j,(cap,ms) in enumerate(((4096,3000),(0,500))):
            entries=list(public())
            if n==1: entries=entries[:8]
            if j: entries.reverse()
            for i,(name,rule,history) in enumerate(entries):
                yield dict(case=name,rule=rule,threads=n,cap=cap,external_ms=ms,internal_ms=ms-150,
                           candidate_first=bool((i+j)%2)),history


def profile(digest,proof):
    return dict(schema="twofork-scan-v1",candidate=digest,baseline=BASE,games=0,qualification=False,
                cpus=list(range(9)),hash_kib=131072,assets={**m.PINNED,m.MODEL:m.CLASSICAL["0.44.01"]},
                source=m.filehash(Path(__file__)),transport=m.filehash(Path(m.__file__)),
                public_starts=DEV,kernel=proof)


def order(spec):
    return tuple(reversed(m.ROLES)) if spec["candidate_first"] else m.ROLES


def validate(row,spec,history,role,mask):
    ready,move,close=(row[k] for k in ("ready","move","close"))
    need(m.pack(spec)==m.pack(row["spec"]) and row["command"]==
         f"INFO max_node {spec['cap']}\n"+m.decision(history,True),"changed request")
    tag='Gomoku-Lab 1'+(' TwoFork-v1' if role=="candidate" else '')+'"'
    need(ready["role"]==role and tag in ready["about"] and m.ABOUT.fullmatch(ready["about"]),"identity")
    need(ready["commands"]==m.commands(dict(rule=spec["rule"],engine_ms=spec["internal_ms"],
                threads=spec["threads"],hash_kib=131072)),"options")
    need(close==dict(t="close",role=role,exit=0,clean=True,stderr_sha256=m.EMPTY),"unclean exit")
    xy=move["xy"]
    need(m.COORD.fullmatch(move["reply"]) and list(map(int,move["reply"].split(",")))==xy
         and xy not in history and 0<move["elapsed_ns"]<=spec["external_ms"]*m.NS
         and move["elapsed_ns"]==move["read_ns"]-move["start_ns"] and m.HASH.fullmatch(move["marker"])
         and 1<=move["about_seen"]<=move["about_sent"],"clock or action")
    q=1<<(xy[0]+15*xy[1])
    signs=[s for s in move["messages"] if s.startswith("MESSAGE TwoFork")]
    need(len(signs)<=int(role=="candidate"),"wrong activation")
    removed=0
    if signs:
        r=REG.fullmatch(signs[0])
        need(r,"malformed report")
        n,remaining,bits,elapsed=r.groups()
        removed=int(bits,2)
        need(removed and not removed & ~mask and removed.bit_count()==int(n)
             and int(remaining)>0 and not removed & q and int(elapsed)<=spec["external_ms"],
             "unproved removal or illegal output")
    return dict(action=xy,excluded=removed.bit_count(),certified_loss=bool(q & mask),
                removed=removed,elapsed_ns=move["elapsed_ns"])


def compare(rows, spec, history, masks):
    a,b=[validate(rows[r],spec,history,r,masks[spec["case"]]) for r in m.ROLES]
    changed=a["action"]!=b["action"]
    first=1<<(a["action"][0]+15*a["action"][1])
    return dict(**spec,lab1=a["action"],candidate=b["action"],different=changed,
                filtered=b["excluded"],old_certified_loss=a["certified_loss"],
                new_certified_loss=b["certified_loss"],lab1_action_removed=bool(first & b["removed"]),
                avoided_certificate=a["certified_loss"] and not b["certified_loss"] and bool(first & b["removed"]),
                new_certificate=b["certified_loss"] and not a["certified_loss"],
                max_ns=max(a["elapsed_ns"],b["elapsed_ns"]))


def live(args,head,masks):
    need(sorted(os.sched_getaffinity(0))==head["cpus"],"requires 0..8")
    with args.log.open("xb") as journal, TemporaryDirectory(dir=args.log.parent) as tmp:
        m.append(journal,head)
        dirs={}
        for spec,history in schedule():
            cfg=Namespace(candidate=args.candidate,baseline=args.lab1,config_dir=args.runtime,
                          rule=spec["rule"],threads=spec["threads"],turn_ms=spec["external_ms"],
                          hash_kib=head["hash_kib"],margin_ms=150,mode="diagnostic",allow_selfplay=False)
            group=(cfg.rule,cfg.threads)
            if group not in dirs:
                home=Path(tmp)/(cfg.rule+str(cfg.threads))
                home.mkdir()
                blank=m.pack(dict(size=15,rule=cfg.rule,openings=[dict(id="setup",moves=[])]))
                reg=m.inputs(cfg,blank)
                need(reg["assets"]==head["assets"] and reg["candidate_sha256"]==head["candidate"]
                     and reg["baseline_sha256"]==BASE,"binaries or assets changed")
                m.stage(home,cfg,reg)
                dirs[group]=(home,reg)
            home,reg=dirs[group]
            config=dict(reg,turn_ms=cfg.turn_ms,engine_ms=spec["internal_ms"])
            m.check_stage(home,config)
            for role in order(spec):
                engine=m.Engine(home,role,config)
                try:
                    ready=engine.setup()
                    cmd=f"INFO max_node {spec['cap']}\n"+m.decision(history,True)
                    move=engine.move(cmd)
                finally:
                    close=engine.close()
                row=dict(spec=spec,ready=ready,command=cmd,move=move,close=close)
                m.append(journal,row)
                validate(row,spec,history,role,masks[spec["case"]])
        for home,reg in dirs.values():m.check_stage(home,reg)
    print("No games. Log SHA-256:",m.filehash(args.log))


def verify(args,head,masks):
    data=args.log.read_bytes()
    need(m.sha(data)==args.log_sha256,"wrong log")
    records=[m.parse(s) for s in data.splitlines()]
    need(len(records)==93 and m.pack(records[0])==m.pack(head)
         and b"".join(map(m.pack,records))==data,"incomplete or changed profile")
    compared=[]
    planned=list(schedule())
    need(len(planned)==46,"schedule size")
    for i,(spec,history) in enumerate(planned):
        pair=dict(zip(order(spec),records[1+2*i:3+2*i]))
        compared.append(compare(pair,spec,history,masks))
    groups={}
    for label,predicate in [("focus-nodes",lambda r:r["case"].startswith("focus-") and r["cap"]>0),
                            ("focus-clock",lambda r:r["case"].startswith("focus-") and not r["cap"]),
                            ("controls",lambda r:not r["case"].startswith("focus-"))]:
        part=[r for r in compared if predicate(r)]
        fields=("different","old_certified_loss","new_certified_loss","lab1_action_removed",
                "avoided_certificate","new_certificate")
        groups[label]=dict(pairs=len(part),activated=sum(r["filtered"]>0 for r in part),
                           **{k:sum(int(r[k]) for r in part) for k in fields})
    print(json.dumps(dict(games=0,qualification=False,log_sha256=args.log_sha256,kernel=head["kernel"],
                          max_ns=max(r["max_ns"] for r in compared),groups=groups,pairs=compared),
                     indent=2,sort_keys=True))


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--checker",type=Path,required=True)
    p.add_argument("--write-certificates",type=Path)
    sub=p.add_subparsers(dest="operation",required=True)
    sub.add_parser("kernel")
    run=sub.add_parser("run")
    audit=sub.add_parser("verify")
    for cli in (run,audit):
        cli.add_argument("--candidate-sha256",required=True)
        cli.add_argument("--log",type=Path,required=True)
    for name in ("lab1","candidate","runtime"):
        run.add_argument("--"+name,type=Path,required=True)
    audit.add_argument("--log-sha256",required=True)
    args=p.parse_args()
    proof,masks,text=kernel(args.checker)
    if args.write_certificates:
        with args.write_certificates.open("x") as out:
            out.write(text)
    if args.operation=="kernel":
        print(json.dumps(proof,sort_keys=True))
    else:
        need(re.fullmatch("[a-f0-9]{64}",args.candidate_sha256),"invalid digest")
        (live if args.operation=="run" else verify)(args,profile(args.candidate_sha256,proof),masks)
