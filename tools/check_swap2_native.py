#!/usr/bin/env python3
"""Probe a trusted local Rapfi's optional native Swap2 selector. No games."""
import argparse
from collections import Counter
import json
from pathlib import Path
from queue import Queue
from time import monotonic

from check_pro import Probe, check, coord, digest, position
from grade_swap2_native import ROOT, BOOK_HASH, HASH_KIB, book, evaluate, hashes


def ticket(seed):
    """First SplitMix64 word and GCC 14's multiply-high draw for 45 slots."""
    mask = (1 << 64) - 1
    x = (seed + 0x9e3779b97f4a7c15) & mask
    x = ((x ^ (x >> 30)) * 0xbf58476d1ce4e5b9) & mask
    x = ((x ^ (x >> 27)) * 0x94d049bb133111eb) & mask
    product = (x ^ (x >> 31))*45
    check((product & mask) >= (1 << 64) % 45, "draw rejection: choose another test seed")
    return product >> 64


def slots(risks):
    order = sorted(range(9), key=lambda i: (risks[i], i))
    return [i for rank, i in enumerate(order) for _ in range(9-rank)]


def swap(stones=(), tagged=True):
    rows = [f"{x},{y}" + (f",{1+i%2}" if tagged else "")
            for i, (x, y) in enumerate(stones)]
    return "\n".join(["SWAP2BOARD", *rows, "DONE"])


class Tap(Queue):
    def __init__(self):
        super().__init__()
        self.events = []
        self.on_first_risk = None

    def put(self, line, *args, **kwargs):
        if line and line.startswith("MESSAGE SWAP2_"):
            self.events.append(line.split()[1:])
            if self.on_first_risk and line.startswith("MESSAGE SWAP2_RISK "):
                callback, self.on_first_risk = self.on_first_risk, None
                callback()
        return super().put(line, *args, **kwargs)


class Actor(Probe):
    def __init__(self, *args):
        super().__init__(*args)
        self.lines = Tap()

    def setup(self, enabled):
        self.send(f"INFO hash_size {HASH_KIB}\nINFO timeout_match 0\nINFO timeout_turn 20000")
        if enabled:
            self.send("INFO swap2_policy 1")
        self.fence()

    def reset(self):
        self.send("YXHASHCLEAR\nRESTART")
        check(self.read(monotonic()+10) == "OK", "reset failed")

    def ask(self, command, reject=False):
        self.lines.events.clear()
        start = monotonic()
        deadline = start + 20
        self.send(command)
        value, depth = None, None
        while True:
            line = self.read(deadline)
            if not line.startswith("INFO "):
                break
            if line.startswith("INFO EVAL "):
                value = int(line.split()[-1])
            elif line.startswith("INFO DEPTH "):
                depth = int(line.split()[-1])
        self.fence()
        ms = round(1000*(monotonic()-start), 3)
        check(ms < 20000, "whole-command diagnostic guard")
        if reject:
            check(line.startswith("ERROR Swap2"), "expected Swap2 rejection: " + line)
            return line
        out = {"answer": line, "ms": ms}
        if value is not None:
            out.update(value=value, depth=depth)
        risks = [e for e in self.lines.events if e[0] == "SWAP2_RISK"]
        picks = [e for e in self.lines.events if e[0] == "SWAP2_PICK"]
        if risks:
            check([int(e[1]) for e in risks] == list(range(len(risks))), "offer order")
            check(len(set(e[2] for e in risks)) == 1, "mixed depths")
            out.update(risk=[int(e[3]) for e in risks], target=int(risks[0][2]))
        if picks:
            check(len(picks) == 1, "multiple decisions")
            out.update(pick=picks[0][1], index=int(picks[0][2]), completed=int(picks[0][3]))
        return out


def stones(row, before, count):
    result = tuple(coord(t) for t in row["answer"].split())
    check(len(result) == count and len(set(before + result)) == len(before) + count,
          "illegal placement: " + row["answer"])
    return result


def offer(actor, pool, seed, depth):
    row = actor.ask(f"INFO max_depth {depth}\nINFO swap2_seed {seed}\n" + swap())
    check(actor.loaded and row["pick"] == "ranked" and row["completed"] == 9,
          "no complete ranked decision")
    check(len(row["risk"]) == 9 and row["target"] == depth, "wrong rank depth")
    check(slots(row["risk"])[ticket(seed)] == row["index"], "unexpected seeded draw")
    check(stones(row, (), 3) == pool[row["index"]], "wrong native proposal")
    return row


def finish_choice(actor, before, tagged):
    row = actor.ask("INFO max_depth 6\n" + swap(before, tagged))
    who = row["answer"] == "SWAP"
    check(actor.loaded and row["depth"] == 6 and (row["value"] < 0) == who,
          "unexpected color decision")
    if not who:
        stones(row, before, 1)
    return row


def continuation(actor, before, choice):
    # Chooser either took Black or already put White. The other player
    # now really places the next stone; caller must supply that player.
    if choice["answer"] != "SWAP":
        before += stones(choice, before, 1)
    row = actor.ask("INFO max_depth 6\n" + position(before))
    check(actor.loaded and row["depth"] == 6, "ordinary continuation failed")
    stones(row, before, 1)
    return row


def compare(risks, grades):
    check(len(risks) == len(grades) == 9, "incomplete judge")
    out = {}
    for depth in (21, 22):
        absolute = [abs(row["trace"][depth-2]) for row in grades]
        out[str(depth)] = {"uniform": round(sum(absolute)/9, 6),
                           "ranked": round(sum(absolute[i] for i in slots(risks))/45, 6)}
    return out


def run(lab, candidate, stock, runtime, source, grade_path):
    pool = book(source)
    grades = [json.loads(line) for line in grade_path.read_text().splitlines()]
    check(len(grades) == 10 and grades[0]["book"] == BOOK_HASH
          and grades[0]["runtime"] == hashes(runtime) and grades[0]["assessor"] == digest(stock),
          "unexpected judge evidence")
    check([r["triple"] for r in grades[1:]] == json.loads(json.dumps(pool)), "wrong judge inputs")
    report = {"kind": "native-swap2", "games": 0, "qualification": False,
              "threads": 1, "strength": 100, "hash_kib": HASH_KIB, "book": BOOK_HASH,
              "lab": digest(lab), "candidate": digest(candidate), "assessor": digest(stock),
              "runtime": hashes(runtime), "grade_file": digest(grade_path)}

    with Actor(candidate, runtime) as a, Actor(stock, runtime) as b:
        a.setup(True)
        b.setup(False)
        chosen = offer(a, pool, 42, 14)
        repeated = offer(a, pool, 42, 14)
        check({k: v for k, v in chosen.items() if k != "ms"} ==
              {k: v for k, v in repeated.items() if k != "ms"}, "seeded repeat drift")
        report["offer"] = chosen
        report["repeat"] = repeated
        support = stones(chosen, (), 3)
        response = finish_choice(b, support, True)
        report["stock_response"] = response
        report["candidate_next"] = continuation(a, support, response)

        # Exercise every positive-mass integer ticket without 45 full D14 searches.
        found = {}
        for seed in range(1000):
            found.setdefault(ticket(seed), seed)
            if len(found) == 45:
                break
        check(len(found) == 45, "incomplete ticket set")
        sample = []
        for i in range(45):
            row = offer(a, pool, found[i], 5)
            if not sample:
                report["d5_risk"] = row["risk"]
            check(row["risk"] == report["d5_risk"], "inconsistent depth-5 rank")
            sample.append({"seed": found[i], "index": row["index"]})
        check(sorted(Counter(r["index"] for r in sample).values()) == list(range(1, 10)),
              "opening support was truncated")
        report["tickets"] = sample

        # Script only the receiver's choice to exercise the optional extension.
        # Both stones are chosen by an actual stock balance-two search, never fixed.
        cases = []
        for i, triple in enumerate(pool):
            a.reset()
            b.reset()
            direct = finish_choice(a, triple, bool(i % 2))
            fourth = continuation(b, triple, direct)
            a.reset()
            b.reset()
            pair = b.ask("INFO max_depth 6\n" + position(triple, "YXBALANCETWO 0"))
            extended = triple + stones(pair, triple, 2)
            last = finish_choice(a, extended, not bool(i % 2))
            next_move = continuation(b, extended, last)
            cases.append({"idx": i, "triple": triple, "after3": direct, "next3": fourth,
                          "extension": pair, "after5": last, "next5": next_move})
        report["cases"] = cases
        # Interrupt after at least one real search. A partial ranking must not
        # reward only the prefixes visited before the stop signal.
        a.lines.on_first_risk = lambda: a.send("STOP")
        interrupted = a.ask("INFO max_depth 14\n" + swap())
        check(interrupted["pick"] == "uniform" and 0 < interrupted["completed"] < 9
              and stones(interrupted, (), 3) in pool, "stop did not discard partial ranks")
        report["interrupted"] = interrupted
        report["reject"] = [a.ask(c, reject=True) for c in (
            "SWAP2BOARD\n7,7\nDONE",
            "SWAP2BOARD\n7,7\n7,6\n7,7\nDONE",
            "SWAP2BOARD\n7,7,1\n7,8,1\n7,9,1\nDONE",
            "SWAP2BOARD\n7,7\n7,8,2\n7,9\nDONE",
            "SWAP2BOARD\n7,7\n7,8\n7,15\nDONE",
            "INFO swap2_seed abc",
            "INFO swap2_policy 2",
            "INFO rule 6\n" + swap(),
            "INFO rule 4\n" + swap(),
            "INFO rule 1\nINFO pondering 1\n" + swap(),
            "INFO pondering 0\nYXBLOCK\n2,2\nDONE\n" + swap(),
            "YXBLOCKRESET\nINFO timeout_match 30000\n" + swap(),
        )]
        fallback = a.ask("INFO timeout_match 0\nINFO timeout_turn 50\n" + swap())
        check(fallback["pick"] == "uniform" and fallback["completed"] == 0
              and stones(fallback, (), 3) in pool, "bad short-clock fallback")
        report["short_fallback"] = fallback
        plain = a.ask("INFO swap2_policy 0\nINFO rule 6\n" + swap())
        check("pick" not in plain and stones(plain, (), 3) in pool, "default changed")
        report["off_freestyle"] = plain

    # Separate cold baseline, no policy, to check fixed-depth scores.
    lab_trace = [evaluate(lab, runtime, triple, 14) for triple in pool]
    lab_risk = [sum(v*v for v in row["trace"][-4:]) for row in lab_trace]
    check(lab_risk == chosen["risk"], "native rank differs from independent Lab 1 searches")
    off_trace = [evaluate(candidate, runtime, triple, 14) for triple in pool]
    check(lab_trace == off_trace, "policy-off regression in ordinary D14 traces")
    report["lab_trace"] = lab_trace
    report["policy_off_equal"] = True
    report["balance_proxy"] = compare(chosen["risk"], grades[1:])
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("--lab", "--candidate", "--stock", "--runtime"):
        parser.add_argument(arg, type=Path, required=True)
    parser.add_argument("--source", type=Path, default=ROOT / "Rapfi/search/opening.cpp")
    parser.add_argument("--grade", type=Path, default=ROOT / "analysis/swap2-native-grade.jsonl")
    parser.add_argument("--output", type=Path, required=True)
    a = parser.parse_args()
    with a.output.open("x") as f:
        report = run(a.lab.resolve(), a.candidate.resolve(), a.stock.resolve(),
                     a.runtime.resolve(), a.source, a.grade)
        print(json.dumps(report, separators=(",", ":")), file=f)
