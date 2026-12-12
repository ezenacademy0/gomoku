"""Stand-alone receipt parser for timed native choices, independent of the engine and runner."""
import re

from verify_rapfi import require

CELL = re.compile(r"(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])")
DETAIL = "PV NUMPV DEPTH SELDEPTH NODES TOTALNODES TOTALTIME SPEED EVAL WINRATE BESTLINE PV".split()
STAGES = {
    "lock": "SWAP2_LOCK",
    "balance": "SWAP2_BALANCE",
    "confirm": "SWAP2_EXTRA",
}


def point(text):
    require(type(text) is str and CELL.fullmatch(text), "invalid position")
    return tuple(map(int,text.split(",")))


def number(p):
    return p[0]+15*p[1]


def decode(value):
    require(type(value) is int and 0 <= value < 225, "invalid event cell")
    return value%15, value//15


def score(x):
    if re.fullmatch(r"[+-]M(?:[0-9]+|\*)",x):
        d = 500 if x[2:] == "*" else int(x[2:])
        require(d <= 500, "mate distance")
        return (30000-d) * (1 if x[0] == "+" else -1)
    require(re.fullmatch(r"-?[0-9]+",x) and abs(int(x)) < 29500, "unusable root score")
    return int(x)


def principal(info, h):
    """Only the direct search has detail enabled; nested searches have separate markers."""
    require(type(info) is list and len(info) <= 4096 and len(info)%12 == 0, "truncated INFO frame")
    frames = {}
    for p in range(0,len(info),12):
        raw = info[p:p+12]
        require(all(type(s) is str and len(s)<4096 and "\r" not in s and "\n" not in s
                    and s.startswith("INFO "+k+" ") for s,k in zip(raw,DETAIL)), "INFO tag")
        row = [s.split(" ",2)[2] for s in raw]
        require(row[0:2] == ["0","1"] and row[11]=="DONE", "unexpected MultiPV")
        require(all(re.fullmatch(r"[0-9]+",s) for s in row[2:8]), "invalid counters")
        d = int(row[2])
        require(d == len(frames)+2, "nonconsecutive iteration")
        require(0 <= float(row[9]) <= 1, "bad win-rate telemetry")
        pv = [point(s) for s in row[10].split(" ")]
        require(len(set(h+pv[:2])) == len(h)+len(pv[:2]), "occupied PV")
        frames[d] = [score(row[8]),number(pv[0]),number(pv[1]) if len(pv)>1 else -1]
    return frames


def window(event, name, occupied):
    require(len(event)==14 and event[0]==name, "unexpected root record")
    depth, *flat = map(int,event[1:])
    require(0 <= depth <= 256 and depth != 1, "invalid depth")
    sampled = [flat[i:i+3] for i in range(0,12,3)]
    pad = max(0,4-max(0,depth-1))
    for i,(v,m,n) in enumerate(sampled):
        if i < pad:
            require([v,m,n]==[0,-1,-1], "stale incomplete iteration")
            continue
        require(abs(v)<=30000 and m not in occupied, "invalid value or occupied best")
        decode(m)
        if n != -1:
            require(n not in occupied and n != m, "invalid continuation")
            decode(n)
    return depth,sampled


def ordinary(samples):
    return all(abs(v)<29500 for v,_,_ in samples)


def price(v, response):
    w = v[-1][1]
    pairs = []
    for (a,m,_),(b,_,_) in zip(v,response):
        # Direct White commits W*. Black must allow the opponent to select
        # either White move. Opposite signs refer to the new side to move.
        k = -b
        pairs.append((min(a,k) if m == w else k,-max(a,k)))
    low_w,low_b = map(min,zip(*pairs))
    original_black = v[-1][0]<0
    alternative = 0 if original_black else 1
    votes = sum(pair[alternative] > pair[1-alternative] for pair in pairs)
    floors = low_w,low_b
    flip = votes>=3 and floors[alternative] > floors[1-alternative]
    return low_w,low_b,int(original_black != flip)


def response(row, h):
    """Reconstruct the path, including a possibly incomplete last iteration under time control."""
    info = principal(row["info"], h)
    events = [s.split()[1:] for s in row["messages"] if s.startswith("MESSAGE SWAP2_")]
    text = row["reply"]
    action = "swap" if text=="SWAP" else "offer" if " " in text else "keep"
    result = dict(role=row["role"], before=len(h), reply=text, elapsed_ns=row["elapsed_ns"],
                  status="book" if not h else "stock", stages=[], last_info_depth=max(info,default=0))
    if not h or row["role"]=="baseline":
        require(not events and (bool(info) == bool(h)), "unexpected or missing native search")
        require(not h or action != "offer", "stock does not initiate a second pair")
        return result
    require(events and 1<=len(events)<=9, "missing or excessive candidate events")
    terminal = events.pop()
    require(len(terminal)==4 and terminal[:2]==["SWAP2_REPLY",str(len(h))]
            and terminal[-1]==action, "incorrect terminal action")
    why = result["status"] = terminal[2]
    require(why in ("native","locked","better","decline","clock","incomplete"),
            "unsupported or stopped response")
    if not events:
        require(not info and why=="clock" and text=="SWAP", "wrong pre-root fallback")
        return result
    occupied = set(map(number,h))
    d, root = window(events.pop(0),"SWAP2_DIRECT",occupied)
    last = result["last_info_depth"]
    require(d==last or d==last-1 or (d==0 and last==2), "wrong completed depth")
    for depth in range(max(2,d-3),d+1):
        require(info[depth] == root[depth-d+3], "direct trace and PV disagree")
    result["completed_depth"] = d
    if not events:
        # A partial final root can alter the returning worker's move. There is
        # no permission to infer an override from a previous completed sign.
        require(why in ("native","clock") and action!="offer", "unconfirmed intervention")
        return result

    signs = [r[0] for r in root]
    require(d>=6 and ordinary(root) and
            (min(signs)<0<max(signs) or len({r[1] for r in root})>1), "unwarranted audit")
    require(row["marker"]=="MESSAGE Transposition table full: 0.0%", "uncleared probe")
    w = root[-1][1]
    white = "%d,%d"%decode(w)
    native = "SWAP" if root[-1][0]<0 else white
    result["pre_audit_choice"] = native
    last_ms, remaining = 0,350

    def stage(key, target, black=-1):
        nonlocal last_ms,remaining
        require(len(events)>=2, "truncated search stage")
        marker = events.pop(0)
        require(len(marker)==7 and marker[:5]==["SWAP2_START",key,str(target),str(w),str(black)],
                "different nested root or budget")
        spent,left = map(int,marker[5:])
        require(last_ms <= spent <= row["elapsed_ns"]//1_000_000 + 2
                and left>=40 and left==min(335-spent,remaining-1), "nested search on a new clock")
        last_ms,remaining = spent,left
        points = occupied | {w}
        if black>=0:
            points.add(black)
        actual,trace = window(events.pop(0),STAGES[key],points)
        require(actual<=target, "searched past stage target")
        result["stages"].append(dict(stage=key,target=target,completed=actual,
                                     spent_ms=spent,budget_ms=left))
        return trace if actual==target and ordinary(trace) else None

    def stop():
        require(not events and why in ("incomplete","clock") and text==native,
                "incomplete decision changed native answer")
        return result

    locked = stage("lock", d-1)
    if not events:
        return stop()
    require(locked is not None, "continued after incomplete lock")
    low_w,low_b,take_black = price(root,locked)
    require(events.pop(0)==["SWAP2_FLOORS",str(low_w),str(low_b),str(take_black)], "wrong payoffs")
    allow = len(h)==3 and d>=7 and max(low_w,low_b)<0
    direct = "SWAP" if take_black else white
    if not events:
        if why=="clock":
            return stop()
        require(not allow and why=="locked" and text==direct, "wrong direct choice")
    else:
        require(allow, "balance search on safe or final position")
        proposal = stage("balance",max(5,d//2))
        if not events:
            return stop()
        require(proposal is not None, "using incomplete generator")
        b = proposal[-1][1]
        confirmation = stage("confirm",d-2,b)
        if why in ("incomplete","clock"):
            return stop()
        require(confirmation is not None and not events, "missing or excessive confirmation")
        floor = -max(abs(t[0]) for t in confirmation)
        if floor > max(low_w,low_b):
            require(why=="better" and text==white+" "+"%d,%d"%decode(b), "wrong pair offer")
        else:
            require(why=="decline" and text==direct, "bad offer rejected incorrectly")
    result["changed_from_direct"] = text!=native
    return result
