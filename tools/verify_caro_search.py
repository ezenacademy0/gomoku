#!/usr/bin/env python3
"""Caro search oracle. Enumerate ALL late-game replies, without move pruning."""
from functools import lru_cache
import json
from pathlib import Path

import verify_caro_proof as v

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT/"openings/caro-search.json"
CELL = [[i%15,i//15] for i in range(225)]
RULE = "caro-exact5-enemy-caps"


def turn(p,k):
    x,y = p
    if k >= 4:
        y = 14-y
    for _ in range(k%4):
        x,y = 14-y,x
    return [x,y]


def ending(row, dark):
    # Deterministic background, not selected from generated games. Fix the
    # horizontal four and the vertical edge threat at one possible defense.
    col = row["column"]
    holes = {(8,4),(9,4),(col,0),(col,5),(col,6),(14,14)}
    a = {(x,y) for x,y in CELL if (x+2*y)%4 < 2}
    a.update((x,4) for x in range(4,8))
    a.update((col,y) for y in range(1,4))
    a.difference_update(map(tuple,row["white_flips"]))
    a.difference_update(holes)
    b = set(map(tuple,CELL))-holes-a
    if dark:
        # Reverse the colors, adding a remote Black filler to restore parity.
        a,b = b|{(14,14)},a
    v.check(len(a) == len(b) + int(not dark), "bad ending parity")
    a,b = sorted(a), sorted(b)
    seq = [list(p) for z in zip(a,b) for p in z]
    if not dark:
        seq.append(list(a[-1]))
    v.position(seq)
    return seq


def fixtures(path=DEFAULT, transforms=False):
    spec = json.loads(path.read_text())
    v.check(spec["rule"] == RULE and spec["size"] == 15 and
            spec["kind"] == "constructed-defense", "wrong variant")
    result = {}
    for row in spec["endings"]:
        for dark in (False,True):
            history = ending(row,dark)
            for k in range(8 if transforms else 1):
                name = row["id"] + ("-black" if dark else "-white") + f"-{k}"
                result[name] = dict(moves=[turn(p,k) for p in history],
                                    draw=turn(row["draw"],k),loses=turn(row["loses"],k))
    for row in spec["openings"]:
        for k in range(8 if transforms and "loses" in row else 1):
            for dark in ((True,False) if transforms and "loses" in row else (True,)):
                history = ([] if dark else [[0,14]]) + row["moves"]
                value = dict(moves=[turn(p,k) for p in history])
                if "loses" not in row:
                    value["quiet"] = True
                if "loses" in row:
                    value.update(loses=turn(row["loses"],k),plies=row["plies"])
                name = row["id"] + ("-black" if dark else "-white") + f"-{k}"
                result[name] = value
    return result


@lru_cache(maxsize=65536)
def exact(a,b):
    if (a|b) == v.ALL:
        return 0
    wins = v.winning(a,b)
    return max(1 if p & wins else -exact(b,a|p) for p in v.bits(v.ALL & ~(a|b)))


def outcomes(moves):
    v.check(219 <= len(moves) < 225, "full minimax only for 1..6 empty cells")
    a,b = v.position(moves)
    wins = v.winning(a,b)
    return {v.INDEX[p]:1 if p & wins else -exact(b,a|p)
            for p in v.bits(v.ALL & ~(a|b))}


def forcing(a,b,left):
    """All attacks and defenses; selective only in requiring a fresh check."""
    if v.winning(a,b):
        return True
    if left < 3:
        return False
    free = v.ALL & ~(a|b)
    for p in v.bits(free):
        us = a|p
        if not v.winning(us,b) or v.winning(b,us):
            continue
        replies = free^p
        if replies and all(v.winning(us,b|q) or (left>=5 and forcing(us,b|q,left-2))
                           for q in v.bits(replies)):
            return True
    return False


def verify_fixture(row):
    h = row["moves"]
    if "draw" in row:
        table = outcomes(h)
        good,bad = v.as_id(row["draw"]),v.as_id(row["loses"])
        v.check(table[good] == 0 and table[bad] == -1 and
                all(w == -1 for p,w in table.items() if p != good), "not a unique draw")
        return table
    if "loses" in row:
        a,b = v.position(h+[row["loses"]])
        v.check(forcing(a,b,row["plies"]) and not forcing(a,b,row["plies"]-2),
                "wrong losing alternative")
    return {}


def verify(row, answer, *, cap=2048, require_complete=False):
    h = row["moves"]
    a,b = v.position(h)
    empty = v.ALL & ~(a|b)
    point,seed,guard = (answer[k] for k in ("point","seed","guard"))
    for p in (point,seed,guard):
        v.check(v.bit(p) & empty, "illegal point")
    for k,limit in (("nodes",cap),("work",160),("depth",6),("plies",9)):
        v.check(type(answer[k]) is int and 0 <= answer[k] <= limit, "invalid "+k)
    mode = answer["mode"]
    v.check(mode in ("guard","screen","partial","selective","exact"), "bad mode")
    v.check(answer["stop"] in ("clock","nodes","ok"), "bad stop")
    if answer["stop"] == "nodes":
        v.check(answer["nodes"] == cap, "spurious cutoff")
    v.check(answer["guard_status"] in ("open","limit","proved"), "bad guard status")
    wins, threats = v.winning(a,b), v.winning(b,a)
    parries = {v.INDEX[x] for x in v.bits(empty) if not v.winning(b,a|x)} if threats else None
    if wins:
        v.check(v.bit(point) & wins and answer["plies"] == 1, "missed terminal")
    elif parries:
        v.check(point in parries and guard in parries, "skipped a possible defense")
    if answer["proof"] is not None:
        stats = v.verify(h, answer["proof"])
        v.check(stats["point"] == point == guard and stats["plies"] == answer["plies"]
                and mode == "guard" and answer["guard_status"] == "proved", "lost v2 proof")
    else:
        v.check(not answer["plies"] and answer["guard_status"] != "proved", "missing proof")
        v.check(not wins, "missing immediate proof")
    if answer["proof"] is None:
        expected = "proposal" if not threats else ("parry" if parries else "no-parry")
        v.check(answer["reason"] == expected and guard == seed, "changed guard")
    else:
        reason = {1:"win-now",3:"forced-win-in-three"}.get(answer["plies"],"forced-vcf")
        v.check(answer["reason"] == reason, "changed proof kind")
    if answer["guard_status"] == "limit":
        v.check(answer["work"] == 160, "spurious guard limit")
    if mode == "partial":
        v.check(answer["stop"] == "clock" and answer["depth"] == 0, "bad partial result")
    v.check(type(answer["screen"]) is list and len(answer["screen"]) <= 12, "width")
    seen, lost = set(), set()
    for p, work, status, proof in answer["screen"]:
        v.check(v.bit(p) & empty and p not in seen, "illegal screen")
        v.check(type(work) is int and 0 <= work <= 24 and status in ("open","limit","proved"),
                "bad screen status")
        v.check((status == "proved") == (proof is not None), "missing counterproof")
        if parries:
            v.check(p in parries, "illegal parry candidate")
        seen.add(p)
        if proof is not None:
            v.verify(h+[CELL[p]],proof,max_plies=5)
            lost.add(p)
    if mode == "guard":
        v.check(point == guard and not seen and not answer["nodes"] and not answer["depth"]
                and (answer["plies"] or (threats and not parries)), "bad guard bypass")
    if mode in ("screen","selective","exact") and len(h) < 224:
        v.check(point in seen and len(seen) == (len(parries) if parries else min(12,225-len(h))),
                "incomplete screening")
    if seen - lost:
        v.check(point not in lost, "ignored proved loss")
    if mode == "exact":
        table = outcomes(h)
        v.check(answer["depth"] == 225-len(h) and type(answer["wdl"]) is int
                and table[point] == max(table.values()) == answer["wdl"], "wrong exact outcome")
        v.check(all(table[p] == -1 for p in lost), "spurious losing proof")
    else:
        v.check(answer["wdl"] is None, "selective result labeled exact")
    if mode == "selective":
        v.check(2 <= answer["depth"] <= 3 and answer["nodes"] > 0, "no completed iteration")
    if require_complete:
        if "draw" in row:
            v.check(mode == "exact" and point == v.as_id(row["draw"]) and answer["wdl"] == 0,
                    "did not find sole drawing cell")
        elif "loses" in row:
            v.check(mode == "selective" and not forcing(*v.position(h+[CELL[point]]),5),
                    "still permits a forcing loss")
        elif row.get("quiet"):
            v.check(mode == "selective", "did not search quiet board")
    if row.get("quiet") and mode == "selective":
        replay_selective(a,b,answer)
    return len(lost)


SPANS = tuple((sum(p << (i*d) for i in range(5)), ((p>>d)|(p<<(5*d))) & v.ALL)
              for d in v.AXES for p in v.bits(v.STARTS[d]))


def evaluate(a,b):
    """Independent bitplane implementation of the C++ window weights."""
    free = v.ALL & ~(a|b)
    scores = {p:100 - (v.INDEX[p]%15-7)**2 - (v.INDEX[p]//15-7)**2 for p in v.bits(free)}
    value = 0
    for five,ends in SPANS:
        if bool(five&a) == bool(five&b):
            continue
        ours = bool(five&a)
        self, other = (a,b) if ours else (b,a)
        n = (five&self).bit_count()
        caps = (ends&other).bit_count()
        if n==5 or ends&self or caps==2:
            continue
        weight = (0,2,22,180,1800)[n] * (2-caps)
        value += weight if ours else -weight
        for p in v.bits(five&free):
            scores[p] += weight * (9 if ours else 10)
        if not ours and caps:
            for p in v.bits(ends&free):
                scores[p] += weight * 6
    return value,scores


def available(a,b):
    free = v.ALL & ~(a|b)
    if not v.winning(b,a):
        return free
    return sum(p for p in v.bits(free) if not v.winning(b,a|p))


def replay_selective(a,b,answer):
    """Re-evaluate the complete width-limited tree, no alpha-beta cutoffs."""
    def score(a,b,left,ply):
        if v.winning(a,b):
            return 10000000-ply-1
        if (v.ALL & ~(a|b)).bit_count() == 1:
            return 0
        legal = available(a,b)
        if not legal:
            return -10000000+ply+2
        value, order = evaluate(a,b)
        if not left:
            return value
        best = sorted(v.bits(legal), key=order.get, reverse=True)[:6]
        return max(-score(b,a|p,left-1,ply+1) for p in best)

    order = evaluate(a,b)[1]
    expected = sorted(v.bits(available(a,b)),key=order.get,reverse=True)[:12]
    v.check([v.INDEX[p] for p in expected] == [item[0] for item in answer["screen"]],
            "root ordering")
    kept = [v.bit(item[0]) for item in answer["screen"] if item[3] is None] or expected
    chosen = max(kept,key=lambda p: -score(b,a|p,answer["depth"]-1,1))
    v.check(v.INDEX[chosen] == answer["point"], "selective minimax mismatch")


def random_endings():
    """Fixed material swaps; retry only illegal histories, never based on outcome."""
    import random
    rng = random.Random(155109)
    for n in range(20):
        empty = n%5 + 1
        for attempt in range(10):
            sides = [[p for p in CELL if int((p[0]+2*p[1])%4 >= 2) == i] for i in (0,1)]
            for group in sides:
                rng.shuffle(group)
            k = 2+n%6 if attempt < 9 else 0
            a,b = sides
            a[:k], b[:k] = b[:k],a[:k]
            h = [p for pair in zip(a,b) for p in pair][:(225-empty)]
            try:
                v.position(h)
            except ValueError:
                continue
            yield {"moves":h,"oracle":True}
            break
        else:
            raise ValueError("failed to construct legal ending")
