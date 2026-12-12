#!/usr/bin/env python3
"""Five-ply integration probe; stock B3 uses an external root mask, not native Pro."""
import argparse
import json
from pathlib import Path
from time import monotonic

from check_pro import CENTER, MODES, STANDARD_WEIGHT, Probe, check, coord, digest, distance, position

DEPTH = 6


def masked_request(mode, moves):
    """Full legal root domain. No filtering of decisions after the engine replies."""
    radius = MODES[mode] - 1
    area = range(7 - radius, 8 + radius)
    block = "\n".join(f"{x},{y}" for x in area for y in area)
    return "INFO caution_factor 5\nYXBLOCK\n" + block + "\nDONE\n" + position(moves)


def command(mode, candidate, moves):
    if not moves:
        return "BEGIN"
    if len(moves) <= 2 and candidate:
        return position(moves, mode)
    if len(moves) == 1:
        return position(moves)
    if len(moves) == 2:
        return masked_request(mode, moves)
    x, y = moves[-1]
    return f"TURN {x},{y}"


def step(actor, mode, candidate, moves):
    request = command(mode, candidate, moves)
    actor.send(request)
    end = monotonic() + 15
    depths, pvs = [], []
    while True:
        line = actor.read(end)
        if line.startswith("INFO BESTLINE "):
            pvs.append([coord(p) for p in line.split()[2:]])
        elif line.startswith("INFO DEPTH "):
            depths.append(int(line.split()[-1]))
        elif not line.startswith("INFO "):
            move = coord(line)
            break
    actor.fence()
    if not moves:
        check(move == CENTER, "noncentral B1")
    else:
        check(actor.loaded, "Standard NNUE was not loaded")
        check(depths == list(range(2, DEPTH+1)) and len(pvs) == len(depths),
              "missing depth/PV entries")
        for pv in pvs:
            check(pv and len(set(moves + pv)) == len(moves + pv), "bad PV")
            if len(moves) == 2 or (len(moves) == 1 and candidate):
                check(len(moves + pv) >= 3 and distance((moves + pv)[2]) >= MODES[mode],
                      "illegal restricted B3 in search output")
        check(pvs[-1][0] == move, "answer and PV disagree")
    check(move not in moves, "occupied point")
    restored = len(moves) == 2 and not candidate
    if restored:
        actor.send("YXBLOCKRESET\nINFO caution_factor 3")
        actor.fence()
    return {"who": "candidate" if candidate else "stock", "move": move,
            "request": request, "pv": pvs[-1] if pvs else [], "reset_stock_mask": restored}


def run(stock, candidate, runtime):
    check(digest(stock) != digest(candidate), "expected independently built binaries")
    report = {"kind": "pro-handoff", "games": 0, "qualification": False,
              "depth": DEPTH, "threads": 1, "strength": 100, "size": 15,
              "hashes": {"stock": digest(stock), "candidate": digest(candidate),
                         **{n: digest(runtime / n)
                            for n in ("config.toml", "model210901.bin", STANDARD_WEIGHT)}},
              "openings": []}
    for mode in MODES:
        for black in (True, False):
            moves, trace = [], []
            with Probe(stock, runtime) as base, Probe(candidate, runtime) as patch:
                for actor in (base, patch):
                    actor.send(f"INFO caution_factor 3\nINFO max_depth {DEPTH}")
                    actor.fence()
                for i in range(5):
                    use_patch = (i % 2 == 0) == black
                    row = step(patch if use_patch else base, mode, use_patch, moves)
                    trace.append(row)
                    moves.append(row["move"])
            report["openings"].append({"command": mode, "candidate_black": black, "plies": trace})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("--stock", "--candidate", "--runtime"):
        parser.add_argument(arg, type=Path, required=True)
    a = parser.parse_args()
    print(json.dumps(run(a.stock.resolve(), a.candidate.resolve(), a.runtime.resolve()), indent=2))
