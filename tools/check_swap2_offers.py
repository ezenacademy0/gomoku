#!/usr/bin/env python3
"""Contrast native Swap2 offers and a seeded policy via a deeper stock evaluator.

The policy receives no judge feedback. No games, opponent adaptation or color
choices. Selection and judging use the same unmodified local Rapfi, separately.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import mean, median
from time import monotonic

from check_pro import STANDARD_WEIGHT, check, digest
from swap2_offer import HASH_KIB, SCHEDULE, Search, legal, propose

ROOT = Path(__file__).resolve().parents[1]
NATIVE_SOURCE = "a58e65d523d11e9cd7a50b72c496344993349aad0717b8217abd9e84b65774b8"
SEEDS = [int.from_bytes(sha256(f"gomoku/v1/swap2/offer-validation/{i}".encode()).digest()[:8],
                        "big") for i in range(9)]
GRADE = 18


def support(source):
    """Enumerate the entire uniform 15x15 upstream book, not a lucky draw."""
    check(digest(source) == NATIVE_SOURCE, "need the pinned upstream opening.cpp")
    rows = [tuple((int(x), int(y)) for x, y in re.findall(r"Pos\((\d+), (\d+)\)", line))
            for line in source.read_text().splitlines()
            if line.strip().startswith("{Pos(") and line.count("Pos(") == 3]
    check(len(set(rows)) == len(rows) == 9 and all(map(legal, rows)), "wrong stock book")
    return rows


def judge(stock, runtime, triple):
    start = monotonic()
    with Search(stock, runtime, start + 30) as actor:
        actor.send(f"INFO hash_size {HASH_KIB}")
        reply, trace = actor.evaluate(triple, GRADE)
    return {"move": triple, "score": trace[-1], "trace": trace, "reply": reply,
            "elapsed_ms": round(1000*(monotonic()-start), 3)}


def summary(rows):
    result = {}
    for name in ("stock", "policy"):
        cases = [r for r in rows if r.get("source") == name]
        check(len(cases) == 9, "incomplete group")
        scores = [abs(r["score"]) for r in cases]
        result[name] = {"sum_abs": sum(scores), "mean_abs": round(mean(scores), 3),
                        "median_abs": median(scores), "max_abs": max(scores),
                        "mean_abs_15_to_18": [round(mean(abs(r["trace"][d-2]) for r in cases), 3)
                                              for d in range(15, 19)]}
    return result


def record(stock, runtime, source, output):
    baseline = support(source)
    with output.open("x", encoding="utf-8") as f:
        def write(item):
            print(json.dumps(item, separators=(",", ":")), file=f, flush=True)
        write({"kind": "plan", "games": 0, "qualification": False, "grade": GRADE,
               "primary": "mean abs White-to-move score", "seeds": SEEDS, "select": SCHEDULE,
               "score": "sum of squares of final four depths", "hash_kib": HASH_KIB,
               "threads": 1, "strength": 100, "size": 15, "budget_ms": 20000,
               "hashes": {"stock": digest(stock), "opening.cpp": digest(source),
                          **{n: digest(runtime / n) for n in
                             ("config.toml", "model210901.bin", STANDARD_WEIGHT)}}})
        selected, grades = [], []
        for idx, seed in enumerate(SEEDS):
            row = propose(stock, runtime, seed)
            selected.append(row["move"])
            write({"kind": "proposal", "idx": idx, **row})
        for name, group in (("stock", baseline), ("policy", selected)):
            for idx, triple in enumerate(group):
                row = {"kind": "judge", "source": name, "idx": idx,
                       **judge(stock, runtime, triple)}
                write(row)
                grades.append(row)
        write({"kind": "summary", **summary(grades)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--source", type=Path, default=ROOT / "Rapfi/search/opening.cpp")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    record(args.stock.resolve(), args.runtime.resolve(), args.source, args.output)
