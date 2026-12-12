#!/usr/bin/env python3
"""Re-rank Rapfi's own opening pool; optional one-shot B/W/B, not a game."""
import argparse
from pathlib import Path
from random import Random
from time import monotonic
import json

from check_pro import check, digest, STANDARD_WEIGHT
from check_swap2_offers import ROOT, support
from swap2_offer import HASH_KIB, Search, risk


def policy(engine, runtime, source):
    start = monotonic()
    pool = support(source)
    with Search(engine, runtime, start+20) as actor:
        actor.send(f"INFO hash_size {HASH_KIB}")
        cases = []
        for i, triple in enumerate(pool):
            reply, values = actor.evaluate(triple, 14)
            cases.append({"idx": i, "move": triple, "trace": values, "reply": reply,
                          "risk": risk(values)})
    chosen = sorted(cases, key=lambda row: (row["risk"], row["idx"]))[:3]
    ms = round((monotonic()-start)*1000, 3)
    check(ms < 20000, "proposal deadline")
    return {"support": [r["idx"] for r in chosen], "cases": cases, "elapsed_ms": ms}


def record(engine, runtime, source, output):
    with output.open("x") as f:
        def emit(row):
            print(json.dumps(row, separators=(",", ":")), file=f, flush=True)
        emit({"kind": "plan", "games": 0, "qualification": False, "grade": 20,
              "selection": "D11-14 sum of squares, retain 3/9, ties by source order",
              "primary": "decrease mean absolute D20, do not increase maximum",
              "threads": 1, "hash_kib": HASH_KIB, "strength": 100,
              "hashes": {"stock": digest(engine), "opening.cpp": digest(source),
                         **{n: digest(runtime / n) for n in
                            ("config.toml", "model210901.bin", STANDARD_WEIGHT)}}})
        selection = policy(engine, runtime, source)
        emit({"kind": "selection", **selection})
        scores = []
        for row in selection["cases"]:
            with Search(engine, runtime, monotonic()+30) as actor:
                actor.send(f"INFO hash_size {HASH_KIB}")
                reply, values = actor.evaluate(row["move"], 20)
            scores.append(abs(values[-1]))
            emit({"kind": "judge", "idx": row["idx"], "move": row["move"],
                  "reply": reply, "trace": values})
        kept = [scores[i] for i in selection["support"]]
        emit({"kind": "summary", "stock_sum_abs": sum(scores), "policy_sum_abs": sum(kept),
              "stock_max": max(scores), "policy_max": max(kept),
              "passed": 3*sum(kept) < sum(scores) and max(kept) <= max(scores)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--source", type=Path, default=ROOT / "Rapfi/search/opening.cpp")
    g = parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", type=Path)
    g.add_argument("--seed", type=int)
    args = parser.parse_args()
    params = (args.engine.resolve(), args.runtime.resolve(), args.source)
    if args.check is not None:
        record(*params, args.check)
    else:
        chosen = policy(*params)
        slot = Random(args.seed).choice(chosen["support"])
        print(" ".join(f"{x},{y}" for x,y in chosen["cases"][slot]["move"]))
