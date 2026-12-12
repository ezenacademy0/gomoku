#!/usr/bin/env python3
"""Compile a transient test for the optional C++ guard, not the game engine."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

import caro_adapter as ca

ROOT = Path(__file__).resolve().parents[1]
CPP = r"""
#include "caroguard.h"
#include <iostream>
#include <sstream>

int main() {
    using namespace Command::CaroGuard;
    for (std::string line; std::getline(std::cin, line);) {
        std::istringstream in(line);
        std::vector<int> history;
        int raw = -1;
        if (!(in >> raw) || !readHistory(in, history)) {
            std::cout << "invalid\n";
            continue;
        }
        Position pos;
        for (int p : history)
            if (!pos.append(p))
                return 2;
        auto answer = pos.decide(raw);
        if (answer.point < 0)
            std::cout << "invalid\n";
        else
            std::cout << answer.point << ' ' << answer.reason << ' ' << answer.wins << '\n';
    }
}
"""


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def load(path):
    spec = json.loads(path.read_text())
    check(spec["rule"] == ca.RULE and spec["size"] == 15, "wrong Caro fixtures")
    cases = {item["id"]: item["moves"] for item in spec["openings"]}
    check(len(cases) == len(spec["openings"]), "duplicate fixture id")
    for h in cases.values():
        ca.position(h)
    return cases


def cases(fixtures, race):
    first = load(fixtures)
    second = load(race)
    check(not set(first) & set(second), "duplicate race id")
    return {**first, **second}


def formats(h):
    return [f"{x},{y},{1 + (i + len(h)) % 2}" for i, (x, y) in enumerate(h)]


def full():
    # This coloring has no run longer than two in any direction.
    sides = [[], []]
    for x in range(15):
        for y in range(15):
            sides[int((x + 2*y) % 4 >= 2)].append([x, y])
    return [p for pair in zip(*sides) for p in pair] + [sides[0][-1]]


def invalid(data):
    terminal = data["board-edge"] + [[4, 7]]
    return [
        ["0,0,1"], ["0,0,1", "0,0,2"], ["0,0,2", "1,1,2"], ["0,0,3"],
        ["-1,-1,2"], ["15,1,2"], ["1,15,2"], ["1,1,2x"], ["01,1,2"],
        ["1,1;2"], ["1,,2"], ["2147483649,1,2"], formats(terminal),
        formats(terminal + [[12, 8]]), formats(full()),
    ]


def twist(p, k):
    x, y = p
    if k >= 4:
        x = 14 - x
    for _ in range(k % 4):
        x, y = 14-y, x
    return [x, y]


def samples(data):
    pool = [[x, y] for y in range(15) for x in range(15)]
    rng = random.Random(99108)
    for name, h in data.items():
        for p in pool:
            if p not in h:
                yield "all-legal-proposals", h, p
        for k in range(8):
            for extra in ([], [[1, 1]]):
                seq = [twist(p, k) for p in extra + h]
                yield "symmetry-and-color", seq, rng.choice([p for p in pool if p not in seq])
    for count in [0, 1, 3, 4, 7, 13, 25, 40, 80, 100, 150, 200]:
        for _ in range(24):
            rng.shuffle(pool)
            seq = []
            own = enemy = 0
            for p in pool:
                if len(seq) >= count:
                    break
                b = ca._bit(p)
                if not ca._classify(own, enemy, b)["win"]:
                    seq.append(p)
                    own, enemy = enemy, own | b
            yield "random-legal", seq, rng.choice([p for p in pool if p not in seq])
    h = full()
    yield "last-empty", h[:-1], h[-1]


def run(a):
    header = a.source.resolve() / "Rapfi/command/caroguard.h"
    data = cases(a.fixtures, a.race)
    counts, targets = Counter(), Counter()
    requests, expect = [], []
    for kind, history, raw in samples(data):
        choice = ca.decide(history, raw, "fork3")
        x, y = choice["xy"]
        requests.append(" ".join([str(raw[0] + 15 * raw[1]), *formats(history), "DONE"]))
        expect.append(f"{x + 15*y} {choice['reason']} {int(choice['placed']['win'])}")
        counts[kind] += 1
        targets[choice["reason"]] += 1
    for packet in [["0", *tokens, "DONE"] for tokens in invalid(data)] + [
            ["9", "1,1,2"], ["-1", "DONE"], ["225", "DONE"], ["0", "0,0,2", "DONE"]]:
        requests.append(" ".join(packet))
        expect.append("invalid")
        counts["invalid"] += 1
    flags = ["-std=gnu++17", "-O2", "-Wall", "-Wextra", "-Werror"]
    if a.sanitize:
        flags += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                  "-fno-omit-frame-pointer", "-no-pie"]
    packet = ("\n".join(requests) + "\n").encode()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "guard.cpp"
        exe = Path(tmp) / "compare"
        src.write_text(CPP)
        subprocess.run([a.cxx, *flags, "-I", header.parent, src, "-o", exe], check=True)
        result = subprocess.run([exe], input=packet, stdout=subprocess.PIPE,
                                check=True, timeout=60).stdout
    output = result.decode().splitlines()
    check(len(output) == len(expect), "wrong result count")
    for i, (seen, expected) in enumerate(zip(output, expect)):
        check(seen == expected, f"mismatch #{i}: {seen} vs {expected}: {requests[i]}")
    return dict(rule=ca.RULE, native_full_search=False, games=0, qualification=False,
                sanitizer=a.sanitize, samples=dict(counts), decisions=dict(targets),
                total=len(expect), input_sha256=hashlib.sha256(packet).hexdigest(),
                output_sha256=hashlib.sha256(result).hexdigest(),
                header_sha256=hashlib.sha256(header.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--fixtures", type=Path, default=ROOT / "openings/caro-probe.json")
    parser.add_argument("--race", type=Path, default=ROOT / "openings/caro-root-race.json")
    parser.add_argument("--cxx", default=os.environ.get("CXX", "g++-14"))
    parser.add_argument("--sanitize", action="store_true")
    print(json.dumps(run(parser.parse_args()), indent=2))
