#!/usr/bin/env python3
"""Optional 15x15 exact-five Swap2 proposer. Not an opponent or a match runner.

The CLI returns only the initial B/W/B offer, never a color selection. It uses
one trusted local Rapfi executable, no opponent observations or external book.
"""
import argparse
from pathlib import Path
from random import Random
from time import monotonic

from check_pro import Probe, check, coord, position


SCHEDULE = ((40, 8), (10, 11), (3, 14))
HASH_KIB = 16384


def generate(rng):
    """Sample a local window near an edge and avoid compact Black pairs."""
    band = rng.randrange(3)
    width = rng.choice((5, 6, 7))
    height = rng.choice((5, 6, 7))
    left = rng.choice((0, 1, 2))
    # Draw all three starts on every call so the seed fixes the search pool.
    top = (rng.randrange(3), rng.randrange(15-height), rng.randrange(4, 15-height))[band]
    window = [(x + left, y + top) for x in range(width) for y in range(height)]
    for _ in range(256):
        a, w, b = rng.sample(window, 3)
        if max(abs(a[i] - b[i]) for i in (0, 1)) >= 3:
            return a, w, b
    raise ValueError("failed to sample a spread Black pair")


def legal(triple):
    return (len(triple) == 3 and len(set(triple)) == 3
            and all(len(p) == 2 and all(type(z) is int and 0 <= z < 15 for z in p)
                    for p in triple))


def risk(scores):
    """Squared downside over the four most recent completed search depths."""
    check(len(scores) >= 4 and all(type(x) is int for x in scores), "incomplete evaluations")
    return sum(x*x for x in scores[-4:])


def select(seed, evaluate):
    check(type(seed) is int and 0 <= seed < 2**64, "need a uint64 seed")
    rng = Random(seed)
    pool = [generate(rng) for _ in range(SCHEDULE[0][0])]
    stages = []
    for stage, (count, depth) in enumerate(SCHEDULE):
        check(len(pool) == count, "bad candidate count")
        rows = []
        for triple in pool:
            check(legal(triple), "illegal proposal")
            _, values = evaluate(triple, depth)
            check(len(values) == depth - 1, "missing search depth")
            rows.append((risk(values), triple, values[-4:]))
        rows.sort()  # fixed geometry then score trace for ties
        stages.append(rows)
        keep = SCHEDULE[stage+1][0] if stage+1 < len(SCHEDULE) else 1
        pool = [x for _, x, _ in rows[:keep]]
    return pool[0], stages


class Search(Probe):
    """A single absolute deadline across subprocess startup and every search."""

    def __init__(self, engine, runtime, deadline):
        super().__init__(engine, runtime)
        self.deadline = deadline

    def read(self, until):
        if monotonic() >= self.deadline:
            raise TimeoutError("offer or judge operation expired")
        return super().read(min(until, self.deadline))

    def evaluate(self, triple, depth):
        check(legal(triple), "illegal B/W/B")
        self.send("YXHASHCLEAR\nRESTART")
        check(self.read(monotonic()+5) == "OK", "reset failed")
        self.send(f"INFO max_depth {depth}\n" + position(triple))
        depths, values, moves = [], [], []
        while True:
            line = self.read(self.deadline)
            if line.startswith("INFO DEPTH "):
                depths.append(int(line.split()[2]))
            elif line.startswith("INFO EVAL "):
                values.append(int(line.split()[2]))  # no invented scores for mates/sentinels
            elif line.startswith("INFO BESTLINE "):
                move = coord(line.split()[2])
                check(move not in triple, "occupied White reply")
                moves.append(move)
            elif not line.startswith("INFO "):
                answer = coord(line)
                break
        check(self.loaded and depths == list(range(2, depth + 1)), "weight/depth mismatch")
        check(len(values) == len(moves) == len(depths) and moves[-1] == answer,
              "inconsistent evaluation or result")
        self.fence()
        return answer, values


def propose(engine, runtime, seed, budget_ms=20000):
    check(0 < budget_ms <= 20000, "budget must be 1..20000 ms")
    start = monotonic()
    deadline = start + budget_ms / 1000
    with Search(engine, runtime, deadline) as actor:
        actor.send(f"INFO hash_size {HASH_KIB}")
        triple, stages = select(seed, actor.evaluate)
    end = monotonic()
    if end >= deadline:
        raise TimeoutError("aggregate proposal budget exhausted")
    return {"seed": seed, "move": triple, "elapsed_ms": round(1000*(end-start), 3),
            "stages": stages}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--budget-ms", type=int, default=20000)
    args = parser.parse_args()
    result = propose(args.engine.resolve(), args.runtime.resolve(), args.seed, args.budget_ms)
    print(" ".join(f"{x},{y}" for x, y in result["move"]))
