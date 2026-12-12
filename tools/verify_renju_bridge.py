#!/usr/bin/env python3
"""Offline verifier for negotiated Renju smoke games; never grants qualification."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from importlib.util import find_spec
import json
from pathlib import Path
import sys

import renju_negotiate as opening
import verify_renju_match as ordinary
import verify_rapfi as wire
from audit_renju_screen import DEV_ASSETS, STOCK, canonical, shape
from renju_policy import POLICY, RULES, fresh
from renju_trace import packed
from verify_rapfi import digest, exact, fields, is_sha, read, require

MODE = "renju-negotiated-adapter-smoke-v1"
LAB1 = "6600175b328f9b3cec60ef4f399b29545da3473c939dbd1f24524647e649d52b"
BUILDS = dict(baseline_sha256=STOCK, candidate_sha256=LAB1)
BUDGET_MS = 20_000
ORDINARY = dict(turn_ms=500, margin_ms=150, engine_ms=350, threads=2,
                hash_kib=131072, strength=100, pondering=False)
SEATS = ("A", "B")
TOOLS = ("prepare_networks", "rapfi_match", "renju_referee", "verify_rapfi",
         "screen_renju", "rapfi_renju_match", "verify_renju_match", "audit_renju_screen",
         "renju_trace", "renju_openings", "taraguchi", "renju_policy", "renju_multipv",
         "renju_negotiate", "renju_bridge", "verify_renju_bridge")
CONTENTS = {"opening.jsonl": 4 << 20, "handoff.json": 1 << 20,
            "ordinary.jsonl": 64 << 20, "status.json": 8192}
STAGES = ("opening", "binding", "ordinary", "review", "complete")


def pins():
    """Hash the actual modules on this import path, including both verifiers."""
    hashes = {}
    for name in TOOLS:
        spec = find_spec(name)
        require(spec and spec.origin and Path(spec.origin).name == name + ".py",
                "missing bridge dependency: " + name)
        hashes[name + ".py"] = digest(read(Path(spec.origin)))
    fields(hashes, **ordinary.CODE)
    return hashes


def protocol(rule):
    """The reviewable static protocol never contains a seed, fixture or result."""
    require(rule in RULES, "unrecognized opening rule")
    path = Path(__file__).resolve().parents[1]/"protocols"/"renju-bridge"/(rule+".json")
    raw = read(path, 16 << 10)
    fixed = dict(rule=rule, mode=MODE, native=False, qualification=False,
                 candidate_seats=list(SEATS), paired_colors_required=False, fail_stop=True,
                 size=15, rule_id=4, assets=DEV_ASSETS, adapter=POLICY, action_ms=BUDGET_MS,
                 opening=dict(threads=1, depth=opening.DEPTH, hash_kib=opening.HASH_KIB,
                              strength=100, pondering=False, database=False, last_ply=6),
                 ordinary=ORDINARY, post_opening_first_ply=7, affinity_size=2, **BUILDS)
    require(exact(wire.parse(raw), fixed), "static protocol differs from this diagnostic")
    return digest(raw)


def utc_stamp(text):
    require(isinstance(text, str) and datetime.fromisoformat(text).utcoffset() == timedelta(0),
            "UTC timestamp required")


def registration(rule, cpus, nonce, created_utc):
    require(rule in RULES and is_sha(nonce), "invalid opening or registration nonce")
    utc_stamp(created_utc)
    require(type(cpus) is list and len(cpus) == 2 and cpus == sorted(set(cpus))
            and all(type(c) is int and c >= 0 for c in cpus), "assign exactly two CPU IDs")
    require(all(DEV_ASSETS[k] == value for k, value in opening.ASSETS.items()),
            "opening and ordinary assets differ")
    return dict(mode=MODE, rule=rule, protocol_sha256=protocol(rule), cpus=cpus,
                created_utc=created_utc, nonce=nonce,
                adapter=POLICY, candidate_seats=list(SEATS), native=False, qualification=False,
                roles="both engines + same external adapter", fail_stop=True,
                action_ms=BUDGET_MS, ordinary=ORDINARY, assets=DEV_ASSETS, tools=pins(), **BUILDS)


def load_registration(folder, expected):
    require(folder.is_dir() and not folder.is_symlink(), "expected real run directory")
    raw = read(folder/"registration.json")
    require(is_sha(expected) and digest(raw) == expected, "wrong registration pin")
    reg = canonical(raw)
    require(exact(reg, registration(reg["rule"], reg["cpus"], reg["nonce"], reg["created_utc"])),
            "registration, source or clock mismatch")
    return reg


def role_for(seat, actor):
    require(seat in SEATS and actor in SEATS, "unknown seat")
    return "candidate" if seat == actor else "baseline"


def opening_header(reg, seat):
    require(seat in SEATS, "unexpected seat")
    return dict(t="begin", registration_sha256=digest(packed(reg)),
                candidate_seat=seat, rule=reg["rule"])


def reconstruct(reg, seat, data):
    """Replay only negotiations. The seventh stone must not appear here."""
    require(data.endswith(b"\n") and len(data) <= CONTENTS["opening.jsonl"],
            "truncated or oversized opening")
    rows = [canonical(raw) for raw in data.splitlines(keepends=True)]
    require(7 <= len(rows) <= 14 and exact(rows[0], opening_header(reg, seat)),
            "incorrect negotiation header or transaction count")
    engines = rows[1]["profile"]["engines"]
    profile = opening.metadata(reg["rule"], seat, BUDGET_MS, engines)
    require(exact(rows[1], dict(t="ready", profile=profile)), "changed opening profile")
    identities = {}
    for actor, engine in engines.items():
        role = role_for(seat, actor)
        require(engine["role"] == role and engine["sha256"] == reg[role+"_sha256"],
                "opening engine differs from registration")
        require(("Gomoku-Lab 1" in engine["about"]) == (role == "candidate"),
                "unexpected stock or candidate label")
        identities[role] = engine["about"]
    state = fresh(reg["rule"])
    for row in rows[2:-1]:
        shape(row, "t event")
        require(row["t"] == "decision" and state.actor is not None,
                "extra decision or duplicate black seven")
        state = opening.replay_event(state, row["event"], BUDGET_MS)
    require(state is not None and state.actor is None, "negotiation stopped before W6")
    resolved = opening.settlement(state, seat)
    require(len(resolved["board"]) == 6 and
            packed(rows[-1]) == packed(dict(t="settled", handoff=resolved)),
            "settlement or ownership mismatch")
    return rows[-1]["handoff"], identities


def handoff(reg, seat, data):
    """Create the *only* wire manifest consistent with the witnessed negotiation."""
    final, identities = reconstruct(reg, seat, data)
    moves = [[x, y] for x, y, color in final["board"]]
    reg_hash, op_hash = digest(packed(reg)), digest(data)
    entry = {"id": f"{reg['rule']}-{seat}-{op_hash[:16]}", "moves": moves}
    raw = packed(dict(rule="renju", size=15, openings=[entry]))
    # n is only the schema-3 wire selector, not the seat or the sequence number.
    n = 1 if final["black"] == seat else 2
    m = dict(schema=3, rule="renju", size=15, mode=ordinary.DIAG, openings=[entry],
             openings_sha256=digest(raw), cpus=reg["cpus"], assets=reg["assets"],
             nonce=digest(packed([reg_hash, op_hash, seat])), created_utc=reg["created_utc"],
             semantics=ordinary.SEMANTICS, screen=None, code=ordinary.CODE, **ORDINARY, **BUILDS)
    ordinary.check_manifest(m, raw)
    return dict(mode=MODE, registration_sha256=reg_hash, opening_sha256=op_hash,
                candidate_seat=seat, black_seat=final["black"], white_seat=final["white"],
                candidate_color=final["candidate_color"], position_sha256=digest(packed(moves)),
                wire_game=n, wire=m), identities


def judge(data, binding, identities):
    """Replay all ordinary moves; explicitly require the first physical B7."""
    m, n = binding["wire"], binding["wire_game"]
    result = ordinary.judge_rows(data, m, digest(packed(binding)), n, dict(identities))
    require(result["valid_game_replayed"] and result["result"] in ("win", "loss", "draw"),
            "ordinary transcript did not finish cleanly")
    rows = [canonical(row) for row in data.splitlines(keepends=True)[:7]]
    require(len(rows) == 7, "missing B7")
    fields(rows[1], t="opening", plies=6, position_sha256=binding["position_sha256"])
    owner = role_for(binding["candidate_seat"], binding["black_seat"])
    stones = [tuple(p) for p in m["openings"][0]["moves"]]
    fields(rows[4], t="intent", role=owner, ply=7, color=1, command=wire.next_command(stones, True))
    fields(rows[5], t="move", role=owner, ply=7, color=1)
    fields(rows[6], t="referee", accepted=True, ply=7, color=1, xy=rows[5]["xy"])
    require(result["referee_rows"] == result["plies"]-6, "missing physical decision")
    return dict(candidate_seat=binding["candidate_seat"], candidate_color=binding["candidate_color"],
                black_seat=binding["black_seat"], white_seat=binding["white_seat"],
                position_sha256=binding["position_sha256"], black7=rows[5]["xy"],
                result=result["result"], terminal=result["terminal"], plies=result["plies"],
                peak_turn_ns=result["peak_turn_ns"], valid_game_replayed=True)


def check_complete(reg, seat, data):
    """The projected manifest is derived again, never trusted as an opening file."""
    binding, identities = handoff(reg, seat, data["opening.jsonl"])
    require(data["handoff.json"] == packed(binding), "handoff changed after negotiation")
    return judge(data["ordinary.jsonl"], binding, identities)


def receipt(slot, reg, seat):
    require(slot.is_dir() and not slot.is_symlink(), "missing or linked attempt")
    names = {p.name for p in slot.iterdir()}
    require("status.json" in names and names <= set(CONTENTS), "wrong attempt files")
    data = {k: read(slot/k, CONTENTS[k]) for k in names}
    status = canonical(data["status.json"])
    shape(status, "utc mode registration_sha256 candidate_seat stage state fault")
    utc_stamp(status["utc"])
    fields(status, mode=MODE, registration_sha256=digest(packed(reg)), candidate_seat=seat)
    stage = status["stage"]
    require(stage in STAGES, "missing attempt state")
    if stage == "complete":
        fields(status, state="complete", fault=None)
        require(names == set(CONTENTS), "incomplete evidence")
        result = check_complete(reg, seat, data)
    else:
        # A failed attempt is retained but never credited, including if the
        # journal is torn or independent adjudication could not be completed.
        fields(status, state="invalid")
        require(isinstance(status["fault"], str) and status["fault"].isidentifier()
                and len(status["fault"]) <= 80, "missing technical quarantine")
        if "ordinary.jsonl" in data:
            require(stage in ("ordinary", "review") and "handoff.json" in data,
                    "ordinary play before a handoff")
        if stage in ("ordinary", "review"):
            binding, _ = handoff(reg, seat, data["opening.jsonl"])
            require(data["handoff.json"] == packed(binding), "quarantined handoff mismatch")
        result = dict(candidate_seat=seat, result="invalid", valid_game_replayed=False,
                      fault=status["fault"], stage=stage)
    return dict(files={k: digest(v) for k, v in data.items()}, report=result)


def summary(reg, attempts):
    require(1 <= len(attempts) <= 2, "expected one or two attempts")
    reports = [a["report"] for a in attempts]
    require([r["candidate_seat"] for r in reports] == list(SEATS[:len(reports)]),
            "missing or repeated initial seat")
    outcomes = [r["result"] for r in reports]
    invalid = outcomes[-1] == "invalid"
    require("invalid" not in outcomes[:-1] and (invalid or len(outcomes) == 2),
            "second seat missing or retry after quarantine")
    complete = [r for r in reports if r["result"] != "invalid"]
    colors = [r["candidate_color"] for r in complete]
    positions = {r["position_sha256"] for r in complete}
    return dict(mode=MODE, rule=reg["rule"], registration_sha256=digest(packed(reg)),
                protocol_sha256=reg["protocol_sha256"],
                ledger_sha256=digest(b"".join(packed(a) for a in attempts)),
                planned=2, completed=len(complete), invalid=int(invalid),
                unstarted=2-len(outcomes), state="invalid" if invalid else "complete",
                black=colors.count("black"), white=colors.count("white"),
                distinct_six_stone_sequences=len(positions),
                wins=outcomes.count("win"), losses=outcomes.count("loss"),
                draws=outcomes.count("draw"), games=reports, native=False,
                paired_colors_required=False, qualification=False, provenance_verified=False)


def audit(folder, registration_sha256, summary_sha256, baseline=None, candidate=None, config_dir=None):
    reg = load_registration(folder, registration_sha256)
    raw = read(folder/"summary.json")
    require(is_sha(summary_sha256) and digest(raw) == summary_sha256, "wrong summary pin")
    ledger = read(folder/"attempts.jsonl")
    items = ledger.splitlines(keepends=True)
    require(1 <= len(items) <= 2, "wrong receipt count")
    expected = {"registration.json", "attempts.jsonl", "summary.json", *SEATS[:len(items)]}
    require({p.name for p in folder.iterdir()} == expected, "missing or extra seat/run file")
    records = []
    for seat, raw_item in zip(SEATS, items):
        item = receipt(folder/seat, reg, seat)
        require(raw_item == packed(item), "changed attempt receipt")
        records.append(item)
    rebuilt = summary(reg, records)
    require(raw == packed(rebuilt), "wrong summary")
    inputs = [name for name, path, pin in
              [("baseline", baseline, STOCK), ("candidate", candidate, LAB1)]
              if path is not None and check_digest(path, pin, 256 << 20)]
    if config_dir is not None:
        for name, pin in DEV_ASSETS.items():
            check_digest(config_dir/name, pin, 64 << 20)
        inputs.append("assets")
    return dict(rebuilt, summary_sha256=summary_sha256, checked_optional_inputs=inputs)


def check_digest(path, pin, cap):
    require(digest(read(path, cap)) == pin, "pinned input changed: " + path.name)
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--registration-sha256", required=True)
    p.add_argument("--summary-sha256", required=True)
    for arg in ("baseline", "candidate", "config-dir"):
        p.add_argument("--" + arg, type=Path)
    try:
        result = audit(**vars(p.parse_args()))
    except (ValueError, KeyError, OSError, TypeError, AttributeError, IndexError,
            OverflowError, RecursionError, StopIteration, ImportError) as exc:
        p.exit(2, f"REJECTED: {exc}\n")
    print(json.dumps(result, sort_keys=True, indent=2))
    return 2 if result["invalid"] else 0


if __name__ == "__main__":
    sys.exit(main())
