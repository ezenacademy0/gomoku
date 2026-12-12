#!/usr/bin/env python3
"""C1: deterministic synthetic late-game selection. No candidate engine import.

Only the independent all-children minimax in tests/tail_reference.cpp can
assign labels. Rejecting or changing a board after seeing play is forbidden.
"""
from __future__ import annotations

from argparse import ArgumentParser
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import time

REF = {"tail_reference.h":"549a9c00604d90784de6f221e3b1e1c859a5dc2f7b38eddc457d2da9ac283d22",
       "tail_reference.cpp":"567d2ba3b9e9919214052efebc1e78b29cb8de0934cf25bcb06b512f81c2e8a1"}
DOMAIN = b"ezenacademy0/gomoku/Lab-Tail-C1/6fb2c12e/9e5d717189e70d73f54bdf58b85964a3"
MODES = ("standard","freestyle")
KINDS = ("quiet5","chain7","check9","save","delay")
ATTEMPTS, SEARCH_NODES, CPU_CAP = 12,1024,55
CELLS = set(range(225))
ALL = (1<<225)-1
FIVES = tuple(frozenset(x+i*dx+15*(y+i*dy) for i in range(5))
              for x in range(15) for y in range(15)
              for dx,dy in ((1,0),(0,1),(1,1),(1,-1))
              if 0<=x+4*dx<15 and 0<=y+4*dy<15)


def need(ok,why):
    if not ok:
        raise ValueError(why)


def pack(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def digest(data):
    return sha256(data).hexdigest()


def xy(p):
    return [p%15,p//15]


def point(x,y):
    need(0<=x<15 and 0<=y<15,"off-board template")
    return x+15*y


def rank(pool,seed,domain):
    return sorted(pool,key=lambda p:(sha256(seed+domain+bytes([p])).digest(),p))


def slots():
    for rule in MODES:
        for kind in KINDS:
            for side in (1,2):
                yield f"{rule}-{kind}-{side}",kind,side,(rule,)
    for side in (1,2):
        yield f"paired-edge-{side}","edge",side,MODES


def orientation(p,k):
    x,y = xy(p)
    if k&4:
        x,y = y,x
    if k&1:
        x = 14-x
    if k&2:
        y = 14-y
    return point(x,y)


def canonical(grid):
    # Independent physical boards (not the two intentional edge-rule reuses).
    return min(bytes(3-grid[orientation(i,k)] if swap and grid[orientation(i,k)]
                     else grid[orientation(i,k)] for i in range(225))
               for swap in (True,False) for k in range(8))


def motif(kind,me):
    """Prescribed tactical windows. Fill the rest without using game data."""
    them = 3-me
    fixed,allowed = {point(7,7):1},set()

    def pin(q,c):
        need(fixed.setdefault(q,c)==c,"contradictory pins")
        return q

    def line(x,y,dx,dy,s):
        return [point(x+j*dx,y+j*dy) for j in s]

    def cross(x,y,owner,quiet):
        # Two 6-cell lines. Both endpoints, the crossing and (if quiet)
        # one extra inner point on each axis are still vacant.
        for d in ((1,0),(0,1)):
            cells = line(x,y,*d,range(-3,5))
            for t,q in enumerate(cells,-3):
                pin(q,(3-owner if t in (-3,4) else 0 if t in (-2,0,3)
                       or (quiet and t==1) else owner))
            allowed.update((frozenset(cells[1:6]),frozenset(cells[2:7])))
        return point(x,y)

    def window(x,y,dx,dy,c,holes):
        # A single bounded length-five window, with guards where on board.
        cells = line(x,y,dx,dy,range(5))
        for j,q in enumerate(cells):
            pin(q,0 if j in holes else c)
        for j in (-1,5):
            a,b = x+j*dx,y+j*dy
            if 0<=a<15 and 0<=b<15:
                pin(point(a,b),3-c)
        allowed.add(frozenset(cells))

    if kind=="quiet5":
        keys = [cross(4,4,me,True)]
    elif kind in ("chain7","check9"):
        # Each of two inner placements forces a distinct vertical block.
        # Then the remaining inner placement makes a double-ended four.
        cells = line(2,6,1,0,range(8))
        for i,q in enumerate(cells):
            pin(q,them if i in (0,7) else me if i==2 else 0)
        allowed.update((frozenset(cells[1:6]),frozenset(cells[2:7])))
        window(5,2,0,1,me,{2,4})
        window(6,6,0,1,me,{0,2})
        keys = [point(5,6),point(6,6)]
        if kind=="check9":
            # A mandatory defense simultaneously sets up a counter-four.
            window(9,10,1,0,me,{2,3})
            window(11,8,0,1,them,{2})
            keys = [point(11,10)]
    elif kind in ("save","delay"):
        keys = [cross(4,4,them,False)]
        if kind=="delay":
            cross(10,10,them,True)
    elif kind=="edge":
        keys = [cross(10,10,them,False)]
        for x in range(6):
            pin(point(x,0),0 if x==2 else me)
        pin(point(6,0),them)
        allowed.update((frozenset(range(5)),frozenset(range(1,6))))
        keys.append(point(2,0))
    else:
        raise ValueError("unknown motif")
    return fixed,allowed,keys


def mask(points):
    return sum(1<<p for p in points)


def fill(fixed,allowed,seed,attempt):
    """Bounded two-color constraint search; never ask a player to label a board."""
    holes = {p for p,c in fixed.items() if not c}
    filled = ALL ^ mask(holes)
    b,w = (mask(p for p,c in fixed.items() if c==color) for color in (1,2))
    want = (filled.bit_count()+1)//2
    clauses = []
    for cells in FIVES:
        if cells in allowed:
            continue
        group = cells-holes
        # Never allow a completed five. Off-target possibilities with 3+
        # blanks can remain if unavoidable, or in the final six attempts.
        m = mask(group)
        if len(group)<=2 and (attempt>=6 or len(group)<2 or not (m&~(b|w))):
            continue
        if not (m&b and m&w):
            clauses.append(m)
    order = rank(CELLS,seed,b"variables")
    preference = mask(rank(CELLS,seed,b"color")[:112])
    nodes = 0

    def solve(dark,light):
        nonlocal nodes
        nodes += 1
        if nodes>SEARCH_NODES:
            return None
        while True:
            free = filled ^ (dark|light)
            missing = want-dark.bit_count()
            if missing<0 or missing>free.bit_count():
                return None
            db = free if missing==free.bit_count() else 0
            dw = free if missing==0 else 0
            shortest,group = 226,0
            for m in clauses:
                if (m&dark) and (m&light):
                    continue
                opts = m&free
                if not opts:
                    return None
                n = opts.bit_count()
                if n==1:
                    if not m&dark:
                        db |= opts
                    if not m&light:
                        dw |= opts
                elif n<shortest:
                    group,shortest = opts,n
            if db&dw:
                return None
            if db|dw:
                dark |= db
                light |= dw
                continue
            if not group:
                chosen = [p for p in order if free&(1<<p)][:missing]
                return dark|mask(chosen)
            bit = next(1<<p for p in order if group&(1<<p))
            for as_dark in (bool(bit&preference),not bool(bit&preference)):
                found = solve(dark|bit,light) if as_dark else solve(dark,light|bit)
                if found is not None:
                    return found
            return None
    result = solve(b,w)
    if result is None:
        return None
    return [0 if p in holes else 1 if result&(1<<p) else 2 for p in range(225)]


def construct(name,kind,side,attempt):
    seed = sha256(DOMAIN+b"/"+name.encode()+b"/"+str(attempt).encode()).digest()
    fixed,allowed,keys = motif(kind,side)
    holes = 11+(side==2)+2*(kind=="delay")
    empty = {q for q,c in fixed.items() if not c}
    for p in rank(CELLS-set(fixed),seed,b"vacancies"):
        if len(empty)==holes:
            break
        if all(max(abs(p%15-q%15),abs(p//15-q//15))>1 for q in empty):
            fixed[p] = 0
            empty.add(p)
    need(len(empty)==holes,"vacancy count")
    g = fill(fixed,allowed,seed,attempt)
    if g is None:
        return None
    k = seed[0]%8
    board = [0]*225
    for p,c in enumerate(g):
        board[orientation(p,k)] = c
    keys = [orientation(p,k) for p in keys]
    need(board[112]==1 and board.count(1)-board.count(2)==side-1,"wrong starter")
    need(not any(len({board[p] for p in segment})==1 and board[next(iter(segment))]
                 for segment in FIVES),"terminal prefix")
    groups = [rank([p for p,c in enumerate(board) if c==color],seed,b"history")
              for color in (1,2)]
    groups[0].remove(112)
    groups[0].insert(0,112)
    history = [xy(groups[i%2][i//2]) for i in range(225-holes)]
    return board,history,keys


def history_grid(history,side):
    """Independently replay every ply. Even an old overline rejects a trace."""
    need(type(history) is list and 211<=len(history)<=224 and history[0]==[7,7],
         "invalid start or length")
    need(type(side) is int and side==(len(history)%2)+1,"wrong mover")
    board = [0]*225
    for ply,xy0 in enumerate(history):
        need(type(xy0) is list and len(xy0)==2 and all(type(n) is int and 0<=n<15 for n in xy0),
             "bad coordinate")
        x,y = xy0
        c,p = 1+ply%2,point(x,y)
        need(not board[p],"repeated cell")
        board[p] = c
        for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
            length = 1
            for sign in (-1,1):
                a,b = x+sign*dx,y+sign*dy
                while 0<=a<15 and 0<=b<15 and board[a+15*b]==c:
                    length += 1
                    a,b = a+sign*dx,b+sign*dy
            need(length<5,"earlier terminal position")
    return board


def value(d):
    # Ordered pairs: win first and quickly, then draw, then lose as late as possible.
    return (int(d>0)-int(d<0),-d)


def check_result(g,r):
    holes = [i for i,c in enumerate(g) if c==0]
    choices = r["choices"]
    need(set(r)=={"choices","children","distance"},"wrong reference fields")
    need(type(choices) is dict and set(choices)==set(map(str,holes)),"legal moves")
    need(all(type(d) is int and abs(d)<=len(holes) and
             (d==0 or (d>0)==(abs(d)%2==1)) for d in choices.values()),"distance type/parity")
    need(type(r["children"]) is int and r["children"]>=len(holes),"reference children")
    need(type(r["distance"]) is int and r["distance"]==max(choices.values(),key=value),
         "best distance")


def qualifies(kind,keys,rule,r):
    scores = {int(k):d for k,d in r["choices"].items()}
    best = r["distance"]
    opts = {p for p,d in scores.items() if d==best}
    if kind=="delay":
        return best==-6 and opts=={keys[0]} and all(d<0 for d in scores.values())
    if kind=="save" or (kind=="edge" and rule=="standard"):
        return best==0 and opts=={keys[0]} and all(d<=0 for d in scores.values())
    if kind=="edge":
        return best==1 and opts=={keys[1]} and min(scores.values())<=0
    target = {"quiet5":5,"chain7":7,"check9":9}[kind]
    return best==target and opts<=set(keys) and min(scores.values())<=0


def cpu():
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time()+children.ru_utime+children.ru_stime


def literal(program,board,rules,start):
    remaining = CPU_CAP-(cpu()-start)
    need(remaining>1,"CPU budget exhausted; preserve incomplete screen")
    def child_limit():
        limit = min(12,math.floor(remaining))
        resource.setrlimit(resource.RLIMIT_CPU,(limit,limit))
    rows = "".join(r+" "+"".join(map(str,board))+"\n" for r in rules)
    p = subprocess.run([str(program.resolve())],input=rows.encode(),capture_output=True,
                       timeout=45,check=True,preexec_fn=child_limit)
    need(not p.stderr,"unexpected literal diagnostics")
    answer = [json.loads(line) for line in p.stdout.splitlines()]
    need(len(answer)==len(rules),"missing literal result")
    for item in answer:
        check_result(board,item)
    return dict(zip(rules,answer))


def source_pins(source):
    for name,h in REF.items():
        need(digest((source/name).read_bytes())==h,"reference source mismatch")
    return dict(schema="tail-challenge-C1",generator=digest(Path(__file__).read_bytes()),
                reference_sources=REF,domain_sha256=digest(DOMAIN),max_attempts=ATTEMPTS,
                max_fill_nodes=SEARCH_NODES,max_cpu_seconds=CPU_CAP,
                schedule=[list(x) for x in slots()],games=0)


def select(program,source,emit):
    start = cpu()
    cases,used = [],set()
    for name,kind,side,rules in slots():
        for attempt in range(ATTEMPTS):
            need(cpu()-start<CPU_CAP,"CPU budget exhausted")
            common = dict(slot=name,attempt=attempt)
            obj = construct(name,kind,side,attempt)
            if obj is None:
                emit(dict(common,status="unsat-or-limit"))
                continue
            g,history,keys = obj
            need(history_grid(history,side)==g,"history/grid mismatch")
            key = digest(canonical(g))
            if key in used:
                emit(dict(common,status="duplicate",geometry=key))
                continue
            used.add(key)
            emit(dict(common,status="intent",geometry=key,history=digest(pack(history))))
            scores = literal(program,g,rules,start)
            ok = all(qualifies(kind,keys,r,scores[r]) for r in rules)
            emit(dict(common,status="selected" if ok else "outside",scores=scores))
            if ok:
                cases.extend(dict(id=name+"-"+r,kind=kind,rule=r,side=side,geometry=key,
                                  moves=history,reference=scores[r]) for r in rules)
                break
        else:
            raise ValueError("no qualified fixture; preserve failed stratum "+name)
    need(len(cases)==24 and cpu()-start<=CPU_CAP,"incomplete or exceeded budget")
    return pack(dict(**source_pins(source),cases=cases))


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("action",choices=["screen","replay"])
    ap.add_argument("--literal",type=Path,required=True)
    ap.add_argument("--literal-sha256",required=True)
    ap.add_argument("--source",type=Path,default=Path(__file__).resolve().parents[1]/"tests")
    ap.add_argument("--journal",type=Path,required=True)
    ap.add_argument("--split",type=Path,required=True)
    ap.add_argument("--split-sha256")
    ap.add_argument("--journal-sha256")
    a = ap.parse_args()
    need(len(os.sched_getaffinity(0))==1,"use one allowed logical CPU")
    need(digest(a.literal.read_bytes())==a.literal_sha256,"wrong literal program")
    first = pack(dict(t="registration",**source_pins(a.source)))
    if a.action=="screen":
        need(not a.split.exists() and not a.journal.exists(),"never overwrite prior evidence")
        with a.journal.open("xb") as f:
            def emit(row):
                f.write(pack(row))
                f.flush()
                os.fsync(f.fileno())
            emit(json.loads(first))
            split = select(a.literal,a.source,emit)
            emit(dict(t="seal",split_sha256=digest(split)))
        with a.split.open("xb") as f:
            f.write(split)
    else:
        need(digest(a.journal.read_bytes())==a.journal_sha256 and
             digest(a.split.read_bytes())==a.split_sha256,"wrong evidence seal")
        with a.journal.open("rb") as f:
            need(f.readline()==first,"wrong selection profile")
            def compare(row):
                need(f.readline()==pack(row),"trial mismatch")
            split = select(a.literal,a.source,compare)
            compare(dict(t="seal",split_sha256=digest(split)))
            need(not f.read(1) and a.split.read_bytes()==split,"wrong split")
    print(json.dumps(dict(results=24,physical_boards=22,games=0,split_sha256=digest(split),
                          journal_sha256=digest(a.journal.read_bytes())),sort_keys=True))


if __name__=="__main__":
    main()
