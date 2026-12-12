#!/usr/bin/env python3
"""Diagnostic only: one Rapfi Standard proposer, two explicitly external Caro policies.

A probe gives both actors one turn on each identical position, never a game.
A pair plays to the actual Caro terminal, then exchanges colors. Both use
fresh processes of the same binary. There is intentionally no acceptance mode.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import sys
import tempfile

import caro_adapter as caro
import rapfi_match as wire
import verify_rapfi as check

need = wire.need
ROLES = wire.ROLES


def classify(history, xy, side):
    """Independent maximal-run check; no bit windows or Standard result."""
    x, y = check.point(xy)
    grid = {tuple(p): 1 + i % 2 for i, p in enumerate(history)}
    need((x, y) not in grid, "occupied point")
    won = capped = overline = False
    for dx, dy in check.AXES:
        count = 1
        caps = 0
        for sign in (-1, 1):
            a, b = x + sign * dx, y + sign * dy
            while grid.get((a, b)) == side:
                count += 1
                a += sign * dx
                b += sign * dy
            caps += grid.get((a, b)) == 3 - side
        won |= count == 5 and caps < 2
        capped |= count == 5 and caps == 2
        overline |= count > 5
    return dict(win=won, capped_five=capped, overline=overline)


def fixtures(spec, mode):
    check.fields(spec, rule=caro.RULE, size=15)
    need(set(spec) == {"rule", "size", "openings"}, "unknown fixture field")
    entries = spec["openings"]
    need(mode in ("probe", "pair") and type(entries) is list and
         1 <= len(entries) <= (16 if mode == "probe" else 5), "unsupported fixture count")
    ids, boards = set(), set()
    for entry in entries:
        need(type(entry) is dict and set(entry) == {"id", "moves"}, "bad fixture")
        name, moves = entry["id"], entry["moves"]
        need(type(name) is str and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", name)
             and name not in ids, "bad or duplicate fixture id")
        caro.position(moves)
        for i, p in enumerate(moves):
            need(not classify(moves[:i], p, 1 + i % 2)["win"], "terminal fixture")
        key = wire.canonical(moves)
        need(key not in boards, "repeated board up to symmetry")
        ids.add(name)
        boards.add(key)
    return entries


def settings(a):
    need(sys.platform == "linux", "Linux required")
    cpus = sorted(os.sched_getaffinity(0))
    need(1 <= a.threads <= min(256, len(cpus)), "invalid thread count")
    need(1_024 <= a.hash_kib <= 2**20, "invalid hash budget")
    need(10 <= a.turn_ms <= 20_000 and 0 <= a.margin_ms < a.turn_ms, "invalid clock")
    assets = {p: wire.filehash(a.config_dir / p) for p in (*wire.PINNED, wire.MODEL)}
    need(all(assets[k] == h for k, h in wire.PINNED.items())
         and assets[wire.MODEL] in wire.CLASSICAL.values(), "unverified assets")
    digest = wire.filehash(a.engine)
    return dict(schema=1, rule="standard", assets=assets, strength=100, pondering=False,
                baseline_sha256=digest, candidate_sha256=digest, cpus=cpus, threads=a.threads,
                hash_kib=a.hash_kib, turn_ms=a.turn_ms, engine_ms=a.turn_ms - a.margin_ms)


def sources():
    files = [__file__, caro.__file__, wire.__file__, wire.renju_referee.__file__, check.__file__]
    return {Path(p).name: wire.filehash(Path(p)) for p in files}


def schedule(header):
    for entry in fixtures(header["fixtures"], header["mode"]):
        for color in ((None,) if header["mode"] == "probe" else (1, 2)):
            yield dict(t="case", opening_id=entry["id"], candidate_color=color), entry["moves"]


def take(actor, history, policy):
    # Include serialization, the transport's synchronization fence, and the
    # advisory policy in the hard external budget. No fallback on bad input.
    start = wire.now()
    command = wire.decision(history, first=True)
    raw = dict(t="move", **actor.move(command))
    choice = caro.decide(history, raw["xy"], policy)
    side = 1 + len(history) % 2
    need(check.exact(classify(history, choice["xy"], side), choice["placed"]),
         "independent Caro referee disagrees")
    stop = wire.now()
    need(stop - start <= actor.m["turn_ms"] * wire.NS, "adapter timeout")
    return dict(t="turn", role=actor.role, ply=len(history) + 1, color=side,
                command=command, start_ns=start, stop_ns=stop, raw=raw, choice=choice)


def inspect_turn(row, history, role, header, previous):
    m = header["proposer"]
    side = 1 + len(history) % 2
    check.fields(row, t="turn", role=role, ply=len(history)+1, color=side,
                 command=check.next_command(history, True))
    start, stop = row["start_ns"], row["stop_ns"]
    need(type(start) is int and type(stop) is int and previous <= start < stop
         and stop - start <= m["turn_ms"] * wire.NS, "adapter clock")
    raw = row["raw"]
    point = list(check.check_move(raw, {}, start, m["turn_ms"]))
    need(raw["read_ns"] <= stop, "proposal after selection")
    expected = caro.decide(history, point, header["policies"][role])
    need(check.exact(row["choice"], expected), "changed Caro decision")
    check.fields(expected, placed=classify(history, expected["xy"], side),
                 proposal_self=classify(history, point, side),
                 proposal_opponent=classify(history, point, 3-side))
    return expected


def play_case(root, header, case, opening, log):
    m = header["proposer"]
    wire.check_stage(root, m)
    wire.append(log, case)
    actors = {}
    try:
        for role in ROLES:
            actors[role] = wire.Engine(root, role, m)
            setup = actors[role].setup()
            check.setup(setup, role, m)
            wire.append(log, setup)
        history = list(opening)
        for i in range(2 if header["mode"] == "probe" else 225 - len(opening)):
            color = 1 + len(history) % 2
            role = (ROLES[i] if header["mode"] == "probe" else
                    "candidate" if case["candidate_color"] == color else "baseline")
            row = take(actors[role], history, header["policies"][role])
            wire.append(log, row)
            if header["mode"] == "pair":
                history.append(row["choice"]["xy"])
                if row["choice"]["placed"]["win"]:
                    break
    finally:
        # Try every close even if another process failed.
        failures = []
        for role, actor in actors.items():
            try:
                end = actor.close()
                wire.append(log, end)
                check.fields(end, clean=True, exit=0, stderr_sha256=wire.EMPTY)
            except Exception as exc:
                failures.append(f"{role}: {type(exc).__name__}")
        if failures:
            raise ValueError("unclean shutdown: " + ", ".join(failures))
    wire.check_stage(root, m)
    wire.append(log, {"t": "end-case"})


def audit(path):
    """Replay the journal. Timing and protocol are checked, not provenance."""
    raw = check.read(path, cap=32 << 20)
    need(raw.endswith(b"\n"), "torn log")
    rows = iter(check.parse(x) for x in raw[:-1].split(b"\n"))

    def read():
        row = next(rows, None)
        need(row is not None, "truncated log")
        return row

    header = read()
    check.fields(header, t="caro-adapter-v1", rule=caro.RULE, qualified=False,
                 native_caro=False, code=sources())
    need(header["mode"] in ("probe", "pair"), "diagnostic modes only")
    policies = header["policies"]
    need(type(policies) is dict and set(policies) == set(ROLES)
         and policies["baseline"] == "forced" and policies["candidate"] in caro.POLICIES,
         "unknown actor")
    m = header["proposer"]
    check.fields(m, schema=1, rule="standard", pondering=False, strength=100)
    need(check.is_sha(m["baseline_sha256"]) and m["baseline_sha256"] == m["candidate_sha256"],
         "proposer identity mismatch")
    check.fields(m["assets"], **check.FIXED_ASSETS)
    need(set(m["assets"]) == check.ASSETS and m["assets"][wire.MODEL] in check.MODEL_VERSIONS,
         "bad model inventory")
    need(all(type(m[k]) is int for k in ("turn_ms", "engine_ms", "threads", "hash_kib"))
         and 1 <= m["engine_ms"] <= m["turn_ms"] <= 20_000 and m["turn_ms"] >= 10
         and type(m["cpus"]) is list and all(type(i) is int and i >= 0 for i in m["cpus"])
         and len(m["cpus"]) == len(set(m["cpus"]))
         and 1 <= m["threads"] <= min(256, len(m["cpus"])) and 1024 <= m["hash_kib"] <= 2**20,
         "bad proposer configuration")
    results, changes, identities = [], Counter(), set()
    turns = last = peak = 0
    for case, opening in schedule(header):
        need(check.exact(read(), case), "case order or color")
        for role in ROLES:
            identities.add(check.setup(read(), role, m))
        need(len(identities) == 1, "different proposer identities")
        history = list(opening)
        for i in range(2 if header["mode"] == "probe" else 225 - len(opening)):
            color = 1 + len(history) % 2
            role = (ROLES[i] if header["mode"] == "probe" else
                    "candidate" if case["candidate_color"] == color else "baseline")
            row = read()
            choice = inspect_turn(row, history, role, header, last)
            last = row["stop_ns"]
            peak = max(peak, last - row["start_ns"])
            turns += 1
            if choice["override"]:
                changes[role + ":" + choice["reason"]] += 1
            if header["mode"] == "pair":
                history.append(choice["xy"])
                if choice["placed"]["win"]:
                    results.append("win" if role == "candidate" else "loss")
                    break
        else:
            if header["mode"] == "pair":
                need(len(history) == 225, "premature draw")
                results.append("draw")
        for role in ROLES:
            check.fields(read(), t="close", role=role, clean=True, exit=0, stderr_sha256=wire.EMPTY)
        need(read() == {"t": "end-case"}, "missing closure")
    need(read() == {"t": "complete"} and next(rows, None) is None, "extraneous records")
    return dict(rule=caro.RULE, mode=header["mode"], native_caro=False, qualified=False,
                games=len(results), candidate_results=results, turns=turns, overrides=dict(changes),
                peak_ns=peak, log_sha256=check.digest(raw))


def collect(a):
    backend = settings(a)
    spec = check.parse(check.read(a.openings, 1 << 20))
    fixtures(spec, a.mode)
    header = dict(t="caro-adapter-v1", native_caro=False, qualified=False, rule=caro.RULE,
                  mode=a.mode, fixtures=spec, proposer=backend, code=sources(),
                  policies={"baseline": "forced", "candidate": a.candidate_policy})
    a.baseline = a.candidate = a.engine
    with a.output.open("xb") as log:
        wire.append(log, header)
        with tempfile.TemporaryDirectory(dir=a.output.parent, prefix=".caro-stage-") as tmp:
            root = Path(tmp)
            wire.stage(root, a, backend)
            for case, opening in schedule(header):
                play_case(root, header, case, opening, log)
        wire.append(log, {"t": "complete"})
    return audit(a.output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_subparsers(dest="mode", required=True)
    modes.add_parser("verify").add_argument("log", type=Path)
    for mode in ("probe", "pair"):
        q = modes.add_parser(mode)
        for arg in ("engine", "config-dir", "openings", "output"):
            q.add_argument("--" + arg, type=Path, required=True)
        q.add_argument("--candidate-policy", choices=caro.POLICIES, default="fork3")
        q.add_argument("--threads", type=int, default=1)
        q.add_argument("--turn-ms", type=int, default=500)
        q.add_argument("--margin-ms", type=int, default=150)
        q.add_argument("--hash-kib", type=int, default=131072)
    a = p.parse_args()
    try:
        summary = audit(a.log) if a.mode == "verify" else collect(a)
        print(json.dumps(summary, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError, IndexError, RecursionError) as exc:
        print("Caro diagnostic refused:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
