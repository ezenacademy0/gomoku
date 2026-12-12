#!/usr/bin/env python3
"""Where did the two games from each sealed opening first part ways? No engine required."""
from argparse import ArgumentParser
import json
import re

from rapfi_scorecard import ROOT, SERIES, series_row
from verify_rapfi import digest, parse, read, require

SCHEDULES = {s.path: s for s in SERIES if s.kind in ("comparison", "pilot")}
MATE = re.compile(r"^MESSAGE Speed [^|]*\| Depth [^|]*\| Eval ([+-])M([0-9]+) \| ")


def game(rows):
    steps = [r for r in rows if r["t"] == "move"]
    e = rows[-1]
    color = rows[0]["candidate_color"]
    winner = None if e["result"] == "draw" else color if e["result"] == "win" else 3 - color
    signal = None
    for r in steps:
        # Only the final "Speed ... Eval ... Node..." report, not an interim depth line.
        reports = [line for line in r["messages"] if line.startswith("MESSAGE Speed ")]
        m = MATE.match(reports[-1]) if reports else None
        if m:
            signal = dict(ply=r["ply"], role=r["role"], predicted_color=r["color"]
                          if m.group(1) == "+" else 3 - r["color"], value=m.group(1)+"M"+m.group(2))
            break
    return dict(game=rows[0]["game"], candidate_color=color, winner=winner,
                result=e["result"], plies=e["plies"], first_mate_signal=signal,
                peak_ns=max(r["elapsed_ns"] for r in steps)), steps


def compare(left, right):
    a, x = game(left)
    b, y = game(right)
    require(left[0]["opening_id"] == right[0]["opening_id"] and
            (a["candidate_color"], b["candidate_color"]) == (1, 2), "not a color swap")
    first = None
    for u, v in zip(x, y):
        require(u["ply"] == v["ply"] and u["color"] == v["color"], "turn mismatch")
        if u["xy"] != v["xy"]:
            first = dict(ply=u["ply"], color=u["color"], **{r["role"]:r["xy"] for r in (u,v)})
            break
    require(first or len(x) == len(y), "only one identical line terminated")
    return dict(opening_id=left[0]["opening_id"], preset_plies=x[0]["ply"] - 1,
                common_played_plies=(first["ply"] - x[0]["ply"]) if first else len(x),
                first_change=first, games=[a,b])


def scan(name, root=ROOT):
    s = SCHEDULES[name]
    require(s.post, "no public summary pin for this series")
    row = series_row(s,root)
    require(row["status"] == "verified" and row["completed"] == 10 and
            row["turn_ms"] == 20000, "expected ten verified games")
    directory = root / "benchmarks" / name
    summary = read(directory / "summary.json")
    require(digest(summary) == s.post, "summary changed during inspection")
    games = []
    for filename, expected in sorted(parse(summary)["files"].items()):
        raw = read(directory / filename, 64 << 20)
        require(digest(raw) == expected, "game changed during inspection")
        games.append([parse(line) for line in raw.split(b"\n")[:-1]])
    return dict(series=name, summary_sha256=s.post, candidate_record=row["candidate_record"],
                color_legend={"1":"black", "2":"white"}, coordinates="x,y zero-based",
                mate_signals_are_proofs=False, divergence_implies_error=False,
                pairs=[compare(a,b) for a,b in zip(games[::2], games[1::2])])


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("series", choices=sorted(SCHEDULES))
    args = cli.parse_args()
    try:
        print(json.dumps(scan(args.series), sort_keys=True, indent=2))
    except (ValueError, OSError, KeyError, TypeError) as e:
        cli.error(str(e))
