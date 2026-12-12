#!/usr/bin/env python3
"""Opt-in native Swap2 Reply-v2: stock-only design, then bounded response probes. Zero games."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
from time import monotonic

from check_pro import STANDARD_WEIGHT, check, digest, position
from check_swap2_native import swap
from check_swap2_reply import (LAB1, STOCK, Actor, Capture, edge_checks, handshake, regular)
from grade_swap2_native import BOOK_HASH, HASH_KIB, ROOT, book, hashes
from prepare_networks import FILES
from swap2_reply_policy import DEPTH, JUDGE, decode, judge_target, moves
from swap2_reply2_policy import (BUDGET, CAP, GENERATE, H3, MIX, PER, WHITE, Design, audit,
                                 coords, price_action, result, schedule, side)
from verify_swap2_reply import canonical

HERE = Path(__file__).resolve().parents[1]
REG = HERE / "analysis/swap2-reply-v2/registration"
SEED_CAP, RUN_CAP = 180, 300


def profile(candidate_hash=None, seed_hash=None):
    f = REG / "SHA256SUMS"
    for line in f.read_text().splitlines():
        pin, name = line.split("  ")
        local = HERE/name
        if not local.is_file() and name.startswith("tools/"):
            local = ROOT/name
        check(digest(local) == pin, "source changed since registration: " + name)
    known = {Path(k).name:v for k,v in FILES.items()}
    assets = {k:known[k] for k in ("config.toml","model210901.bin",STANDARD_WEIGHT)}
    return dict(t="profile", mode="swap2-reply-v2", phase="screen" if candidate_hash else "prepare",
                games=0, qualification=False, preregistration=digest(f), book=BOOK_HASH,
                stock=STOCK, lab=LAB1 if candidate_hash else None, candidate=candidate_hash,
                seeds=seed_hash, assets=assets, hash_kib=HASH_KIB, threads=1, strength=100,
                rule=1, direct=DEPTH, judge=JUDGE, budget_ms=BUDGET,
                geometry=PER, stock_balanced=PER, coverage_cap=CAP)


class StageTap(Capture):
    hook = None

    def put(self, line, *a, **kw):
        if self.hook and line and line.startswith("MESSAGE SWAP2_START lock "):
            notify, self.hook = self.hook, None
            notify()
        return super().put(line, *a, **kw)


class Receiver(Actor):
    def __init__(self, path, runtime):
        super().__init__(path, runtime)
        self.lines = StageTap()


def balanced(engine, h, depth):
    q = engine.ask(position(h, "YXBALANCEONE 0"), depth=depth, ms=0)
    check(not q["events"] and moves(h, q["answer"]) == (decode(q["window"][-1][1]),),
          "balance-one wire disagreement")
    return dict(q, pos=h)


def make_row(g, i, design, stock):
    h = design.prefix(g, i)
    generation = []
    if g != MIX[0]:
        steps = ("B3", "W4", "B5") if g == MIX[1] and i >= H3 else ("B3",)
        for step in steps:
            q = regular(stock, h, WHITE) if step == "W4" else balanced(stock, h, GENERATE)
            generation.append(q)
            h += moves(h, q["answer"])
    design.include(h)
    return dict(t="input", group=g, index=i, h=h, generation=generation)


def prepare(args, pool, emit, end):
    design = Design(pool)
    with Actor(args.stock, args.runtime) as stock:
        stock.setup()
        for group, i in schedule():
            check(monotonic() < end, "design deadline")
            emit(make_row(group, i, design, stock))
    return dict(t="sealed", primary=2*PER, coverage=CAP, games=0)


def decision(seed, lab, actor, stock, seen, colors):
    group, i, h = seed["group"], seed["index"], coords(seed["h"])
    row = dict(t="observation", group=group, index=i, h=h, ref={}, judge={})
    if group != "coverage":
        row["base"] = lab.ask(swap(h))
        actor.send("INFO swap2_reply 0")
        row["off"] = actor.ask(swap(h))
        actor.send("INFO swap2_reply 2")
    on = row["on"] = actor.ask(swap(h, tagged=group != "coverage"))
    if "base" in row:
        base, off = row["base"], row["off"]
        check(base["answer"] == off["answer"] and not base["events"] and not off["events"]
              and base["window"] == off["window"] == on["window"], "native or disabled drift")

    def independent(key, position, d):
        probe = balanced if key == "balance" else regular
        row["ref"][key] = probe(lab, position, d)
        return row["ref"][key]

    kind, _ = price_action(h, on, independent)
    row["kind"] = kind
    if kind != "offer":
        row["owner"] = side(h, on["answer"], None)
    if kind == "offer" or (group in MIX and (len(h),kind) not in seen):
        follow = row["handoff"] = handshake(actor, stock, h, on["answer"])
        owner = row["owner"] = side(h, on["answer"], follow["opponent"]["answer"])
        if kind == "offer" and group != "familiar":
            colors.add(owner["final_color"])
        if group in MIX:
            seen.add((len(h),kind))
    if group in MIX and row["base"]["answer"] != on["answer"]:
        for who in ("base","on"):
            pos, d = judge_target(h, row[who]["answer"])
            row["judge"][who] = regular(stock, pos, d)
    return row


def interrupt_lock(actor, item):
    """Separate non-scoring STOP injection. A race is logged, never retried."""
    if item is None:
        return None
    h = coords(item["h"])
    actor.lines.hook = lambda: actor.send("STOP")
    row = actor.ask(swap(h), wall=1500)
    check(actor.lines.hook is None, "lock marker missing in interruption probe")
    stopped = row["events"][-1][2] == "stopped"
    return dict(group=item["group"], index=item["index"], on=row, stopped=stopped)


def screen(args, pool, emit, end):
    from verify_swap2_reply2 import load_seeds
    seeds = load_seeds(args.seeds, pool, args.seed_sha256)
    check(digest(args.lab) == LAB1 and digest(args.candidate) == args.candidate_sha256
          and args.candidate_sha256 not in (STOCK, LAB1), "wrong engine input")
    primary, anchors, coverage = [], [], []
    seen, colors = set(), set()
    first_lock = None
    with ExitStack() as stack:
        stock, lab = [stack.enter_context(Actor(p, args.runtime)) for p in (args.stock, args.lab)]
        actor = stack.enter_context(Receiver(args.candidate, args.runtime))
        check("Swap2Reply-v2" in actor.identity and "Gomoku-Lab 1" in lab.identity, "wrong build")
        stock.setup()
        lab.setup()
        actor.setup(2)
        familiar = [dict(group="familiar", index=i, h=h) for i,h in enumerate(pool)]
        for item in seeds[:2*PER]+familiar+seeds[2*PER:]:
            check(monotonic() < end, "probe deadline")
            group = item["group"]
            if group == "coverage" and len(colors) == 2:
                break
            row = decision(item, lab, actor, stock, seen, colors)
            emit(row)
            target = primary if group in MIX else anchors if group == "familiar" else coverage
            target.append(row)
            if first_lock is None and audit(row["on"]["window"]):
                first_lock = row
        sample = sorted([r["h"] for r in primary], key=len)
        emit(dict(t="interrupt", trial=interrupt_lock(actor, first_lock)))
        emit(edge_checks(actor, sample, pool))
    return result(primary, anchors, coverage, colors)


def run(args):
    preparing = args.mode == "prepare"
    start = monotonic()
    end = start + (SEED_CAP if preparing else RUN_CAP)
    header = profile(None if preparing else args.candidate_sha256,
                     None if preparing else args.seed_sha256)
    args.runtime, args.stock = args.runtime.resolve(), args.stock.resolve()
    if not preparing:
        args.candidate, args.lab = args.candidate.resolve(), args.lab.resolve()
    check(digest(args.stock) == STOCK and hashes(args.runtime) == header["assets"], "stock assets")
    pool = book(args.source)
    with args.output.open("xb") as file:
        def emit(row):
            file.write((canonical(row)+"\n").encode())
            file.flush()
        emit(header)
        last = (prepare if preparing else screen)(args, pool, emit, end)
        check(monotonic() < end, "step wall exceeded")
        emit(last)
    print(canonical(dict(last, sha256=digest(args.output))))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_subparsers(required=True, dest="mode")
    for name in ("prepare", "screen"):
        command = modes.add_parser(name)
        command.add_argument("--source", type=Path, default=ROOT/"Rapfi/search/opening.cpp")
        for field in ["stock","runtime","output"]+(["lab","candidate","seeds"] if name=="screen" else []):
            command.add_argument("--"+field, type=Path, required=True)
        if name == "screen":
            command.add_argument("--candidate-sha256", required=True)
            command.add_argument("--seed-sha256", required=True)
    run(p.parse_args())
