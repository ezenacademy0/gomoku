#!/usr/bin/env python3
"""Offline, stdlib-only reconstruction of the registered Standard B screen.

Reads the frozen trial journal, never an engine. No source files are imported.
Rebuilds the exclusion digests directly from repository data; neither the
original directory structure nor the local inventory-builder is required.
"""
from collections import Counter
from datetime import datetime
from hashlib import sha256, shake_256
from itertools import combinations, product
import json
from pathlib import Path
import re
import sys

BASE = Path(__file__).resolve().parent
OPENINGS = BASE.parent.parent / "openings"
REG = "adffca9801649e9fe3d719ac128d232e020d224530019bcffcbd37932fc9b0b3"
COMMIT = "b607559f8e4e7add1208ac3280880880146e624e"
JOURNAL = "77f17840e5bca25e740d943738bccd6fcc6a4296f45c69519f994bc7599d30d1"
SPLIT = "3c764472f14d955878af2879893af464ce3677d3215fc25328f2580da23a2ece"
OPENING_HASH = {
    "standard-holdout.json": "22dd1c8f1e4968742d5a78c68df3decdc4ea0be8ae92b2c47a61c7064d68d582",
    "standard-development-v3.json": "e729b5659fe46b80d14b44d262b449ab43e11d9b33235f522c08e9832c4e0a4d",
    "standard-smoke.json": "ff59b5204c46bfd439b2e2134d3e0485e0798f189b16cdc2c3a56612f9af3547"}
TRIALS = "a81f57c04e1e4cc17471714ade00a8788e00e100b14ef4a3a2a64ad5b98f32c0"
AREA = set(product(range(4,11), repeat=2))
NEAR = {(x,y): {(x+a,y+b) for a,b in product((-1,0,1),repeat=2) if (x+a,y+b) in AREA}
        for x,y in AREA}
FIVES = [frozenset((x+i*dx,y+i*dy) for i in range(5))
         for x,y in product(range(15), repeat=2)
         for dx,dy in [(1,0),(0,1),(1,-1),(1,1)]
         if 0 <= x+4*dx < 15 and 0 <= y+4*dy < 15]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def pack(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"))+"\n").encode("ascii")


def digest(raw):
    return sha256(raw).hexdigest()


def checked(path, expected):
    raw = path.read_bytes()
    require(digest(raw)==expected, "SHA-256 mismatch: "+path.name)
    return raw


def key(moves):
    # All eight orientations, two possible color labels, arbitrary translation.
    choices = []
    for a,b,c,d in [(1,0,0,1),(0,-1,1,0),(-1,0,0,-1),(0,1,-1,0),
                    (1,0,0,-1),(-1,0,0,1),(0,1,1,0),(0,-1,-1,0)]:
        v = sorted((a*x+b*y,c*x+d*y,i%2) for i,(x,y) in enumerate(moves))
        x0,y0,_ = v[0]
        for side in (0,1):
            choices.append([(x-x0,y-y0,color^side) for x,y,color in v])
    return digest(pack(min(choices)))


def grow(n, rand, width):
    pos, frontier = [(7,7)], set()
    for j in range(n-1):
        frontier |= NEAR[pos[-1]]
        frontier -= set(pos)
        idx = int.from_bytes(rand[width*j:width*j+width],"big") % len(frontier)
        pos.append(sorted(frontier)[idx])
    return pos


def exclusions(expected):
    out = set()
    def block(points):
        out.update(key(points[:n]) for n in range(6, min(14,len(points))+1))
    for filename, h in OPENING_HASH.items():
        for e in json.loads(checked(OPENINGS/filename,h))["openings"]:
            block(e["moves"])
    # All remaining repeated smoke/diagnostic starting fixtures coincide with
    # those above except for the one public forced-reply handshake fixture.
    block([(7,7),(1,1),(8,7),(3,1),(9,7),(1,3),(10,7),(3,3)])
    prior = json.loads(checked(BASE.parent/"standard-development-v3.json",TRIALS))
    require(len(prior["trials"])==740, "missing development trial")
    for trial in prior["trials"]:
        _,length,index = trial["id"].split("-")
        n,k = int(length),int(index)
        # Match the published v3 generator including its short final slices.
        entropy = sha256(f"{prior['seed']}/{n}/{k}".encode("ascii")).digest()
        block(grow(n,entropy,3))
    require(len(out)==1948 and digest(pack(sorted(out)))==expected,"wrong exclusions")
    return out


def proposals(seed, blocked):
    visited = set()
    for k in range(500_000):
        stream = shake_256(b"ezenacademy0/gomoku/blind-B/1\0"+seed+k.to_bytes(8,"big")).digest(52)
        pts = grow(9+k%6,stream,4)
        black,white = set(pts[::2]),set(pts[1::2])
        bs = [len(w & black) for w in FIVES if w.isdisjoint(white)]
        ws = [len(w & white) for w in FIVES if w.isdisjoint(black)]
        if max(bs+ws)!=3 or min(bs.count(2),ws.count(2))<2:
            continue
        h = key(pts)
        if h in visited or any(key(pts[:j]) in blocked for j in range(6,len(pts)+1)):
            continue
        visited.add(h)
        yield k,pts,h
        if len(visited)==2048:
            break


def classify(scores):
    require(isinstance(scores,dict), "invalid evaluations")
    for d,v in scores.items():
        require(d in {str(i) for i in range(1,14)} and
                (type(v) is int or (type(v) is str and re.fullmatch(r"[+-]M(\d+|\*)",v))),
                "bad depth or score")
    if any(type(v) is str for v in scores.values()):
        return "mate_indicator"
    if not {"7","10","13"} <= scores.keys():
        return "missing_depth"
    if max(abs(scores["7"]),abs(scores["10"]))>350 or not 100<=abs(scores["13"])<=250:
        return "out_of_range"
    return "qualified"


def replay():
    reg = json.loads(checked(BASE/"registration.json",REG))
    for name in ("protocol.md","blind_standard_b.py"):
        checked(BASE/name,reg["files"][name])
    seed = bytes.fromhex((BASE/"seed.hex").read_text("ascii"))
    require(len(seed)==32 and digest(seed)==reg["seed_sha256"], "seed mismatch")
    blocked = exclusions(reg["files"]["blocked.json"])
    lines = checked(BASE/"stock-only.jsonl",JOURNAL).splitlines(keepends=True)
    require(len(lines)%2==0 and 0<len(lines)<=4096,"incomplete journal")
    gen = proposals(seed,blocked)
    counts = Counter(dict.fromkeys(("mate_indicator","missing_depth","out_of_range","qualified"),0))
    boards, qualified = {}, {}
    for idx in range(len(lines)//2):
        k,pts,h = next(gen)
        require(lines[2*idx]==pack(dict(index=idx,proposal=k,board_sha256=h,registration=REG)),
                "wrong trial or intent")
        scores = json.loads(lines[2*idx+1])["scores"]
        require(lines[2*idx+1]==pack(dict(index=idx,scores=scores)), "wrong journal row")
        kind = classify(scores)
        counts[kind] += 1
        if kind=="qualified":
            first = len(pts)%2==0
            boards[idx] = pts
            qualified[idx] = (first,first==(scores["13"]>0),abs(scores["13"]))
    # Independent exhaustive selection, not the screener's dynamic program.
    def total(indices,col):
        return sum(qualified[i][col] for i in indices)
    options = [q for q in combinations(qualified,5) if
               2<=total(q,0)<=3 and 2<=total(q,1)<=3]
    require(options, "no feasible split")
    selected = min(options,key=lambda q: (q[-1],q))
    require(selected[-1]==len(lines)//2-1,"late stop")
    split = dict(rule="standard",size=15,openings=[
        dict(id=f"blind-B-{j:02d}",moves=boards[idx]) for j,idx in enumerate(selected,1)])
    require(pack(split)==checked(BASE/"standard-B.json",SPLIT),"split mismatch")
    abs13 = [qualified[i][2] for i in selected]
    return dict(registration_sha256=REG,registration_commit=COMMIT,
                seed_sha256=reg["seed_sha256"],stock_sha256=reg["stock"],
                journal_sha256=JOURNAL,split_sha256=SPLIT,blocked_prefixes=len(blocked),
                probes=len(lines)//2,counts=dict(counts),selected=len(selected),
                black_to_move=total(selected,0),black_favored=total(selected,1),
                min_abs_d13=min(abs13),max_abs_d13=max(abs13),
                scope="supplemental-stock-screen-only",candidate_used=False,
                execution_attested=False)


def main():
    report = replay()
    receipt = json.loads((BASE/"receipt.json").read_bytes())
    timing = receipt.pop("observed_timing")
    require(pack(receipt)==pack(report),"receipt disagreement")
    span = datetime.fromisoformat(timing["stop_utc"]) - datetime.fromisoformat(timing["start_utc"])
    require(timing["exit_code"]==0 and timing["cpu"]==6 and timing["elapsed_ns"]>0
            and abs(timing["elapsed_ns"]-span.total_seconds()*1e9)<1e9,"invalid timing")
    print(json.dumps(report,indent=2,sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (ValueError,KeyError,IndexError,OSError,TypeError,StopIteration) as error:
        sys.exit("B replay failed: "+str(error))

