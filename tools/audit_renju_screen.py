"""Independent R1 reconstruction and sidecar consistency checks; no engine or runner."""
from __future__ import annotations

from collections import Counter
from hashlib import shake_256
from itertools import product
from pathlib import Path
import re

import verify_rapfi as v
from renju_trace import Position, packed
from verify_rapfi import require


STOCK = "ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
PROTOCOL = "426fb553bcd787eda6ef443d3fee3ad1410affc7312ebfc15b6b7c810be5be39"
BLOCKED = "c1b8e311b1899d73c6ddd94468f777a38c0e0a44422055300dc41ac776b74497"
DEV_ASSETS = {**v.FIXED_ASSETS, "model210901.bin": next(
    k for k,version in v.MODEL_VERSIONS.items() if version=="0.44.01")}
LENGTHS = (7,8,15,16,17,18)
PROFILE = dict(rule="renju",size=15,strength=100,threads=1,hash_kib=32768,
               turn_ms=20000,engine_ms=15000,margin_ms=5000,pondering=False)
AREA = set(product(range(3,12),repeat=2))
NEAR = {(x,y): {(x+a,y+b) for a,b in product((-1,0,1),repeat=2) if (x+a,y+b) in AREA}
        for x,y in AREA}
FIVES = [frozenset((x+i*dx,y+i*dy) for i in range(5))
         for x,y in product(range(15),repeat=2)
         for dx,dy in ((1,0),(0,1),(1,1),(1,-1))
         if 0<=x+4*dx<15 and 0<=y+4*dy<15]


def shape(row, keys):
    require(type(row) is dict and set(row)==set(keys.split()),"unexpected fields: "+keys)


def canonical(raw):
    obj = v.parse(raw)
    require(packed(obj)==raw,"noncanonical or truncated record")
    return obj


def checked(path, digest, cap=4<<20):
    raw = v.read(path,cap)
    require(v.is_sha(digest) and v.digest(raw)==digest,"changed "+path.name)
    return raw


def tactical(moves):
    if len(set(moves))!=len(moves) or not set(moves)<=AREA:
        return False
    b,w = set(moves[::2]),set(moves[1::2])
    xb = [len(line&b) for line in FIVES if not line & w]
    xw = [len(line&w) for line in FIVES if not line & b]
    return max(xb+xw)==3 and min(xb.count(2),xw.count(2))>=2


def sidecars(directory, m):
    """Bind pre-match selection metadata. This alone does not replay the study."""
    proof = m["screen"]
    shape(proof,"registration_sha256 receipt_sha256")
    reg = canonical(checked(directory/"screen-registration.json",proof["registration_sha256"]))
    receipt = canonical(checked(directory/"screen-receipt.json",proof["receipt_sha256"]))
    shape(reg,"format protocol_sha256 seed_sha256 blocked_sha256 additional_sha256 "
              "stock_sha256 code assets profile max_depth")
    tools = {k:h for k,h in m["code"].items() if k!="rapfi_renju_match.py"}
    v.fields(reg,format="renju-r1-registration",stock_sha256=STOCK,assets=DEV_ASSETS,
             blocked_sha256=BLOCKED,code=tools,max_depth=13,protocol_sha256=PROTOCOL)
    for key in ("seed_sha256","protocol_sha256","additional_sha256"):
        require(v.is_sha(reg[key]),"bad R1 "+key)
    cpus = reg["profile"]["cpus"]
    require(type(cpus) is list and len(cpus)==1 and type(cpus[0]) is int and cpus[0]>=0,
            "wrong R1 affinity")
    v.fields(reg,profile=dict(PROFILE,cpus=cpus))
    shape(receipt,"format registration_sha256 journal_sha256 state trials counts chosen split_sha256")
    v.fields(receipt,format="renju-r1-receipt",registration_sha256=proof["registration_sha256"],
             state="complete",split_sha256=m["openings_sha256"])
    total = receipt["trials"]
    require(v.is_sha(receipt["journal_sha256"]) and type(total) is int and 5<=total<=2048,
            "invalid R1 journal or count")
    counts = receipt["counts"]
    shape(counts,"mate early outside eligible")
    require(all(type(n) is int and n>=0 for n in counts.values())
            and sum(counts.values())==total and counts["eligible"]>=5,"R1 count mismatch")
    require(type(receipt["chosen"]) is list and len(receipt["chosen"])==len(m["openings"])==5,
            "R1 requires five pairs")
    prev_trial, prev_k, strata = 0,-1,set()
    for item,entry in zip(receipt["chosen"],m["openings"]):
        shape(item,"trial k depths")
        trial,k,values = item["trial"],item["k"],item["depths"]
        require(type(k) is int and type(trial) is int and prev_trial<trial<=total
                and prev_k<k<500_000 and k-prev_k>=trial-prev_trial,"R1 trial order")
        require(type(values) is list and len(values)==3 and all(type(d) is int for d in values)
                and max(abs(values[0]),abs(values[1]))<=350 and 75<=abs(values[2])<=250,
                "R1 score gate")
        v.fields(entry,id=f"r1-{k:06d}")
        pts = list(map(v.point,entry["moves"]))
        require(len(pts)==LENGTHS[k%6] and tactical(pts),"R1 geometry mismatch")
        prior = set(pts[:1])
        for p in pts[1:]:
            require(NEAR[p]&prior,"disconnected proposal")
            prior.add(p)
        strata.add((len(pts)%2,values[2]>0))
        prev_trial,prev_k = trial,k
    require(prev_trial==total and len(strata)==4,"R1 strata / stopping condition")
    return reg,receipt


def fingerprint(points):
    forms = []
    for a,b,c,d in ((1,0,0,1),(0,-1,1,0),(-1,0,0,-1),(0,1,-1,0),
                    (1,0,0,-1),(-1,0,0,1),(0,1,1,0),(0,-1,-1,0)):
        pts = sorted((a*x+b*y,c*x+d*y,i%2) for i,(x,y) in enumerate(points))
        x0,y0,_ = pts[0]
        for swap in (0,1):
            forms.append([(x-x0,y-y0,c^swap) for x,y,c in pts])
    return v.digest(packed(min(forms)))


def proposals(seed, blocked):
    seen = set()
    for k in range(500_000):
        length = LENGTHS[k%6]
        rnd = shake_256(b"gomoku:renju:R1\x00"+seed+k.to_bytes(4,"big")).digest(4*(length-1))
        points,frontier = [(7,7)],set()
        for j in range(0,len(rnd),4):
            frontier |= NEAR[points[-1]]
            frontier.difference_update(points)
            points.append(sorted(frontier)[int.from_bytes(rnd[j:j+4],"big")%len(frontier)])
        if not tactical(points):
            continue
        h = fingerprint(points)
        if h in seen or any(fingerprint(points[:i]) in blocked for i in range(6,length+1)):
            continue
        moves = [list(p) for p in points]
        state = Position(moves[:1])
        # A forbidden or terminal generated prefix is ineligible, but any
        # adjudicator disagreement is an exception, not a silently skipped trial.
        if any(state.place(raw)["span"]!="legal" for raw in moves[1:]):
            continue
        seen.add(h)
        yield k,h,moves,state
        if len(seen)==2048:
            return


def gate(messages):
    values, mate = {},False
    for line in messages:
        require("pondering" not in line.lower(),"stock pondering")
        if line.startswith("MESSAGE Depth "):
            match = re.match(r"MESSAGE Depth (\d+)-\d+ \| Eval (\S+) \|",line)
            require(match,"malformed depth message")
            depth,token = int(match[1]),match[2]
            require(max(values,default=0)<depth<=13,"duplicate/unexpected depth")
        elif line.startswith("MESSAGE Speed ") and " | Depth " in line:
            final = re.search(r" \| Depth \d+-\d+ \| Eval (\S+) \|",line)
            require(final,"malformed depth summary")
            depth,token = None,final[1]
        else:
            require("Depth " not in line and " | Eval " not in line,"ambiguous depth message")
            continue
        if re.fullmatch(r"[+-]?M(\d+|\*)",token):
            mate = True
            value = token
        else:
            require(re.fullmatch(r"[+-]?\d+",token),"unknown score")
            value = int(token)
        if depth is not None:
            values[depth] = value
    d = [values.get(k) for k in (7,10,13)]
    if mate:
        return "mate",d
    if None in d:
        return "early",d
    if max(abs(d[0]),abs(d[1]))>350 or not 75<=abs(d[2])<=250:
        return "outside",d
    return "eligible",d


def stock_result(row, trial, state):
    shape(row,"t trial about setup decision close")
    v.fields(row,t="result",trial=trial,
             close=dict(t="close",role="baseline",clean=True,exit=0,stderr_sha256=v.EMPTY_DIGEST))
    profile = dict(PROFILE,schema=1,assets=DEV_ASSETS)
    # Only the setup *responses* are logged by the R1 screener.
    v.setup(dict(t="ready",role="baseline",commands=v.commands(profile),
                 about=row["about"],messages=row["setup"]),"baseline",profile)
    require(any(s.startswith("MESSAGE mix9svq nnue: weight loaded in ") for s in row["setup"]),
            "missing model completion")
    decision = row["decision"]
    shape(decision,"xy reply messages start_ns read_ns elapsed_ns about_seen about_sent marker")
    v.check_move(dict(t="move",**decision),{},0,PROFILE["turn_ms"])
    require(state.place(decision["xy"])["accepted"],"stock made a forbidden placement")
    return gate(decision["messages"])


def exclude(raw):
    # v.parse enforces finite numbers, duplicate key rejection and type safety.
    values = v.parse(b'{"items":'+raw+b'}')["items"]
    require(type(values) is list and all(v.is_sha(h) for h in values)
            and sorted(set(values))==values and packed(values)==raw,"invalid exclusion set")
    return set(values)


def audit_screen(folder,m,reg,receipt,opening_raw):
    folder = Path(folder)
    require(folder.is_dir() and not folder.is_symlink(),"bad screen folder")
    proof = m["screen"]
    checked(folder/"protocol.md",reg["protocol_sha256"])
    seed = checked(folder/"seed.bin",reg["seed_sha256"])
    require(len(seed)==32,"wrong seed size")
    require(checked(folder/"registration.json",proof["registration_sha256"])==packed(reg)
            and checked(folder/"receipt.json",proof["receipt_sha256"])==packed(receipt)
            and checked(folder/"openings.json",m["openings_sha256"])==opening_raw,
            "external R1 evidence differs")
    blocked = exclude(checked(folder/"blocked.json",BLOCKED))
    require(len(blocked)==1948,"wrong blocked-prefix inventory")
    blocked |= exclude(checked(folder/"additional.json",reg["additional_sha256"]))
    seq = proposals(seed,blocked)
    journal = checked(folder/"stock.jsonl",receipt["journal_sha256"],128<<20)
    lines = journal.splitlines(keepends=True)
    require(len(lines)==1+2*receipt["trials"] and max(map(len,lines))<1<<20,
            "stock journal length")
    require(lines[0]==packed(dict(t="r1",registration_sha256=proof["registration_sha256"])),
            "wrong screen registration")
    tags = Counter(dict.fromkeys(("early","mate","outside","eligible"),0))
    first,extra = {},None
    for trial in range(1,receipt["trials"]+1):
        require(extra is None or len(first)<4,"late stop")
        k,key,moves,state = next(seq)
        require(lines[2*trial-1]==packed(dict(t="intent",trial=trial,k=k,key=key)),
                "incorrect R1 trial order or proposal")
        row = canonical(lines[2*trial])
        reason,depths = stock_result(row,trial,state)
        tags[reason] += 1
        if reason=="eligible":
            bucket = (len(moves)%2,depths[-1]>0)
            item = (dict(trial=trial,k=k,depths=depths),dict(id=f"r1-{k:06d}",moves=moves))
            if bucket not in first:
                first[bucket] = item
            elif extra is None:
                extra = item
    require(len(first)==4 and extra is not None,"incomplete R1 coverage")
    selected = sorted([*first.values(),extra],key=lambda pair:pair[0]["trial"])
    v.fields(receipt,counts=dict(tags),chosen=[q for q,_ in selected])
    expected = dict(rule="renju",size=15,openings=[o for _,o in selected])
    require(opening_raw==packed(expected),"R1 reconstruction mismatch")
    return True
