#!/usr/bin/env python3
"""Two independent Rapfi processes + one shared opening policy, through Black 7.

Not a native tournament profile, paired match or win-rate measurement.
"""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
from queue import Empty
import re
import subprocess

from renju_multipv import (ABOUT, ASSETS, DEPTH, HASH_KIB, MS, Engine, evaluate,
                           now, verify_runtime)
from renju_policy import (POLICY, RULES, W4_WIDTH, Y_MENU, apply, board_ok, check,
                          decide, fresh, number, placements, snapshot)


def pack(data):
    return json.dumps(data, allow_nan=False, sort_keys=True, separators=(",", ":"))


def load(path):
    def unique(pairs):
        out = dict(pairs)
        check(len(out) == len(pairs), "duplicate JSON key")
        return out

    check(path.stat().st_size <= 2_000_000, "record exceeds 2 MB")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def metadata(rule, seat, budget, engines):
    check(rule in RULES and seat in ("A", "B"), "bad opening or candidate seat")
    check(type(budget) is int and 1 <= budget <= 20_000, "invalid shared clock")
    check(isinstance(engines, dict) and set(engines) == {"A", "B"}, "need two seats")
    for who, engine in engines.items():
        check(set(engine) == {"role", "sha256", "about"}
              and engine["role"] == ("candidate" if who == seat else "baseline")
              and re.fullmatch("[0-9a-f]{64}", engine["sha256"])
              and ABOUT.fullmatch(engine["about"]), "inconsistent seat identity")
    check(engines["A"]["sha256"] != engines["B"]["sha256"], "need different binaries")
    return dict(schema=1, kind="Rapfi + shared opening adapter", policy=POLICY,
                rule=rule, games=0, qualification=False, candidate_seat=seat,
                engines=engines, assets=ASSETS, budget_ms=budget,
                settings=dict(size=15, rule_id=4, threads=1, strength=100, depth=DEPTH,
                              hash_kib=HASH_KIB, w4_width=W4_WIDTH, yamaguchi_max=Y_MENU,
                              database=False, pondering=False, caution=[5, 3]))


def advance(state, ranks):
    """One clock even for keep+place / select+place / keep+offer."""
    if state.actor is not None:
        actions, rationale = decide(state, ranks)
        after = apply(state, actions)
        check(after.actor != state.actor, "split actor clock")
    else:
        stones = placements(state)
        check(len(stones) == 6, "premature handoff")
        h = tuple((x, y) for x, y, c in stones)
        (p, value), = ranks(h, None, 1)
        board_ok(stones + ((*p, 1),))
        actions, rationale, after = [("B7", p)], {"black": value}, None
    return actions, rationale, after


def event_header(state):
    return {"actor": state.actor or state.black, "before": snapshot(state)}


def key(h, limit, count):
    return [[number(p) for p in h], limit, count]


def live_event(state, proc, budget):
    ev = event_header(state)
    handoff, queries = state.actor is None, []
    start = now()
    end = start + budget*MS

    def ranks(h, limit, count):
        qstart = now()
        check(qstart < end, "opening decision timeout")
        result = proc.query(h, limit, count, handoff, end)
        values = evaluate(h, limit, count, result)
        queries.append([key(h, limit, count), result, now()-qstart])
        check(now() <= end, "opening query timeout")
        return values

    actions, rationale, after = advance(state, ranks)
    elapsed = now() - start
    check(0 < elapsed <= budget*MS, "aggregate opening action time exceeded")
    return dict(ev, queries=queries, actions=actions, rationale=rationale, ns=elapsed), after


def replay_event(state, ev, budget):
    """Recompute searches requested, signs, policy, declarations, ownership and legality."""
    check(isinstance(ev, dict) and set(ev) == {
        "actor", "before", "queries", "actions", "rationale", "ns"}, "bad event shape")
    check(pack({k: ev[k] for k in ("actor", "before")}) == pack(event_header(state)),
          "wrong actor, phase, offers or position")
    check(type(ev["ns"]) is int and 0 < ev["ns"] <= budget*MS, "wrong action clock")
    queries, used, total = ev["queries"], 0, 0
    check(isinstance(queries, list), "missing queries")

    def ranks(h, limit, count):
        nonlocal used, total
        check(used < len(queries), "missing evidence for policy decision")
        query = queries[used]
        used += 1
        check(isinstance(query, list) and len(query) == 3 and
              pack(query[0]) == pack(key(h, limit, count)), "wrong position/region/width")
        _, result, ns = query
        check(type(ns) is int and ns > 0, "invalid search time")
        total += ns
        return evaluate(h, limit, count, result)

    actions, rationale, after = advance(state, ranks)
    check(used == len(queries) and total <= ev["ns"], "extra evidence or impossible clock")
    check(pack(ev["actions"]) == pack(actions) and pack(ev["rationale"]) == pack(rationale),
          "policy or move mismatch")
    return after


def settlement(state, seat):
    return dict(black=state.black, white=state.white,
                candidate_color="black" if state.black == seat else "white",
                board=placements(state))


def audit(record):
    check(isinstance(record, dict), "record object required")
    rule, seat, budget = record["rule"], record["candidate_seat"], record["budget_ms"]
    meta = metadata(rule, seat, budget, record["engines"])
    check(set(record) == set(meta) | {"events", "handoff"}
          and pack({k: record[k] for k in meta}) == pack(meta), "incorrect receipt profile")
    state, events = fresh(rule), record["events"]
    check(isinstance(events, list) and 5 <= len(events) <= 12, "missing or excessive actions")
    for i, ev in enumerate(events):
        if state.actor is None:
            check(i == len(events)-1 and pack(record["handoff"]) == pack(settlement(state, seat)),
                  "invalid handoff or trailing data")
        state = replay_event(state, ev, budget)
    check(state is None, "missing live black seventh")
    return dict(rule=rule, seat=seat, candidate_color=record["handoff"]["candidate_color"],
                actions=len(events), queries=sum(len(ev["queries"]) for ev in events),
                max_action_ms=round(max(ev["ns"] for ev in events)/MS, 3),
                black7=events[-1]["actions"][0][1], games=0, qualification=False)


def run(rule, seat, budget, candidate, baseline, runtime):
    check(rule in RULES and seat in ("A", "B") and type(budget) is int and 1 <= budget <= 20_000,
          "invalid diagnostic profile")
    verify_runtime(runtime)
    with ExitStack() as stack:
        programs = {s: stack.enter_context(Engine(candidate if seat == s else baseline, runtime))
                    for s in ("A", "B")}
        ids = {s: dict(role="candidate" if seat == s else "baseline", sha256=p.sha,
                       about=p.about) for s, p in programs.items()}
        record = metadata(rule, seat, budget, ids)
        state, events = fresh(rule), []
        while state is not None:
            check(len(events) < 12, "non-terminating negotiation")
            if state.actor is None:
                record["handoff"] = settlement(state, seat)
            ev, state = live_event(state, programs[state.actor or state.black], budget)
            events.append(ev)
        record["events"] = events
    verify_runtime(runtime)
    audit(record)
    return record


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run")
    r.add_argument("--rule", choices=RULES, required=True)
    r.add_argument("--candidate-seat", choices=("A", "B"), required=True)
    r.add_argument("--budget-ms", type=int, default=20_000)
    for arg in ("candidate", "baseline", "runtime", "output"):
        r.add_argument("--" + arg, type=Path, required=True)
    sub.add_parser("verify").add_argument("file", type=Path, nargs="+")
    a = p.parse_args()
    try:
        if a.command == "run":
            check(not a.output.exists() and not a.output.is_symlink(), "choose an unused output")
            record = run(a.rule, a.candidate_seat, a.budget_ms, a.candidate, a.baseline, a.runtime)
            with a.output.open("x", encoding="utf-8", newline="\n") as f:
                f.write(pack(record) + "\n")
            paths = [a.output]
        else:
            paths = a.file
        for path in paths:
            print(pack(audit(load(path))))
    except (OSError, ValueError, KeyError, TypeError, IndexError, Empty, subprocess.TimeoutExpired) as e:
        p.exit(2, "Invalid opening diagnostic: " + (str(e) or "protocol timeout") + "\n")


if __name__ == "__main__":
    main()
