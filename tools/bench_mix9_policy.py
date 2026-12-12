#!/usr/bin/env python3
"""Predeclared 15x15 policy memo tests. No games or strength inference."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import re
from statistics import median
import subprocess
import threading

from bench_mix9_tile import POSITIONS
from prepare_networks import FILES

SEED = 453917
NAMES = ("stock","lab1","rc1","memo","audit")
VERSION = dict(stock="0.44.01",lab1=' Gomoku-Lab 1"',rc1=' Gomoku-Lab 2 RC1"',
               memo=' Gomoku-Lab 2 RC1 Policy-M1"',audit=' Gomoku-Lab 2 RC1 Policy-M1 AUDIT"')
ASSETS = ("config.toml","model210901.bin","mix9svqfreestyle_bsmix.bin.lz4",
          "mix9svqstandard_bs15.bin.lz4","mix9svqrenju_bs15_black.bin.lz4",
          "mix9svqrenju_bs15_white.bin.lz4")
DEPTH = {"pilot":16,"compare":17,"confirm":18}
LABEL = {1:"standard",0:"freestyle",4:"renju"}
def verify_header(header):
    arms = {x[2] for x in plan(header["phase"])}
    hashes = header["binaries"]
    check(set(hashes)==arms and len(set(hashes.values()))==len(arms)
          and all(re.fullmatch("[0-9a-f]{64}",s) for s in hashes.values()),
          "malformed or duplicate builds")
    check(header["assets"]=={Path(k).name:v for k,v in FILES.items()},"unverified networks")




def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def triple(h):
    for side in (h[::2],h[1::2]):
        for x,y in side:
            for dx,dy in ((1,0),(0,1),(1,-1),(1,1)):
                if sum((x+k*dx,y+k*dy) in side for k in range(5)) >= 3:
                    return True
    return False


def inputs(phase):
    if phase == "pilot":
        return [list(POSITIONS[i]) for i in (0,4,8,6)]
    rng = random.Random(SEED)
    pool = [(x,y) for y in range(4,11) for x in range(4,11) if (x,y)!=(7,7)]
    positions = []
    for rule in (1,0,4):
        for length in (4,5,6,7):
            while True:
                stones = [(7,7)] + rng.sample(pool,length-1)
                if not triple(stones):
                    break
            positions.append([rule,15,''.join(chr(97+x)+str(y+1) for x,y in stones)])
    return positions


def plan(phase):
    rng = random.Random(98303)
    for repeat in range(dict(pilot=1,compare=4,confirm=2)[phase]):
        order = list(range(len(inputs(phase))))
        rng.shuffle(order)
        for i in order:
            if phase == "pilot":
                arms = NAMES
            elif phase == "compare":
                arms = [NAMES[(i+repeat+j)%4] for j in (0,1,3,2)]
            else:
                arms = ("rc1","memo") if (repeat+i)%2 == 0 else ("memo","rc1")
            for arm in arms:
                yield repeat,i,arm


def search(path,runtime,role,position,depth):
    rule,n,seq = position
    points = [(ord(x)-97,int(y)-1) for x,y in re.findall(r"([a-z])(\d+)",seq)]
    cmds = ["ABOUT",f"START {n}",f"INFO rule {rule}","INFO thread_num 1",
            "INFO timeout_turn 0","INFO timeout_match 0","INFO max_node 0",
            f"INFO max_depth {depth}","INFO show_detail 2","INFO strength 100",
            "INFO pondering 0","INFO usedatabase 0","BOARD",
            *(f"{x},{y},{1+(j+len(points))%2}" for j,(x,y) in enumerate(points)),"DONE"]
    with subprocess.Popen([str(path),"--config","config.toml"],cwd=runtime,text=True,
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as proc:
        watchdog = threading.Timer(90,proc.kill)
        watchdog.start()
        lines = []
        try:
            proc.stdin.write("\n".join(cmds)+"\n")
            proc.stdin.flush()
            for line in proc.stdout:
                line = line.strip()
                lines.append(line)
                if re.fullmatch(r"\d+,\d+",line):
                    move = line
                    break
            else:
                raise ValueError(f"engine stopped before move: {role} {lines[-4:]}")
            tail,_ = proc.communicate("END\n",timeout=10)
            lines.extend(tail.splitlines())
        finally:
            watchdog.cancel()
            watchdog.join()
            if proc.poll() is None:
                proc.kill()
    check(proc.returncode==0,"engine did not exit cleanly")
    check(any('name="Rapfi"' in s and VERSION[role] in s
              and (role!="stock" or "Gomoku-Lab" not in s) for s in lines),"wrong build")
    check(not any(re.search(r"ERROR|UNKNOWN|failed|disabled|internal config",s,re.I)
                  for s in lines),"engine or weight failure")
    check(any("mix9svq nnue: weight loaded" in s for s in lines),"missing Mix9SVQ")
    xy = tuple(map(int,move.split(",")))
    check(xy not in points and all(0<=v<n for v in xy),"illegal response")
    def last(k):
        tag = "INFO "+k+" "
        return next(s[len(tag):] for s in reversed(lines) if s.startswith(tag))
    trace = "\n".join(s for s in lines if re.match(
        r"INFO (DEPTH|SELDEPTH|TOTALNODES|NODES|EVAL|WINRATE|BESTLINE) ",s))
    counts = [tuple(map(int,m.groups())) for s in lines
              if (m:=re.fullmatch(r"MESSAGE POLICY_AUDIT (\d+) (\d+) (\d+)",s))]
    check(bool(counts) == (role=="audit" and n==15),"audit not active or wrong geometry")
    return dict(move=move,depth=int(last("DEPTH")),nodes=int(last("TOTALNODES")),
                ms=int(last("TOTALTIME")),eval=last("EVAL"),
                trace=sha256(trace.encode()).hexdigest(),
                audit=[sum(c[k] for c in counts) for k in range(3)])


def summarize(header,rows):
    phase = header["phase"]
    positions = inputs(phase)
    check(header["positions"]==positions and header["depth"]==DEPTH[phase],"changed cases")
    check(header["games"] == 0 and header["threads"] == 1 and len(header["cpu"]) == 1,
          "wrong runtime conditions")
    expected = list(plan(phase))
    verify_header(header)
    check(len(rows)==len(expected),"missing or extra runs")
    ref,blocks,context = {},{},{}
    queries=hits=checked=0
    for r,(round_no,i,arm) in zip(rows,expected):
        check((r["round"],r["index"],r["arm"])==(round_no,i,arm),"order changed")
        check(r["depth"]==DEPTH[phase] and r["nodes"]>0,"did not reach fixed depth")
        if phase!="pilot":
            check(r["ms"]>0,"below timer resolution")
        tag = "rc1" if arm in ("memo","audit") else arm
        identity = [r[k] for k in ("move","depth","nodes","eval","trace")]
        check(ref.setdefault((tag,i),identity)==identity,f"trace mismatch: {arm} at {i}")
        q,h,c = r["audit"]
        check(0<=h<=q and c>=0 and ((q>0)==(arm=="audit" and positions[i][1]==15)),
              "invalid audit counters")
        queries+=q; hits+=h; checked+=c
        blocks.setdefault((round_no,i),{})[arm] = r["ms"]
        subtotal = context.setdefault(arm,Counter())
        subtotal["ms"] += r["ms"]
        subtotal["nodes"] += r["nodes"]
        subtotal["calls"] += 1
    if phase=="pilot":
        return dict(queries=queries,hits=hits,checked_logits=checked,
                    pass_mechanism=queries>0 and hits*20>=queries and checked>=5000)
    def totals(indices):
        pairs = [(times["rc1"],times["memo"]) for (_,i),times in blocks.items() if i in indices]
        first,second = map(sum,zip(*pairs))
        faster = sum(a>b for a,b in pairs)
        grouped = {i:sum(t["rc1"]-t["memo"] for (_,j),t in blocks.items() if j==i)
                   for i in indices}
        return dict(pairs=len(pairs),rc1_ms=first,memo_ms=second,ratio=first/second,
                    median_ratio=median(a/b for a,b in pairs),faster_pairs=faster,
                    faster_positions=sum(d>0 for d in grouped.values()))
    overall = totals(range(len(positions)))
    by_rule = {key:totals([i for i,x in enumerate(positions) if x[0]==rule])
               for rule,key in LABEL.items()}
    gate = min(b["ratio"] for b in by_rule.values()) >= .99
    if phase=="compare":
        gate &= (overall["ratio"]>=1.02 and overall["median_ratio"]>=1.01
                 and overall["faster_pairs"]>=30 and overall["faster_positions"]>=8)
    else:
        gate &= overall["ratio"]>1 and overall["faster_positions"]>=7
    return dict(context=context,overall=overall,by_rule=by_rule,pass_time=gate)


def run(a):
    cpu = sorted(os.sched_getaffinity(0))
    check(len(cpu)==1,"pin to one CPU")
    phases = list(plan(a.phase))
    arms = sorted(set(x[2] for x in phases))
    engines = {label:getattr(a,label).resolve() for label in arms}
    runtime = a.runtime.resolve()
    hashes = {label:digest(path) for label,path in engines.items()}
    check(len(set(hashes.values()))==len(hashes),"duplicate builds")
    header = dict(phase=a.phase,games=0,threads=1,cpu=cpu,depth=DEPTH[a.phase],
                  positions=inputs(a.phase),binaries=hashes,
                  assets={f:digest(runtime/f) for f in ASSETS},
                  harness=digest(Path(__file__)))
    rows = []
    verify_header(header)
    with a.output.open("x") as out:
        def emit(obj):
            print(json.dumps(obj,separators=(",",":")),file=out,flush=True)
        emit(header)
        for repeat,i,arm in phases:
            result = search(engines[arm],runtime,arm,header["positions"][i],header["depth"])
            row = dict(round=repeat,index=i,arm=arm,**result)
            emit(row)
            rows.append(row)
        check(hashes=={k:digest(f) for k,f in engines.items()} and
              header["assets"]=={f:digest(runtime/f) for f in ASSETS},"changed assets")
        summary = summarize(header,rows)
        emit(dict(complete=True,summary=summary))
    return summary


def replay(path):
    h,*rows,end = [json.loads(line) for line in path.read_text().splitlines()]
    check(h["harness"]==digest(Path(__file__)),"wrong harness version")
    summary = summarize(h,rows)
    check(end==dict(complete=True,summary=summary),"summary mismatch")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=[*DEPTH,"replay"])
    parser.add_argument("output",type=Path)
    for key in (*NAMES,"runtime"):
        parser.add_argument("--"+key,type=Path)
    a = parser.parse_args()
    print(json.dumps(replay(a.output) if a.phase=="replay" else run(a),indent=2))
