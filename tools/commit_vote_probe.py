#!/usr/bin/env python3
"""Compare mutable and depth-committed worker votes from the SAME interrupted search.

This is a protocol diagnostic, never a scored game or a comparison against stock.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import tempfile

import rapfi_match as m
from rapfi_match import need

ROOT=Path(__file__).resolve().parents[1]
V3="e729b5659fe46b80d14b44d262b449ab43e11d9b33235f522c08e9832c4e0a4d"
STOCK="ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
TAG='Gomoku-Lab 1 Commit-v1 audit"'
MODES=((4096,3000),(32768,3000),(262144,3000),(0,500))
BUDGET=150
OLD="13821d38fd799b8beef70bc87f1bfa4c4b9816104bd626056c6aeddff90cfe64"
FIRST="fa0c1ae27915c45487efb74723d186dba1905294e3d40d9eed9ee7ac713c5fec"
ROW=re.compile(r"MESSAGE RootAudit (-?\d+)" + r" (-?\d+)"*9)
WIN=re.compile(r"MESSAGE RootDecision (\d+) (\d+)")
RULES=("standard","freestyle")


def choose(ballots):
    # Ballot = ((x,y), score, completed_depth). Reproduce the four Lab 1
    # classes without relying on any C++ comparator or the chosen IDs.
    valid=[i for i,(p,v,d) in enumerate(ballots)
           if d>0 and -30000<=v<=30000 and p!=(-1,-1)]
    if not valid: return 0
    mates=[i for i in valid if ballots[i][1]>=29500]
    normal=[i for i in valid if abs(ballots[i][1])<29500]
    if mates or not normal:
        return max(mates or valid,key=lambda i:ballots[i][1])
    floor=min(ballots[i][1] for i in normal)
    total=Counter()
    for i in normal:
        p,v,d=ballots[i]
        total[p]+=(v-floor+15)*d
    return max(normal,key=lambda i:(total[ballots[i][0]],ballots[i][2],ballots[i][1]))


def point(x,y,history):
    need(0<=x<15 and 0<=y<15 and [x,y] not in history,"illegal ballot")
    return (x,y)


def ballots(messages,n,history,played):
    actual=[]
    for s in messages:
        if s.startswith("MESSAGE RootAudit ") or s.startswith("MESSAGE RootDecision "):
            actual.append(s)
    # A direct tactical engine shortcut or no completed depth is not an
    # opportunity to claim equality. Keep it as explicitly unobserved.
    if not actual:
        return dict(observed=False)
    need(len(actual)==n+1,"torn ballot set")
    raw=[]
    stable=[]
    pending=0
    stale=0
    moved=0
    for j,line in enumerate(actual[:-1]):
        hit=ROW.fullmatch(line)
        need(hit,"bad ballot row")
        i,active,ad,av,ax,ay,bd,bv,bx,by=map(int,hit.groups())
        need(i==j and ad>=0 and (not active or active>ad),"worker or iteration mismatch")
        need(-30003<=av<=30001 and -30003<=bv<=30001,"bad score")
        raw.append((point(ax,ay,history),av,ad))
        if bd:
            need(bd==ad and -30000<=bv<=30000,"unpaired committed depth")
            stable.append((point(bx,by,history),bv,bd))
            if raw[-1]!=stable[-1]:
                need(active and active>bd,"finished ballot changed")
                stale+=1
                moved+=int(raw[-1][0]!=stable[-1][0])
        else:
            need((bd,bv,bx,by)==(0,-30002,-1,-1),"unmarked unavailable vote")
            stable.append(((-1,-1),bv,0))
        pending+=int(active>0)
    hit=WIN.fullmatch(actual[-1])
    need(hit and any(b[2]>0 for b in stable),"missing choice")
    x,y=map(int,hit.groups())
    need(x==choose(raw) and y==choose(stable),"winner mismatch")
    need(tuple(played)==stable[y][0],"engine chose a different action")
    return dict(observed=True,pending_workers=pending,
                changed_worker_records=stale,changed_worker_moves=moved,
                prior_move=raw[x][0],picked_move=stable[y][0],
                decision_changed=raw[x][0]!=stable[y][0],worker_changed=x!=y)


def fixtures():
    raw=(ROOT/"openings/standard-development-v3.json").read_bytes()
    need(m.sha(raw)==V3,"changed diagnostic set")
    starts=m.parse(raw)["openings"]
    need(len(starts)==4,"fixture count")
    for rule in RULES:
        for q in starts:
            m.board(q["moves"],rule)
    return starts


def tasks():
    material=fixtures()
    for n in (2,9):
        for rule in RULES:
            for j,(nodes,external) in enumerate(MODES):
                for e in (list(reversed(material)) if j%2 else material):
                    yield dict(rule=rule,threads=n,start=e["id"],nodes=nodes,external_ms=external,
                               internal_ms=external-BUDGET), e["moves"]


def plan(digest):
    return dict(schema="commit-vote-v1",games=0,threads=[2,9],strength=100,ponder=False,db=False,
                cpus=list(range(9)),hash_kib=131072,stock=STOCK,candidate=digest,starts=V3,
                assets={**m.PINNED,m.MODEL:m.CLASSICAL["0.44.01"]},
                transport=m.filehash(Path(m.__file__)),helper=m.filehash(Path(__file__)))


def summarize(rows):
    tally={}
    for n in (2,9):
        for rule in RULES:
            block=[z for z in rows if z["threads"]==n and z["rule"]==rule]
            seen=[z for z in block if z["observed"]]
            tally[f"{rule}-{n}"]=dict(planned=len(block),observed=len(seen),
                unobserved=len(block)-len(seen),workers=n*len(seen),
                **{k:sum(int(z[k]) for z in seen) for k in
                   ("pending_workers","changed_worker_records","changed_worker_moves",
                    "decision_changed","worker_changed")})
    return tally


def run(a):
    need(sorted(os.sched_getaffinity(0))==list(range(9)), "exclusive CPUs 0..8 required")
    head=plan(a.candidate_sha256)
    need(m.filehash(a.candidate)==head["candidate"] and m.filehash(a.stock)==STOCK,
         "wrong executable")
    # A first-run report formatting bug happened after an intact move was logged.
    # Preserve that move, its original header and its original helper hash, unedited.
    prefix=getattr(a,"first",None)
    if prefix:
        raw=prefix.read_bytes()
        need(m.sha(raw)==FIRST,"wrong initial record")
        prior,record=[m.parse(line) for line in raw.splitlines()]
        need(raw==m.pack(prior)+m.pack(record) and
             m.pack(prior)==m.pack(dict(head,helper=OLD)),"wrong initial header")
        check_record(record,*next(tasks()))
        head["continued_from"]=FIRST
    group=None
    with a.log.open("xb") as log, tempfile.TemporaryDirectory(dir=a.log.resolve().parent) as stage:
        m.append(log,head)
        if prefix:
            m.append(log,record)
        for index,(spec,history) in enumerate(tasks()):
            if prefix and index==0:
                continue
            current=(spec["threads"],spec["rule"])
            args=argparse.Namespace(baseline=a.stock,candidate=a.candidate,config_dir=a.runtime,
                rule=spec["rule"],mode="diagnostic",allow_selfplay=False,threads=spec["threads"],
                hash_kib=head["hash_kib"],turn_ms=spec["external_ms"],margin_ms=BUDGET)
            if current!=group:
                group=current
                blank=m.pack(dict(rule=args.rule,size=15,openings=[dict(id="setup",moves=[])]))
                config=m.inputs(args,blank)
                need(config["assets"]==head["assets"] and config["candidate_sha256"]==head["candidate"]
                     and config["baseline_sha256"]==STOCK,"profile changed")
                home=Path(stage)/(str(group[0])+group[1])
                home.mkdir()
                m.stage(home,args,config)
            entry=dict(config,engine_ms=spec["internal_ms"],turn_ms=spec["external_ms"])
            m.check_stage(home,entry)
            eng=m.Engine(home,"candidate",entry)
            try:
                ready=eng.setup()
                need(TAG in ready["about"],"wrong binary label")
                cmd=f"INFO max_node {spec['nodes']}\n"+m.decision(history,True)
                move=eng.move(cmd)
            finally:
                close=eng.close()
            record=dict(spec=spec,ready=ready,move=move,close=close)
            m.append(log,record)
            check_record(record,spec,history)
        m.check_stage(home,entry)
    print("diagnostic only, 0 games. log SHA-256:",m.filehash(a.log))


def check_record(record,spec,history):
    need(m.pack(record["spec"])==m.pack(spec),"wrong schedule")
    r=record["ready"]
    need(r["role"]=="candidate" and TAG in r["about"] and m.ABOUT.fullmatch(r["about"]),"bad identity")
    need(r["commands"]==m.commands(dict(rule=spec["rule"],engine_ms=spec["internal_ms"],
             threads=spec["threads"],hash_kib=131072)),"bad setup")
    need(record["close"]==dict(t="close",role="candidate",exit=0,clean=True,stderr_sha256=m.EMPTY),
         "unclean exit")
    move=record["move"]
    p=move["xy"]
    need(m.COORD.fullmatch(move["reply"]) and list(map(int,move["reply"].split(",")))==p,
         "changed coordinates")
    point(*p,history)
    need(0<move["elapsed_ns"]<=spec["external_ms"]*m.NS and
         move["elapsed_ns"]==move["read_ns"]-move["start_ns"] and
         m.HASH.fullmatch(move["marker"]) and 1<=move["about_seen"]<=move["about_sent"],"clock/fence")
    return dict(**spec,**ballots(move["messages"],spec["threads"],history,p))


def verify(a):
    data=a.log.read_bytes()
    need(m.sha(data)==a.log_sha256,"wrong log hash")
    rows=[m.parse(line) for line in data.splitlines()]
    head=plan(a.candidate_sha256)
    if "continued_from" in rows[0]:
        need(m.sha(m.pack(dict(head,helper=OLD))+m.pack(rows[1]))==FIRST,"changed initial move")
        head["continued_from"]=FIRST
    need(b"".join(map(m.pack,rows))==data and m.pack(rows[0])==m.pack(head),
         "noncanonical or changed dependencies")
    all_tasks=list(tasks())
    need(len(rows)==1+len(all_tasks)==65,"incomplete")
    report=[check_record(x,*t) for x,t in zip(rows[1:],all_tasks)]
    result=dict(games=0,qualification=False,log_sha256=a.log_sha256,
                by_rule=summarize(report),cases=report)
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--candidate-sha256",required=True)
    cli.add_argument("--log",type=Path,required=True)
    sub=cli.add_subparsers(dest="action",required=True)
    p=sub.add_parser("run")
    p.add_argument("--first",type=Path,help="resume from the preserved one-move prefix, never retry it")
    for key in ("stock","candidate","runtime"):
        p.add_argument("--"+key,type=Path,required=True)
    sub.add_parser("verify").add_argument("--log-sha256",required=True)
    args=cli.parse_args()
    try:
        need(re.fullmatch("[0-9a-f]{64}",args.candidate_sha256),"bad hash")
        (run if args.action=="run" else verify)(args)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        cli.error(str(exc))
