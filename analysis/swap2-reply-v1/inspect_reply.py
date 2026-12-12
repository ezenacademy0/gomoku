#!/usr/bin/env python3
"""Independent, engine-free tally of the fixed rows from a verified reply receipt."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import median


def check(cond):
    if not cond:
        raise ValueError("unexpected Swap2 telemetry")


def placed(answer):
    return [] if answer == "SWAP" else [list(map(int, x.split(","))) for x in answer.split()]


def utility(row, who, depth):
    judge = row["judge"][who]
    add = placed(row[who]["answer"])
    check(judge["pos"] == row["h"] + add and judge["depth"] + len(add) == 14)
    v = judge["window"][depth - 15][0]
    check(isinstance(v, int) and abs(v) <= 30000)
    return -abs(v) if len(add) == 2 else -v


def geometry(h):
    def image(x,y,t):
        if t & 4:
            x, y = y, x
        if t & 2:
            x = 14-x
        if t & 1:
            y = 14-y
        return (x,y)
    return min((image(*h[1],t), *sorted((image(*h[0],t), image(*h[2],t)))) for t in range(8))


def tally(path, opening):
    import re
    data = path.read_bytes()
    records = [json.loads(line) for line in data.splitlines()]
    pool = [list(map(lambda m: list(map(int, m)), re.findall(r"Pos\((\d+), (\d+)\)", line)))
            for line in opening.read_text().splitlines() if line.strip().startswith("{Pos(")
            and line.count("Pos(") == 3]
    check(len(pool) == 9)
    sample = [x for x in records if x["t"] == "paired"]
    coverage = [x for x in records if x["t"] == "coverage"]
    edge = records[-2]
    check(edge["t"] == "edge" and placed(edge["unranked"]) in pool)
    check([r["index"] for r in sample] == list(range(64)))
    check([len(r["h"]) for r in sample] == [3]*48+[5]*16)
    check(len(set(map(geometry, pool+[r["h"] for r in sample+coverage]))) == 9+64+len(coverage))
    progress = Counter()
    timing = {}
    changes = []
    grades = {13: [], 14: []}
    for r in sample:
        root = "H3" if len(r["h"]) == 3 else "H5"
        before = "black" if r["base"]["answer"] == "SWAP" else "white"
        after = ["black", "white", "pair"][len(placed(r["on"]["answer"]))]
        check(r["base"]["window"] == r["off"]["window"] == r["on"]["window"])
        check(r["base"]["answer"] == r["off"]["answer"])
        check(r["base"]["depth"] == r["off"]["depth"] == r["on"]["depth"] == 10)
        progress[root + ":" + before + "->" + after] += 1
        values = [s[0] for s in r["base"]["window"]]
        low, high = min(values), max(values)
        q = r["confirm"]
        if q:
            check(root == "H3" and low < 0 < high and q["depth"] == 8 and r["on"]["empty_tt"])
            direct = max(low, -high)
            pair = -max(abs(s[0]) for s in q["window"])
            check((after == "pair") == (pair > direct))
        if before != after:
            detail = dict(index=r["index"], length=len(r["h"]), before=before, after=after)
            for depth in grades:
                delta = utility(r, "on", depth) - utility(r, "base", depth)
                detail[f"delta{depth}"] = delta
                grades[depth].append(delta)
            changes.append(detail)
        else:
            check(r["base"]["answer"] == r["on"]["answer"] and not r["judge"])
    summary = {}
    for d, deltas in grades.items():
        win = sum(v>0 for v in deltas)
        loss = sum(v<0 for v in deltas)
        summary[str(d)] = dict(better=win, worse=loss, equal=64-win-loss, net=sum(deltas),
                               mean_delta=sum(deltas)/64)
    check(records[-1]["by_depth"] == summary)
    for role in ("base", "off", "on"):
        ms = sorted(r[role]["ns"]/1_000_000 for r in sample)
        timing[role] = dict(median_ms=round(median(ms), 3), max_ms=round(max(ms), 3))
    handoffs = []
    for r in sample+coverage:
        if "handoff" not in r:
            continue
        other = r["handoff"]["opponent"]["answer"]
        extra = placed(r["on"]["answer"])
        if len(extra)==2:
            color = "white" if other == "SWAP" else "black"
        else:
            color = "white" if extra else "black"
        handoffs.append(dict(stream=r["t"], index=r["index"], initial_stones=len(r["h"]),
                             actor="second_seat" if len(r["h"])==3 else "first_seat",
                             action=r["kind"], opponent_answer=other, final_color=color,
                             continued_from_retained_board=r["handoff"]["command"]))
    check(records[-1]["games"] == 0 and records[-1]["qualification"] is False)
    screen = len(changes)>=4 and summary["14"]["better"]>summary["14"]["worse"] \
        and summary["14"]["net"]>0 and summary["13"]["net"]>=0
    check(records[-1]["positive_screen"] is screen)
    return dict(receipt_sha256=hashlib.sha256(data).hexdigest(), games=0, qualification=False,
                paired=64, paired_book_prefixes=0, coverage=len(coverage),
                native_book_draws_checked_separately=1,
                paired_probe_count=sum(bool(r["confirm"]) for r in sample),
                coverage_probe_count=sum(bool(r["confirm"]) for r in coverage),
                action_counts=dict(progress), changes=changes, grades=summary, positive_screen=screen,
                elapsed_diagnostic_only=timing, handoffs=handoffs,
                smoke_ms=[round(r["ns"]/1e6, 3) for r in edge["timed"]],
                stop_ms=round(edge["stopped"]["ns"]/1e6, 3))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("receipt", type=Path)
    ap.add_argument("opening", type=Path)
    args = ap.parse_args()
    print(json.dumps(tally(args.receipt, args.opening), indent=2, sort_keys=True))
