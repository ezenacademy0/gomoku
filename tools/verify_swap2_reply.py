#!/usr/bin/env python3
"""Offline replay of a Swap2 Reply v1 JSONL. No engines, no game claims.

Checks the logged telemetry and its consequences; it cannot authenticate the
origin of the bytes. Compare a separately advertised SHA-256 of the receipt.
"""
import argparse
import json
from pathlib import Path
import re

from check_pro import check, coord, digest
from check_swap2_reply import LAB1, STOCK, profile
from grade_swap2_native import ROOT, book
from swap2_reply_policy import (COUNT, DEPTH, EXTRA_CAP, compare, decode, fixtures,
                                judge_target, moves, validate, validate_action)


def canonical(row):
    return json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False)


def exact(actual, expected, why):
    check(canonical(actual) == canonical(expected), why)


def keys(row, required):
    check(set(row) == set(required.split()), "unexpected/missing field")


def trace(row, h, depth, *, budget=20000, normal=False, pos=False):
    keys(row, "answer window depth ns events empty_tt" + (" pos" if pos else ""))
    check(type(row["ns"]) is int and 0 < row["ns"] < budget*1_000_000, "expired clock")
    check(type(row["empty_tt"]) is bool and type(row["events"]) is list, "trace type")
    d = row["depth"]
    check(type(d) is int and 2 <= d <= 99 and (depth is None or d == depth),
          "wrong recorded depth")
    check(len(row["window"]) == min(4, d-1), "incomplete recorded PV")
    for v, m, n in row["window"]:
        check(type(v) is int and abs(v) <= 30000 and type(n) is int, "wrong value type")
        check(decode(m) not in h and (n == -1 or decode(n) not in h + (decode(m),)),
              "bad PV cells")
    if pos:
        exact(row["pos"], h, "wrong root history")
    played = moves(h, row["answer"])
    if normal:
        check(not row["events"] and played == (decode(row["window"][-1][1]),),
              "not an ordinary move")
    return played


def handoff(log, h, answer):
    keys(log, "opponent command retained cold depth checked_against_fresh_board")
    check(log["depth"] == 6 and log["checked_against_fresh_board"] is True, "handoff profile")
    extra = moves(h, answer)
    before = h + extra
    offered = len(extra) == 2
    other = log["opponent"]
    reply = trace(other, before, 6, normal=not offered, pos=not offered)
    if offered:
        last = other["window"][-1]
        check(not other["events"] and reply == (() if last[0] < 0 else (decode(last[1]),)),
              "incorrect five-stone color chooser")
    cmd = "TURN %d,%d" % reply[0] if reply else "YXNBEST 1"
    check(log["command"] == cmd, "wrong ownership after negotiation")
    trace(log["retained"], before+reply, 6, normal=True)
    trace(log["cold"], before+reply, 6, normal=True, pos=True)
    for field in ("answer", "window"):
        exact(log["retained"][field], log["cold"][field], "cold handoff mismatch")


def row_check(row, h, i, seen, *, coverage=False):
    phase = "coverage" if coverage else "paired"
    required = "t index h on kind confirm" + ("" if coverage else " base off judge")
    exact([row["t"], row["index"], row["h"]], [phase, i, h], "wrong fixture stream")
    trace(row["on"], h, DEPTH)
    if row["confirm"] is not None:
        q = row["confirm"]
        trace(q, tuple(map(tuple, q["pos"])), DEPTH-2, normal=True, pos=True)
    if coverage:
        kind = validate_action(h, row["on"], row["confirm"])
    else:
        for role in ("base", "off"):
            trace(row[role], h, DEPTH)
        kind = validate(h, row["base"], row["off"], row["on"], row["confirm"])
        if row["base"]["answer"] == row["on"]["answer"]:
            exact(row["judge"], {}, "unchanged action must have zero delta")
        else:
            keys(row["judge"], "base on")
            for role in ("base", "on"):
                pos, depth = judge_target(h, row[role]["answer"])
                trace(row["judge"][role], pos, depth, normal=True, pos=True)
    check(kind == row["kind"], "wrong action label")
    if (kind not in seen and (not coverage or kind == "offer")) or (not coverage and i == 48):
        handoff(row["handoff"], h, row["on"]["answer"])
        required += " handoff"
        seen.add(kind)
    keys(row, required)


def edges(log, pool, sample, first):
    keys(log, "t unranked rejected timed stopped tagged untagged after_stop")
    check(log["t"] == "edge" and tuple(map(coord, log["unranked"].split())) in pool,
          "unrecognized opening book")
    for key in ("tagged", "untagged", "after_stop"):
        trace(log[key], sample[0], DEPTH)
        validate_action(sample[0], log[key], first["confirm"])
        check(log[key]["answer"] == first["on"]["answer"]
              and log[key]["window"] == first["on"]["window"], "transport regression")
    check(len(log["rejected"]) == 6
          and all(s.startswith("ERROR Swap2") for s in log["rejected"]), "rejection not witnessed")
    check(len(log["timed"]) == 2, "missing timed smoke")
    for h, q in zip((sample[0], sample[48]), log["timed"]):
        played = trace(q, h, None, budget=500)
        events = q["events"]
        check(events[-1][:2] == ["SWAP2_REPLY", str(len(h))]
              and events[-1][3] == ("swap", "keep", "offer")[len(played)], "timed action")
        if len(played) == 2:
            check(events[-1][2] == "better", "unqualified timed offer")
        for e in events:
            if e[0] == "SWAP2_PROBE":
                check(0 < int(e[-1]) < 350, "timed probe got extra time")
    q = log["stopped"]
    placed = trace(q, sample[0], None, budget=1500)
    check(len(placed) <= 1 and q["events"][-1] ==
          ["SWAP2_REPLY", "3", "stopped", ("swap", "keep")[len(placed)]], "STOP regression")


def verify(path, source, candidate_hash):
    check(re.fullmatch("[0-9a-f]{64}", candidate_hash) and candidate_hash not in (STOCK, LAB1),
          "invalid external candidate pin")
    pool, seen = book(source), set()
    sample = fixtures(pool)
    raw = path.read_bytes()
    lines = [json.loads(line) for line in raw.splitlines()]
    check(COUNT+3 <= len(lines) <= COUNT+3+EXTRA_CAP, "invalid number of records")
    check(raw == "".join(canonical(row)+"\n" for row in lines).encode(), "noncanonical JSONL")
    exact(lines[0], profile(candidate_hash), "engine, asset or protocol mismatch")
    rows = lines[1:COUNT+1]
    for i, h in enumerate(sample):
        row_check(rows[i], h, i, seen)
    extras = lines[COUNT+1:-2]
    stream = fixtures(pool, coverage=True)
    for i, row in enumerate(extras):
        check("offer" not in seen, "coverage must stop at first real offer")
        row_check(row, stream[i], i, seen, coverage=True)
    check("offer" in seen or len(extras) == EXTRA_CAP, "incomplete coverage stream")
    edges(lines[-2], pool, sample, rows[0])
    result = dict(t="result", kinds=sorted(seen), games=0, qualification=False, **compare(rows))
    exact(lines[-1], result, "overstated or incomplete result")
    return dict(sha256=digest(path), paired=COUNT, coverage=len(extras),
                probes=sum(row["confirm"] is not None for row in rows), **result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("receipt", type=Path)
    p.add_argument("--source", type=Path, default=ROOT/"Rapfi/search/opening.cpp")
    p.add_argument("--candidate-sha256", required=True)
    args = p.parse_args()
    print(canonical(verify(args.receipt, args.source, args.candidate_sha256)))
