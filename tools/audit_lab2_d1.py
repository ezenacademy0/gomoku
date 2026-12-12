#!/usr/bin/env python3
"""Offline second reading of the *committed* D1 screen. No selector or engine imports."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256, shake_256
from itertools import product
import json
from pathlib import Path
import re

# analysis/lab2-d1/match-registration.md; don't trust hashes computed by a replay.
REG = "9e05e049c772be1e61d0543bc1575bb3597d24361c49d99ff52eb94d4ff4a994"
JOURNAL = "5a616b9b92f58ce28479017df7accea415d2996590409fc1b64ca7235d3eca24"
SPLIT = "b3d1179e51ef5de74e6e477bb0d44ffa6f974808f317dfb1e11a715a09927cab"
RECEIPT = "9a7e869d8e6cb10e1d23bbd31c64129d6ee38c0a7338ccca9107209552e5e5dd"
MANIFEST = "a46d315d2d3ff1cc6dd49a59e1201cb1d5389884305885c910b3bd803bf7e400"
LEGACY_KEYS = "c1b8e311b1899d73c6ddd94468f777a38c0e0a44422055300dc41ac776b74497"
STEPS = {"gate": (13, 55, 270), "root": (18, 60, 250),
         "after1": (18, 0, 350), "after2": (18, 25, 320)}
SECOND = 1_000_000_000


def check(condition, msg):
    if not condition:
        raise ValueError(msg)


def encode(obj):
    return (json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False) + "\n").encode()


def digest(buf):
    return sha256(buf).hexdigest()


def pinned(path, expected, cap=4 << 20):
    check(path.is_file() and not path.is_symlink() and path.stat().st_size <= cap, "file")
    raw = path.read_bytes()
    check(digest(raw) == expected, "evidence pin")
    return raw


def fingerprint(points):
    """Rotations and reflection. Remove origin and sort colors relative to the first point."""
    forms = []
    view = [(x, y, i & 1) for i, (x, y) in enumerate(points)]
    for _ in range(4):
        for sign in (1, -1):
            v = sorted((x, sign*y, c) for x, y, c in view)
            a, b, color = v[0]
            forms.append(tuple((x-a, y-b, c ^ color) for x, y, c in v))
        view = [(y, -x, c) for x, y, c in view]
    return digest(encode(min(forms)))


def grow(data, count, width, edge):
    # Reconstruct the whole frontier from scratch, not incrementally.
    moves = [(7, 7)]
    for i in range(count-1):
        free = {(x+u, y+v) for x, y in moves for u, v in product((-1, 0, 1), repeat=2)
                if edge <= x+u <= 14-edge and edge <= y+v <= 14-edge}
        cells = sorted(free.difference(moves))
        value = int.from_bytes(data[i*width:(i+1)*width], "big")  # v3 tail may be < width
        moves.append(cells[value % len(cells)])
    return moves


def exclusions(inputs):
    old = set()

    def add(seq):
        for length in range(6, min(len(seq), 14)+1):
            old.add(fingerprint(seq[:length]))

    for path, raw in inputs.items():
        if path.startswith("openings/"):
            for opening in json.loads(raw)["openings"]:
                add(opening["moves"])
    add([(7, 7), (1, 1), (8, 7), (3, 1), (9, 7), (1, 3), (10, 7), (3, 3)])
    dev = json.loads(inputs["analysis/standard-development-v3.json"])
    check(len(dev["trials"]) == 740, "v3 volume")
    for row in dev["trials"]:
        n, k = map(int, row["id"].split("-")[1:])
        words = sha256(f"{dev['seed']}/{n}/{k}".encode()).digest()
        add(grow(words, n, 3, 4))
    check(len(old) == 1948 and digest(encode(sorted(old))) == LEGACY_KEYS, "v3 fingerprints")
    prefix = "analysis/standard-b/"
    history = inputs[prefix + "stock-only.jsonl"].splitlines()
    check(len(history) == 582, "B volume")
    old.update(json.loads(row)["board_sha256"] for row in history[::2])
    for opening in json.loads(inputs[prefix + "standard-B.json"])["openings"]:
        add(opening["moves"])
    return old


AXES = ((1, 0), (0, 1), (1, 1), (-1, 1))
WINDOWS = [sum(1 << (x+15*y+i*(dx+15*dy)) for i in range(5))
           for x, y in product(range(15), repeat=2) for dx, dy in AXES
           if 0 <= x+4*dx < 15 and 0 <= y+4*dy < 15]


def geometry(points):
    colors = [sum(1 << (x+15*y) for x, y in points[i::2]) for i in (0, 1)]
    n2, n3 = [0, 0], 0
    for line in WINDOWS:
        black, white = colors[0] & line, colors[1] & line
        if black and white:
            continue
        n = (black | white).bit_count()
        if n >= 4:
            return False
        if n == 2:
            n2[bool(white)] += 1
        n3 += n == 3
    return min(n2) >= 2 and n3 > 0


def won(moves, point):
    x, y = point
    check(all(type(c) is int and 0 <= c < 15 for c in point) and point not in moves, "placement")
    mine = set(moves[len(moves) % 2::2])
    for dx, dy in AXES:
        streak = 1
        for step in (1, -1):
            i = step
            while (x+i*dx, y+i*dy) in mine:
                streak += 1
                i += step
        if streak == 5:
            return True
    return False


def boards(seed, blocked):
    previous = set()
    for k in range(100_000):
        n = 10 + k % 5
        stream = shake_256(b"gomoku:standard:D1\x00" + seed + k.to_bytes(4, "big"))
        moves = grow(stream.digest(4*(n-1)), n, 4, 3)
        if not geometry(moves):
            continue
        keys = [fingerprint(moves[:i]) for i in range(6, n+1)]
        if blocked.isdisjoint(keys) and previous.isdisjoint(keys[2:]):
            check(not any(won(moves[:i], p) for i, p in enumerate(moves)), "terminal prefix")
            previous.update(keys[2:])
            yield k, moves


def classify(messages, stage):
    """Only iteration rows supply completed depths. A mate in either kind of row excludes."""
    target, lo, hi = STEPS[stage]
    evidence, mate, last = {}, False, 0
    for msg in messages:
        parts = [s.strip() for s in msg.split("|")]
        iteration = parts[0].startswith("MESSAGE Depth ")
        if iteration:
            pos = 0
            parts[0] = parts[0][8:]
        elif parts[0].startswith("MESSAGE Speed ") and " | Depth " in msg:
            pos, = (i for i, s in enumerate(parts) if s.startswith("Depth "))
        else:
            check("Depth " not in msg and " | Eval " not in msg, "unparsed score")
            continue
        depth = re.fullmatch(r"Depth ([0-9]+)-[0-9]+", parts[pos])
        token = re.fullmatch(r"Eval ([+-]?(?:[0-9]+|M[0-9]+|M\*))", parts[pos+1])
        check(depth and token and len(parts) >= pos+3, "malformed score")
        d, value = int(depth[1]), token[1]
        mate |= "M" in value
        if iteration:
            check(last < d <= target, "bad depth order")
            last = d
            if "M" not in value:
                evidence[d] = int(value)
    if mate:
        return "mate", None
    if not all(d in evidence for d in (7, 10, 13, target)):
        return "incomplete", None
    score = evidence[target]
    if not lo <= abs(score) <= hi or any(abs(evidence[d]) > 400 for d in (7, 10, 13)):
        return "outside", None
    return "finite", score


def first_quartet(eligible):
    """Minimize last index *before* lexicographic order; no combinations search."""
    groups = {(turn, favored): [] for turn, favored in product((0, 1), repeat=2)}
    for index, (moves, score) in enumerate(eligible):
        check(type(score) is int and score != 0, "root score")
        turn = len(moves) % 2  # Black=0
        favored = turn if score > 0 else 1-turn
        groups[turn, favored].append(index)
    options = []
    # Equal row and column sums of two imply table [[a,2-a],[2-a,a]].
    for a in range(3):
        indices = sorted(j for (turn, favored), bucket in groups.items()
                         for j in bucket[:a if turn == favored else 2-a])
        if len(indices) == 4:
            options.append((indices[-1], indices))
    return min(options)[1] if options else None


def observation(row, moves, stage):
    decision, ready = row["decision"], row["ready"]
    check(ready["about"].startswith('name="Rapfi", version="0.44.01')
          and "Gomoku-Lab" not in ready["about"] and ready["role"] == "baseline", "stock")
    check(encode(row["close"]) == encode(dict(t="close", role="baseline", clean=True,
                                                exit=0, stderr_sha256=digest(b""))), "close")
    start, end, elapsed = (decision[s] for s in ("start_ns", "read_ns", "elapsed_ns"))
    work = row["work_ns"]
    check(all(type(t) is int for t in (start, end, elapsed, work)) and start >= 0
          and end-start == elapsed and 0 < elapsed <= 10*SECOND
          and elapsed <= work <= 50*SECOND, "probe clock")
    xy = tuple(decision["xy"])
    check(decision["t"] == "move" and decision["reply"] == "%d,%d" % xy, "reply")
    result, value = classify(decision["messages"], stage)
    return ("terminal" if won(moves, xy) else result), value, xy


def reconstruct(stream, lines):
    check(0 < len(lines) <= 2*632 and len(lines) % 2 == 0, "incomplete or oversized journal")
    eligible, counts, spent, calls = [], Counter(), 0, 0
    queries = iter(zip(lines[::2], lines[1::2]))
    for k, opening in stream:
        check(counts["gates"] < 512 and counts["finalists"] < 40, "screen volume")
        counts["gates"] += 1
        pos = opening
        for stage, (depth, _, _) in STEPS.items():
            check(spent <= 370*SECOND, "work budget")
            intent, response = next(queries)
            expected = dict(id=calls, registration=REG, k=k, stage=stage, depth=depth,
                            max_node=200_000 if stage == "gate" else 2_500_000, key=fingerprint(pos))
            check(intent == encode(expected), "proposal, prefix, stage or order")
            row = json.loads(response)
            check(encode(row) == response, "noncanonical observation")
            result, value, xy = observation(row, pos, stage)
            spent += row["work_ns"]
            calls += 1
            if result != "finite":
                counts[f"{stage}_{result}"] += 1
                break
            if stage == "gate":
                counts["finalists"] += 1
            else:
                if stage == "root":
                    root_score = value
                pos = [*pos, xy]  # exclude the shallow gate's move
        else:
            counts["eligible"] += 1
            eligible.append((opening, root_score))
        if 2*calls == len(lines):
            break
    pick = first_quartet(eligible)
    check(2*calls == len(lines) and pick and pick[-1] == len(eligible)-1
          and result == "finite" and stage == "after2", "not the earliest closing prefix")
    openings = [{"id": f"d1-{rank:02}", "moves": eligible[j][0]} for rank, j in enumerate(pick, 1)]
    receipt = dict(state="complete", queries=calls, work_ns=spent, categories=counts,
                   registration=REG, journal_sha256=JOURNAL, split_sha256=SPLIT)
    return encode(dict(rule="standard", size=15, openings=openings)), receipt


def audit(root, folder=None, manifest=None):
    reg = json.loads(pinned(root/"analysis/lab2-d1/registration.json", REG))
    for name, sha in reg["modules"].items():
        pinned(root/"tools"/name, sha)
    pinned(root/"tools/lab2_d1.py", reg["selector"])
    pinned(root/"docs/lab2-d1.md", reg["protocol"])
    blocked = exclusions({p: pinned(root/p, h) for p, h in reg["public_inputs"].items()})
    report = dict(registration=REG, blocked=len(blocked), qualification=False,
                  scope="public-inputs-only")
    if folder is None:
        check(manifest is None, "manifest without screen")
        return report
    pinned(folder/"registration.json", REG)
    seedpath = folder/"seed.hex"
    check(seedpath.is_file() and not seedpath.is_symlink() and seedpath.stat().st_size == 65,
          "seed file")
    encoded = seedpath.read_bytes()
    check(re.fullmatch(rb"[a-f0-9]{64}\n", encoded), "seed format")
    seed = bytes.fromhex(encoded.decode())
    check(digest(seed) == reg["seed_sha256"], "seed pin")
    raw = pinned(folder/"stock.jsonl", JOURNAL, 64 << 20)
    split, receipt = reconstruct(boards(seed, blocked), raw.splitlines(keepends=True))
    check(pinned(folder/"openings.json", SPLIT) == split, "wrong four openings")
    check(pinned(folder/"receipt.json", RECEIPT) == encode(receipt), "screen receipt")
    report.update(scope="screen", queries=receipt["queries"], categories=receipt["categories"],
                  work_ns=receipt["work_ns"], split_sha256=SPLIT, receipt_sha256=RECEIPT,
                  journal_sha256=JOURNAL, balanced_first_quartet=True)
    if manifest is not None:
        obj = json.loads(pinned(manifest, MANIFEST))
        expected = {**reg["match"], "openings_sha256": SPLIT,
                    "openings": json.loads(split)["openings"]}
        check(all(encode(obj[k]) == encode(v) for k, v in expected.items()), "match profile")
        report.update(scope="screen+manifest", manifest_sha256=MANIFEST)
    return report


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    cli.add_argument("--screen", type=Path, help="released D1 screen only")
    cli.add_argument("--manifest", type=Path, help="optional match manifest (not match logs)")
    args = cli.parse_args()
    try:
        print(encode(audit(args.root, args.screen, args.manifest)).decode(), end="")
    except (OSError, ValueError, TypeError, KeyError, IndexError, StopIteration,
            AttributeError, OverflowError, RecursionError):
        cli.error("D1 reconstruction failed: incomplete, changed or inconsistent evidence")
