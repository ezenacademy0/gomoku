#!/usr/bin/env python3
"""Fixed-depth response comparison + natural SWAP2BOARD handshake checks. No games."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
from queue import Queue
from time import monotonic, monotonic_ns

from check_pro import STANDARD_WEIGHT, Probe, check, coord, digest, position
from check_swap2_native import swap
from grade_swap2_native import BOOK_HASH, HASH_KIB, ROOT, book, hashes
from prepare_networks import FILES
from swap2_reply_policy import (COUNT, DEPTH, EXTRA_CAP, JUDGE, cell, compare, decode,
                                direct_policy, fixtures, judge_target, moves, validate, validate_action)

STOCK = "ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
LAB1 = "6600175b328f9b3cec60ef4f399b29545da3473c939dbd1f24524647e649d52b"


def score(s):
    if s.startswith(("+M", "-M")):
        v = int(s[2:])
        check(0 <= v < 500, "bad mate")
        return (1 if s[0] == "+" else -1)*(30000-v)
    v = int(s)
    check(abs(v) < 29500, "reserved score")
    return v


class Capture(Queue):
    def __init__(self):
        super().__init__()
        self.events, self.marker, self.stop = [], "", None

    def put(self, line, *args, **kwargs):
        if line:
            if line.startswith("MESSAGE SWAP2_"):
                self.events.append(line.split()[1:])
            elif line.startswith("MESSAGE Transposition table full: "):
                self.marker = line
            elif line == "INFO DEPTH 3" and self.stop:
                notify, self.stop = self.stop, None
                notify()
        return super().put(line, *args, **kwargs)


class Actor(Probe):
    def __init__(self, path, runtime):
        super().__init__(path, runtime)
        self.lines = Capture()

    def setup(self, enable=None):
        self.send(f"INFO timeout_match 0\nINFO hash_size {HASH_KIB}\nINFO usedatabase 0")
        if enable is not None:
            self.send(f"INFO swap2_reply {int(enable)}")
        self.fence()

    def prepare(self, depth, ms, retained=False):
        self.send(f"INFO max_depth {depth}\nINFO timeout_turn {ms}\nYXHASHCLEAR"
                  + ("" if retained else "\nRESTART"))
        if not retained:
            check(self.read(monotonic()+10) == "OK", "failed to reset board")
        self.fence()

    def ask(self, command, depth=DEPTH, ms=20_000, *, retained=False, interrupt=False,
            wall=20_000, variable=False, reject=False, empty=False):
        self.prepare(depth, ms, retained)
        self.lines.marker = ""
        self.lines.events.clear()
        if interrupt:
            self.lines.stop = lambda: self.send("STOP")
        t = monotonic_ns()
        end = monotonic() + wall/1000
        self.send(command)
        pv, depths, values = [], [], []
        while True:
            line = self.read(end)
            if line.startswith("INFO DEPTH "):
                depths.append(int(line.split()[-1]))
            elif line.startswith("INFO EVAL "):
                values.append(score(line.split()[-1]))
            elif line.startswith("INFO BESTLINE "):
                xy = [cell(coord(s)) for s in line.split()[2:4]]
                check(xy, "missing principal variation")
                pv.append([xy[0], xy[1] if len(xy) == 2 else -1])
            elif not line.startswith("INFO "):
                break
        self.fence()
        ns = monotonic_ns()-t
        check(ns < wall*1_000_000, "whole-command guard exceeded")
        if reject:
            check(line.startswith("ERROR Swap2"), "expected input rejection")
            return line
        if empty:
            return line
        check(self.loaded and not line.startswith(("ERROR", "UNKNOWN")), "missing network or reply")
        check(len(depths) == len(values) == len(pv) and depths,
              "incomplete principal variation records")
        check(depths == list(range(2, depths[-1]+1)), "missing depth")
        check(variable or (depths[-1] == depth and len(depths) >= 4), "interrupted fixed search")
        check(not interrupt or self.lines.stop is None, "STOP hook not reached")
        return dict(answer=line, window=[[v, *line] for v, line in zip(values, pv)][-4:],
                    depth=depths[-1], events=list(self.lines.events), ns=ns,
                    empty_tt=self.lines.marker == "MESSAGE Transposition table full: 0.0%")


def regular(actor, h, depth):
    row = actor.ask(position(h), depth=depth, ms=0)
    check(not row["events"] and moves(h, row["answer"]) == (decode(row["window"][-1][1]),),
          "unexpected ordinary search or reply mismatch")
    return dict(row, pos=h)


def handshake(actor, stock, h, answer):
    """Use the exact retained candidate board, not just two freshly supplied BOARDs."""
    extra = moves(h, answer)
    before = h+extra
    if len(extra) == 2:
        other = stock.ask(swap(before), depth=6)
        reply = moves(before, other["answer"])
    else:
        other = regular(stock, before, 6)
        reply = moves(before, other["answer"])
        check(len(reply) == 1, "ordinary opponent must play")
    # If stock took Black by SWAP at five, the giver places W6 from its
    # retained board. Otherwise it receives the opponent's actual last move.
    cmd = "TURN %d,%d" % reply[0] if reply else "YXNBEST 1"
    actual = actor.ask(cmd, depth=6, ms=0, retained=True)
    cold = regular(actor, before+reply, 6)
    check(not actual["events"] and actual["window"] == cold["window"]
          and actual["answer"] == cold["answer"], "wrong retained-board continuation")
    return dict(opponent=other, command=cmd, retained=actual, cold=cold,
                depth=6, checked_against_fresh_board=True)


def paired(i, h, lab, actor, stock, seen):
    base = lab.ask(swap(h))
    actor.send("INFO swap2_reply 0")
    off = actor.ask(swap(h))
    actor.send("INFO swap2_reply 1")
    on = actor.ask(swap(h))
    _, _, pair = direct_policy(h, DEPTH, base["window"])
    confirm = regular(lab, h + tuple(map(decode, pair)), DEPTH-2) if pair else None
    kind = validate(h, base, off, on, confirm)
    row = dict(t="paired", index=i, h=h, base=base, off=off, on=on, confirm=confirm,
               kind=kind, judge={})
    if kind not in seen or i == 48:  # first direct H5, even if the action recurs
        row["handoff"] = handshake(actor, stock, h, on["answer"])
        seen.add(kind)
    if base["answer"] != on["answer"]:
        for role in ("base", "on"):
            pos, depth = judge_target(h, row[role]["answer"])
            row["judge"][role] = regular(stock, pos, depth)
    return row


def extras(pool, actor, lab, stock, emit, seen):
    # Branch coverage only. Never append examples to the fixed effect series.
    for i, h in enumerate(fixtures(pool, coverage=True)):
        if "offer" in seen:
            break
        q = actor.ask(swap(h, tagged=False))
        _, _, pair = direct_policy(h, DEPTH, q["window"])
        confirm = regular(lab, h + tuple(map(decode, pair)), DEPTH-2) if pair else None
        kind = validate_action(h, q, confirm)
        row = dict(t="coverage", index=i, h=h, on=q, confirm=confirm, kind=kind)
        if kind == "offer":
            row["handoff"] = handshake(actor, stock, h, q["answer"])
            seen.add("offer")
        emit(row)


def edge_checks(actor, sample, pool):
    empty = actor.ask(swap(), empty=True)
    check(tuple(map(coord, empty.split())) in pool, "initial book changed")
    h = sample[0]
    untagged = actor.ask(swap(h, tagged=False))
    tagged = actor.ask(swap(h))
    check(untagged["answer"] == tagged["answer"] and untagged["window"] == tagged["window"],
          "tag encoding affects policy")
    rejected = []
    for command in ("SWAP2BOARD\n7,7\nDONE", "SWAP2BOARD\n3,3\n2,2\n3,3\nDONE",
                    "SWAP2BOARD\n3,3,1\n2,2,1\n1,1,2\nDONE",
                    "SWAP2BOARD\n0,0\n1,1,2\n2,2\nDONE",
                    "SWAP2BOARD\n99,99\n4,4\n2,2\nDONE",
                    "INFO rule 6\n"+swap(h)):
        rejected.append(actor.ask(command, reject=True))
    actor.send("INFO rule 1")
    timed = []
    for pos in (sample[0], sample[48]):
        q = actor.ask(swap(pos), depth=99, ms=350, wall=500, variable=True)
        moves(pos, q["answer"])
        timed.append(q)
    stopped = actor.ask(swap(h), depth=99, ms=5000, wall=1500, interrupt=True, variable=True)
    check(len(moves(h, stopped["answer"])) <= 1 and stopped["events"][-1][2] == "stopped",
          "interruption committed a speculative answer")
    after_stop = actor.ask(swap(h))
    check(after_stop["answer"] == tagged["answer"], "state did not recover after STOP")
    return dict(t="edge", unranked=empty, rejected=rejected, timed=timed, stopped=stopped,
                tagged=tagged, untagged=untagged, after_stop=after_stop)


def profile(candidate_hash):
    known = {Path(name).name: pin for name, pin in FILES.items()}
    assets = {name: known[name] for name in ("config.toml", "model210901.bin", STANDARD_WEIGHT)}
    patch = Path(__file__).resolve().parents[1]/"patches/swap2-reply.patch"
    return dict(t="profile", mode="swap2-reply-v1", games=0, qualification=False,
                direct_depth=DEPTH, judge_depth=JUDGE, secondary_depth=JUDGE-1,
                count=COUNT, coverage_cap=EXTRA_CAP, threads=1, strength=100,
                rule=1, hash_kib=HASH_KIB, stock=STOCK, lab=LAB1,
                candidate=candidate_hash, assets=assets, book=BOOK_HASH, patch=digest(patch))


def run(args):
    source, runtime = args.source.resolve(), args.runtime.resolve()
    stock, lab, candidate = [p.resolve(strict=True) for p in (args.stock, args.lab, args.candidate)]
    assets = hashes(runtime)
    known = {Path(name).name: pin for name, pin in FILES.items()}
    check(all(known[k] == v for k, v in assets.items()), "wrong weights or config")
    check(digest(stock) == STOCK and digest(lab) == LAB1 and digest(candidate) not in (STOCK, LAB1),
          "unexpected engine inputs")
    pool = book(source)
    sample, seen = fixtures(pool), set()
    manifest = profile(digest(candidate))
    with args.output.open("x", encoding="utf-8") as out, ExitStack() as stack:
        def emit(row):
            print(json.dumps(row, sort_keys=True, separators=(",", ":")), file=out, flush=True)
        emit(manifest)
        referee, control, actor = [stack.enter_context(Actor(p, runtime)) for p in (stock, lab, candidate)]
        check("Swap2Reply-v1" in actor.identity and "Gomoku-Lab 1" in control.identity,
              "unrecognized candidate")
        referee.setup()
        control.setup()
        actor.setup(True)
        rows = []
        for i, h in enumerate(sample):
            row = paired(i, h, control, actor, referee, seen)
            emit(row)
            rows.append(row)
        extras(pool, actor, control, referee, emit, seen)
        emit(edge_checks(actor, sample, pool))
        summary = dict(t="result", kinds=sorted(seen), games=0, qualification=False, **compare(rows))
    # No final result line until every engine exits cleanly.
    with args.output.open("a", encoding="utf-8") as out:
        print(json.dumps(summary, sort_keys=True, separators=(",", ":")), file=out)
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("stock", "lab", "candidate", "runtime", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source", type=Path, default=ROOT/"Rapfi/search/opening.cpp")
    run(parser.parse_args())
