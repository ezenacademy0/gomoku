#!/usr/bin/env python3
"""No engines: replay the precommitted seeds, prices, scores, clocks and ownership."""
import argparse
import json
from pathlib import Path
import re

from check_pro import check, coord, digest
from check_swap2_reply import LAB1, STOCK
from check_swap2_reply2 import profile
from grade_swap2_native import ROOT, book
from swap2_reply_policy import DEPTH, decode, judge_target, moves
from swap2_reply2_policy import (CAP, GENERATE, H3, MIX, PER, RESERVE, WHITE, Design, audit,
                                 coords, price_action, result, schedule, side)
from verify_swap2_reply import canonical, exact, handoff, keys, trace


def lines(path):
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    check(raw == "".join(canonical(r)+"\n" for r in rows).encode(), "noncanonical evidence")
    return rows


def seed_row(row, group, i, design):
    keys(row, "t group index h generation")
    exact([row["t"],row["group"],row["index"]], ["input",group,i], "seed order")
    h = design.prefix(group, i)
    if group == MIX[0]:
        depths = []
    elif group == MIX[1] and i >= H3:
        depths = [GENERATE, WHITE, GENERATE]
    else:
        depths = [GENERATE]
    check(len(row["generation"]) == len(depths), "missing stock work")
    for evidence, depth in zip(row["generation"], depths):
        h += trace(evidence, h, depth, normal=True, pos=True)
    exact(row["h"], h, "stock proposal substituted")
    design.include(h)


def load_seeds(path, pool, seed_hash):
    check(digest(path) == seed_hash, "wrong seed digest")
    data = lines(path)
    check(len(data) == 2+2*PER+CAP, "incomplete design")
    exact(data[0], profile(), "wrong stock profile")
    design = Design(pool)
    for row, (g,i) in zip(data[1:-1], schedule()):
        seed_row(row, g, i, design)
    exact(data[-1], dict(t="sealed",primary=2*PER,coverage=CAP,games=0), "not sealed")
    return data[1:-1]


def replay(h, on, evidence):
    trace(on, h, DEPTH)
    def cold(step, position, depth):
        q = evidence[step]
        trace(q, position, depth, normal=True, pos=True)
        return q
    kind, stages = price_action(h, on, cold)
    check(set(stages) == set(evidence), "extraneous or missing confirmations")
    return kind


def decision(row, seed, seen, colors):
    g, i, h = seed["group"], seed["index"], coords(seed["h"])
    exact([row["t"], row["group"], row["index"], row["h"]],
          ["observation",g,i,h], "wrong recipient, order or board")
    fields = "t group index h ref judge kind on owner"
    on = row["on"]
    kind = replay(h, on, row["ref"])
    check(kind == row["kind"], "wrong final action")
    if kind != "offer":
        exact(row["owner"], side(h, on["answer"], None), "wrong actor color")
    if g != "coverage":
        fields += " base off"
        for key in ("base", "off"):
            q = row[key]
            extra = trace(q, h, DEPTH)
            value, best, _ = q["window"][-1]
            check(not q["events"] and extra == (() if value < 0 else (decode(best),)),
                  "native sign mismatch")
            exact(q["window"], on["window"], "direct root not reproduced")
        check(row["base"]["answer"] == row["off"]["answer"], "disabled option changed output")
    if g in MIX and row["base"]["answer"] != on["answer"]:
        keys(row["judge"], "base on")
        for key in ("base","on"):
            target, depth = judge_target(h, row[key]["answer"])
            trace(row["judge"][key], target, depth, normal=True, pos=True)
    else:
        exact(row["judge"], {}, "unplanned grading")
    if kind == "offer" or (g in MIX and (len(h),kind) not in seen):
        fields += " handoff"
        follow = row["handoff"]
        handoff(follow, h, on["answer"])
        owner = side(h, on["answer"], follow["opponent"]["answer"])
        exact(row["owner"], owner, "initial seat is not necessarily final color")
        if kind == "offer" and g != "familiar":
            colors.add(owner["final_color"])
        if g in MIX:
            seen.add((len(h),kind))
    keys(row, fields)


def auxiliary(h, observation, limit, *, wall):
    action = trace(observation, h, None, budget=wall)
    events = observation["events"]
    end = events[-1]
    check(end[:2] == ["SWAP2_REPLY", str(len(h))] and
          end[3] == ("swap","keep","offer")[len(action)], "misreported action")
    previous, last = limit, 0
    phases = []
    for e in events:
        if e[0] == "SWAP2_START":
            elapsed, residual = map(int, e[-2:])
            check(last <= elapsed and residual+elapsed <= limit-RESERVE and
                  40 <= residual < previous, "clock restarted")
            phases.append(e[1])
            previous, last = residual, elapsed
    check(phases == ["lock","balance","confirm"][:len(phases)], "extra or misordered stage")
    if len(h) == 5:
        check(len(phases) <= 1, "second offer attempted")
    if len(action) == 2:
        check(len(phases) == 3 and end[2] == "better", "unconfirmed offer")
    return end[2]


def interrupt(record, first_lock):
    keys(record, "t trial")
    check(record["t"] == "interrupt", "missing interrupt record")
    q = record["trial"]
    if first_lock is None:
        return exact(q, None, "unplanned lock interruption")
    keys(q, "group index on stopped")
    exact([q["group"],q["index"]], [first_lock["group"],first_lock["index"]], "wrong STOP input")
    h = coords(first_lock["h"])
    root = first_lock["on"]["window"]
    exact(q["on"]["window"], root, "STOP did not reach original root")
    reason = auxiliary(h, q["on"], 20000, wall=1500)
    check(q["on"]["events"][1][:2] == ["SWAP2_START", "lock"], "missing lock signal")
    check(q["stopped"] is (reason == "stopped"), "late STOP mislabeled")
    if reason == "stopped":
        v, best, _ = root[-1]
        check(moves(h, q["on"]["answer"]) == (() if v < 0 else (decode(best),)),
              "stopped speculative move committed")
    else:
        replay(h, q["on"], first_lock["ref"])


def edge(row, first, fifth, pool):
    keys(row, "t unranked rejected timed stopped tagged untagged after_stop")
    check(row["t"] == "edge" and tuple(map(coord,row["unranked"].split())) in pool,
          "original book missing")
    check(len(row["rejected"]) == 6 and all(s.startswith("ERROR Swap2") for s in row["rejected"]),
          "malformed board or wrong rule accepted")
    h = coords(first["h"])
    for key in ("tagged","untagged","after_stop"):
        replay(h, row[key], first["ref"])
        for f in ("window","answer"):
            exact(row[key][f], first["on"][f], "tag conversion or STOP drift")
    check(len(row["timed"]) == 2, "timed probe missing")
    for pos, q in zip((h, coords(fifth["h"])), row["timed"]):
        auxiliary(pos, q, 350, wall=500)
    check(auxiliary(h, row["stopped"], 5000, wall=1500) == "stopped", "primary STOP missing")


def verify(path, pool, seeds, seed_hash, candidate_hash):
    check(re.fullmatch("[0-9a-f]{64}", candidate_hash) and candidate_hash not in (STOCK,LAB1),
          "no independent candidate pin")
    rows = lines(path)
    exact(rows[0], profile(candidate_hash, seed_hash), "protocol profile")
    n = 2*PER
    primary, anchors, supplemental = rows[1:n+1], rows[n+1:n+10], rows[n+10:-3]
    check(len(primary) == n and len(anchors) == 9 and len(supplemental) <= CAP, "incomplete screen")
    familiar = [dict(group="familiar", index=i, h=h) for i,h in enumerate(pool)]
    seen, colors = set(), set()
    first_lock = None
    for row, seed in zip(primary+anchors+supplemental, seeds[:n]+familiar+seeds[n:]):
        if seed["group"] == "coverage":
            check(len(colors) < 2, "continued after witnessing both final colors")
        decision(row, seed, seen, colors)
        if first_lock is None and audit(row["on"]["window"]):
            first_lock = row
    check(len(colors) == 2 or len(supplemental) == CAP, "truncated supplemental stream")
    interrupt(rows[-3], first_lock)
    edge(rows[-2], primary[0], primary[H3], pool)
    final = result(primary, anchors, supplemental, colors)
    exact(rows[-1], final, "misstated score or qualification")
    return dict(sha256=digest(path), **final)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=ROOT/"Rapfi/search/opening.cpp")
    p.add_argument("--seeds", type=Path, required=True)
    p.add_argument("--seed-sha256", required=True)
    p.add_argument("--candidate-sha256")
    p.add_argument("--receipt", type=Path)
    a = p.parse_args()
    pool = book(a.source)
    seeds = load_seeds(a.seeds, pool, a.seed_sha256)
    if a.receipt:
        check(a.candidate_sha256 is not None, "missing candidate pin")
        print(canonical(verify(a.receipt, pool, seeds, a.seed_sha256, a.candidate_sha256)))
    else:
        print(canonical(dict(sha256=a.seed_sha256, inputs=len(seeds), games=0)))
