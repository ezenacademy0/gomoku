#!/usr/bin/env python3
"""Generate or recheck a *development-only* Standard split, using stock Rapfi.

The SHA-derived candidate order and cutoffs do not depend on the variant.
Run the exact pinned stock executable on Linux. Offline mode never launches it.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import itertools
import json
from pathlib import Path
import os
import re
import signal
import subprocess
import sys

from verify_rapfi import FIXED_ASSETS, MODEL_VERSIONS, board_key, fields, parse, require

BASELINE = "ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
ASSETS = {**FIXED_ASSETS, "model210901.bin": next(
    h for h, version in MODEL_VERSIONS.items() if version == "0.44.01")}
SEED = "ezenacademy0/gomoku/stock-screen/v1"
LENGTHS = (6, 7, 10, 11)
LIMITS = {"7": 100, "10": 100, "13": 150}
BUDGET = 128          # per opening length, before any variant is involved
REGION = tuple(itertools.product(range(4, 11), repeat=2))
NEAR = {p: frozenset(q for q in REGION if max(abs(p[0]-q[0]), abs(p[1]-q[1])) == 1)
        for p in REGION}
WINDOWS = {p:frozenset(tuple((p[0]+k*dx, p[1]+k*dy) for k in range(-i, 5-i))
                       for i in range(5) for dx, dy in ((0,1), (1,0), (1,1), (1,-1)))
           for p in REGION}


def propose(length, number):
    entropy = sha256(f"{SEED}/{length}/{number}".encode("ascii")).digest()
    moves = [(7, 7)]
    frontier = set(NEAR[moves[0]])
    for i in range(length - 1):
        view = sorted(frontier)
        idx = int.from_bytes(entropy[i*3:i*3+3], "big") % len(view)
        moves.append(view[idx])
        frontier.update(NEAR[moves[-1]])
        frontier.difference_update(moves)
    return moves


def admissible(moves):
    black, white = set(moves[::2]), set(moves[1::2])
    twos = [0, 0]
    for window in set().union(*(WINDOWS[p] for p in moves)):
        x = len(black.intersection(window))
        y = len(white.intersection(window))
        if not (x and y):
            if x+y >= 3:
                return False
            if x+y == 2:
                twos[int(y > 0)] += 1
    return min(twos) >= 2


def candidates(length, limit=BUDGET):
    visited = set()
    for index in range(100_000):
        moves = propose(length, index)
        if admissible(moves):
            key = board_key(moves)
            if key not in visited:
                visited.add(key)
                yield index, moves
                if len(visited) == limit:
                    break


def acceptable(scores):
    require(set(scores) == set(LIMITS), "unverified search depth")
    for value in scores.values():
        require(type(value) is int or (type(value) is str
                and re.fullmatch(r"[+-]?M[0-9]+", value)), "invalid score")
    return all(type(scores[d]) is int and abs(scores[d]) <= mx for d, mx in LIMITS.items())


def pin(baseline, config_dir):
    for path, expected in [(baseline, BASELINE)] + [(config_dir/n, h) for n, h in ASSETS.items()]:
        require(sha256(path.read_bytes()).hexdigest() == expected, f"wrong bytes: {path.name}")


def deadline(_sig, _frame):
    raise TimeoutError("stock screening exceeded wall budget")


def evaluate(baseline, config_dir, moves):
    # A new process and empty TT for every position. Relative side 1 moves next.
    setup = ["START 15", "INFO rule 1", "INFO timeout_match 0", "INFO timeout_turn 15000",
             "INFO time_left 2147483647", "INFO strength 100", "INFO thread_num 1",
             "INFO pondering 0", "INFO hash_size 32768", "INFO usedatabase 0", "INFO max_depth 13"]
    cmd = "\n".join(setup + ["BOARD"] +
                    [f"{x},{y},{1+(i+len(moves))%2}" for i, (x, y) in enumerate(moves)] + ["DONE", ""])
    p = subprocess.Popen([str(baseline.resolve()), "--config", str((config_dir/"config.toml").resolve())],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, encoding="utf-8", env={"LANG":"C","LC_ALL":"C","PATH":os.defpath})
    signal.alarm(25)
    scores = {}
    saw_ok = loaded = False
    try:
        p.stdin.write(cmd)
        p.stdin.flush()
        decision = None
        for line in p.stdout:
            s = line.strip()
            require(not re.search(r"(?i)error|unknown|failed|fallback|internal config", s),
                    "untrusted runtime response")
            if s == "OK":
                saw_ok = True
            if s.startswith("MESSAGE mix9svq nnue: load weight from "):
                require(s.endswith("mix9svqstandard_bs15.bin.lz4"), "wrong network")
                loaded = True
            m = re.match(r"MESSAGE Depth (7|10|13)-[0-9]+ \| Eval ([^ ]+) \|", s)
            if m:
                depth, score = m.groups()
                require(depth not in scores, "duplicate depth")
                scores[depth] = int(score) if re.fullmatch(r"[+-]?\d+", score) else score
            if re.fullmatch(r"(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])", s):
                decision = tuple(map(int, s.split(",")))
                break
        require(decision and decision not in moves and saw_ok and loaded, "malformed stock response")
        out, err = p.communicate(input="END\n", timeout=3)
        require(p.returncode == 0 and not out and not err, "bad stock exit")
    finally:
        signal.alarm(0)
        if p.poll() is None:
            p.kill()
        p.wait()
    return scores


def select(query, extend_six=False, fallback=False):
    trials, chosen = [], []
    require(not fallback or extend_six, "fallback follows the 512-probe extension")
    for n in LENGTHS + ((12, 14) if fallback else ()):
        if len(chosen) == len(LENGTHS):
            break
        for k, moves in candidates(n, 512 if n == 6 and extend_six else BUDGET):
            scores = query(len(trials), moves)
            accepted = acceptable(scores)
            name = f"stock-{n:02d}-{k:05d}"
            trials.append(dict(id=name, scores=scores, accepted=accepted))
            if accepted:
                chosen.append(dict(id=name, moves=[list(p) for p in moves]))
                break
    split = dict(rule="standard", size=15, openings=chosen)
    record = dict(scope="stock-only-development-v1", baseline_sha256=BASELINE, assets=ASSETS,
                  seed=SEED, thresholds=LIMITS, budget_per_length=BUDGET, trials=trials,
                  split_sha256=sha256(pack(split)).hexdigest())
    if extend_six:
        record.update(extended_length=6, extended_budget=512)
    if fallback:
        record.update(fallback_lengths=[12, 14])
    return split, record


def pack(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":"))+"\n").encode("ascii")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--split", type=Path, required=True)
    ap.add_argument("--record", type=Path, required=True)
    ap.add_argument("--baseline", type=Path, help="run exact stock binary; omit for offline audit")
    ap.add_argument("--config-dir", type=Path)
    ap.add_argument("--extend-six", action="store_true",
                    help="extend the previously empty 6-ply stratum, without relaxing criteria")
    ap.add_argument("--fallback", action="store_true",
                    help="use 12 then 14 plies if fewer than four passed the extended screen")
    a = ap.parse_args()
    if a.baseline is not None:
        require(a.config_dir and not a.split.exists() and not a.record.exists()
                and a.split.resolve() != a.record.resolve(), "need config and two new output files")
        pin(a.baseline, a.config_dir)
        signal.signal(signal.SIGALRM, deadline)
        split, log = select(lambda _, moves:evaluate(a.baseline, a.config_dir, moves), a.extend_six, a.fallback)
        pin(a.baseline, a.config_dir)
        for path, data in ((a.split, split), (a.record, log)):
            with path.open("xb") as f:
                f.write(pack(data))
    else:
        require(a.config_dir is None, "omit config in offline mode")
        recorded = parse(a.record.read_bytes())
        split, log = select(lambda i, _:recorded["trials"][i]["scores"], a.extend_six, a.fallback)
        fields(recorded, **log)
        require(a.record.read_bytes() == pack(log) and a.split.read_bytes() == pack(split),
                "fixture bytes or trial order mismatch")
    print(json.dumps(dict(split_sha256=log["split_sha256"], screened=len(log["trials"]),
                          passing=[t for t in log["trials"] if t["accepted"]]), indent=2))
    return 0 if len(split["openings"]) == len(LENGTHS) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, IndexError, TypeError, subprocess.SubprocessError) as err:
        sys.exit("Screening failed: "+str(err))
