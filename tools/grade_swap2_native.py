#!/usr/bin/env python3
"""Score the nine native Swap2 triples at a deeper fixed depth, not as games."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from time import monotonic

from check_pro import Probe, STANDARD_WEIGHT, check, coord, digest, position

ROOT = Path(__file__).resolve().parents[1]
HASH_KIB = 16384
BOOK_HASH = "08dace9e5cf8b41f3974abedacccbe886c6c82d40d6aa5dbf885603d3f4fa04b"


def book(source):
    rows = [tuple((int(x), int(y)) for x, y in re.findall(r"Pos\((\d+), (\d+)\)", line))
            for line in source.read_text().splitlines()
            if line.strip().startswith("{Pos(") and line.count("Pos(") == 3]
    check(sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest() == BOOK_HASH,
          "not the original ordered 15x15 Swap2 book")
    return rows


def hashes(runtime):
    return {n: digest(runtime / n) for n in ("config.toml", "model210901.bin", STANDARD_WEIGHT)}


def evaluate(stock, runtime, triple, depth):
    with Probe(stock, runtime) as actor:
        actor.send(f"INFO hash_size {HASH_KIB}\nYXHASHCLEAR\nRESTART")
        check(actor.read(monotonic()+5) == "OK", "reset failed")
        actor.send(f"INFO max_depth {depth}\n" + position(triple))
        depths, values, moves = [], [], []
        until = monotonic() + 90  # per-position diagnostic guard, not a match clock
        while True:
            line = actor.read(until)
            if line.startswith("INFO DEPTH "):
                depths.append(int(line.split()[2]))
            elif line.startswith("INFO EVAL "):
                values.append(int(line.split()[2]))
            elif line.startswith("INFO BESTLINE "):
                move = coord(line.split()[2])
                check(move not in triple, "occupied White reply")
                moves.append(move)
            elif not line.startswith("INFO "):
                answer = coord(line)
                break
        check(actor.loaded and depths == list(range(2, depth+1)), "weight/depth mismatch")
        check(len(values) == len(moves) == len(depths) and moves[-1] == answer,
              "inconsistent output")
        actor.fence()
        return {"triple": triple, "trace": values, "white": answer}


def grade(stock, runtime, source, output):
    groups = book(source)
    with output.open("x", encoding="utf-8") as f:
        def emit(row):
            print(json.dumps(row, separators=(",", ":")), file=f, flush=True)
        emit({"kind": "swap2-grade", "games": 0, "qualification": False, "primary": 22,
              "secondary": 21, "threads": 1, "strength": 100, "hash_kib": HASH_KIB,
              "book": BOOK_HASH, "assessor": digest(stock), "runtime": hashes(runtime)})
        for idx, triple in enumerate(groups):
            emit({"idx": idx, **evaluate(stock, runtime, triple, 22)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--source", type=Path, default=ROOT / "Rapfi/search/opening.cpp")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    grade(args.stock.resolve(), args.runtime.resolve(), args.source, args.output)
