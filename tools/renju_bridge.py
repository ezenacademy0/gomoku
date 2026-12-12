#!/usr/bin/env python3
"""Linux-only live Renju smoke: negotiate to W6, then start physical play at B7."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile

import rapfi_match as core
import rapfi_renju_match as ordinary
import renju_negotiate as opening
import verify_renju_bridge as audit
from rapfi_match import need, once, pack, sha


class InvalidOrdinaryGame(ValueError):
    """A transcript quarantined by the underlying runner has no score."""


def affinity():
    need(sys.platform == "linux", "live diagnostics require Linux")
    return sorted(os.sched_getaffinity(0))


def check_inputs(a, reg):
    need(affinity() == reg["cpus"], "CPU mask changed")
    for role in core.ROLES:
        audit.check_digest(getattr(a, role), reg[role+"_sha256"], 256 << 20)
    for filename, digest in reg["assets"].items():
        audit.check_digest(a.config_dir/filename, digest, 64 << 20)


def prepare(a):
    reg = audit.registration(a.rule, affinity(), secrets.token_hex(32), core.utc())
    check_inputs(a, reg)
    a.output.mkdir(mode=0o700)
    core.syncdir(a.output.parent)
    once(a.output/"registration.json", pack(reg))
    print(json.dumps(dict(mode=audit.MODE, rule=a.rule, candidate_seats=audit.SEATS,
                          registration_sha256=sha(pack(reg)), protocol_sha256=reg["protocol_sha256"],
                          qualification=False)), flush=True)
    return 0


def write_actions(stream, programs, rule, seat):
    """Never request the separate depth-three diagnostic's Black 7."""
    state = opening.fresh(rule)
    count = 0
    while state.actor is not None:
        need(count < 11, "too many negotiation actions")
        ev, state = opening.live_event(state, programs[state.actor], audit.BUDGET_MS)
        core.append(stream, dict(t="decision", event=ev))
        count += 1
    final = opening.settlement(state, seat)
    need(len(final["board"]) == 6, "the handoff must end at White 6")
    return dict(t="settled", handoff=final)


def negotiate(path, root, reg, seat):
    with path.open("xb") as journal:
        core.append(journal, audit.opening_header(reg, seat))
        core.syncdir(path.parent)
        core.check_stage(root, reg)
        with ExitStack() as stack:
            programs, ids = {}, {}
            for actor in audit.SEATS:
                role = audit.role_for(seat, actor)
                folder = root/role
                proc = stack.enter_context(opening.Engine(folder/"engine", folder))
                need(proc.sha == reg[role+"_sha256"]
                     and sorted(os.sched_getaffinity(proc.p.pid)) == reg["cpus"],
                     "wrong engine / affinity during negotiation")
                programs[actor] = proc
                ids[actor] = dict(role=role, sha256=proc.sha, about=proc.about)
            profile = opening.metadata(reg["rule"], seat, audit.BUDGET_MS, ids)
            core.append(journal, dict(t="ready", profile=profile))
            final = write_actions(journal, programs, reg["rule"], seat)
        # Both opening processes must close before the fresh ordinary engines.
        core.check_stage(root, reg)
        core.append(journal, final)


def continue_once(slot, root, binding, identities):
    """The wire index supplies only the actual post-swap color, not the seat."""
    path = slot/"ordinary.jsonl"
    digest = sha(pack(binding))
    m, n = binding["wire"], binding["wire_game"]
    need(core.filehash(slot/"handoff.json") == digest, "changed handoff")
    return ordinary.play(path, root, m, digest, n, dict(identities))


def attempt(slot, root, reg, seat):
    slot.mkdir(mode=0o700)
    core.syncdir(slot.parent)
    reg_hash = sha(pack(reg))
    stage, fault = "opening", None
    try:
        need(affinity() == reg["cpus"] and audit.pins() == reg["tools"], "input changed")
        core.status(slot, state="negotiating", candidate_seat=seat, mode=audit.MODE)
        negotiate(slot/"opening.jsonl", root, reg, seat)
        stage = "binding"
        data = audit.read(slot/"opening.jsonl")
        binding, identities = audit.handoff(reg, seat, data)
        once(slot/"handoff.json", pack(binding))
        stage = "ordinary"
        result = continue_once(slot, root, binding, identities)
        if result == "invalid":
            raise InvalidOrdinaryGame()
        stage = "review"
        files = {name: audit.read(slot/name, limit) for name, limit in audit.CONTENTS.items()
                 if name != "status.json"}
        report = audit.check_complete(reg, seat, files)
        need(report["result"] == result and affinity() == reg["cpus"]
             and audit.pins() == reg["tools"], "verdict, CPU or tool drift")
        stage = "complete"
    except (Exception, KeyboardInterrupt) as exc:
        # No retries, rescue moves, losses by default, or treating timeouts as wins.
        # Keep the failed prefix, without disclosing host paths from exception text.
        fault = type(exc).__name__
        print(f"Quarantine: {seat} {stage} {fault}", file=sys.stderr, flush=True)
    core.status(slot, registration_sha256=reg_hash, mode=audit.MODE, candidate_seat=seat,
                state="complete" if stage == "complete" else "invalid", stage=stage, fault=fault)
    return audit.receipt(slot, reg, seat)


def run(a):
    room = a.output
    reg = audit.load_registration(room, a.registration_sha256)
    need({p.name for p in room.iterdir()} == {"registration.json"},
         "one use only: no resume, retry or overwrite")
    check_inputs(a, reg)
    attempts = []
    with tempfile.TemporaryDirectory(dir=room.parent, prefix=".bridge-") as staging:
        root = Path(staging)
        core.stage(root, a, reg)
        # Exclusive creation burns this registration even if interrupted mid-turn.
        with (room/"attempts.jsonl").open("xb") as ledger:
            core.syncdir(room)
            for seat in audit.SEATS:
                entry = attempt(room/seat, root, reg, seat)
                core.append(ledger, entry)
                attempts.append(entry)
                print(json.dumps(entry, sort_keys=True), flush=True)
                if entry["report"]["result"] == "invalid":
                    break
    summary = audit.summary(reg, attempts)
    once(room/"summary.json", pack(summary))
    pin = sha(pack(summary))
    verified = audit.audit(room, a.registration_sha256, pin)
    print(json.dumps(verified, sort_keys=True), flush=True)
    return 2 if verified["invalid"] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="operation", required=True)
    for name in ("prepare", "run"):
        sub = cmds.add_parser(name)
        for arg in ("output", "candidate", "baseline", "config-dir"):
            sub.add_argument("--" + arg, type=Path, required=True)
        if name == "prepare":
            sub.add_argument("--rule", choices=opening.RULES, required=True)
        else:
            sub.add_argument("--registration-sha256", required=True)
    try:
        args = parser.parse_args()
        return prepare(args) if args.operation == "prepare" else run(args)
    except (ValueError, KeyError, OSError, TypeError, AttributeError, IndexError,
            OverflowError, RecursionError, ImportError) as exc:
        parser.exit(2, f"Renju bridge refused: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
