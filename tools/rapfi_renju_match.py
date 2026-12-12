#!/usr/bin/env python3
"""Schema 3: paired, placement-only Renju. Never a full-RIF benchmark."""
from __future__ import annotations

import argparse
import fcntl
import json
from pathlib import Path
import secrets
import sys
import tempfile

import rapfi_match as core
import screen_renju as screen
import verify_rapfi as window
from rapfi_match import need, pack, parse, sha

DIAG = "renju-moves-diagnostic"
SERIES = "renju-moves-20s"
SCREEN_CODE = "abccf076faf6b93cd31829add010ff26b471c283ecbe064784be2b23fdd7d8a7"
SEMANTICS = dict(version="renju-ordinary-v1", passes=False, negotiations=False,
                 forbidden="quarantine", black="exact-five-before-fouls",
                 white="five-or-more", draw="full-board")
SIDE = ("screen-registration.json", "screen-receipt.json")


def validate_openings(raw, formal):
    entries = core.fixtures(raw, "renju", formal)
    need(set(parse(raw)) == {"size", "rule", "openings"}, "unexpected opening metadata")
    seen = set()
    for entry in entries:
        moves = entry["moves"]
        need(set(entry) == {"id", "moves"} and screen.legal_opening(moves),
             "expected center-first, legal nonterminal Renju opening")
        k = window.board_key(list(map(tuple, moves)))
        need(k not in seen, "D4/translation/color duplicate")
        seen.add(k)
    return entries


def inputs(a):
    need(a.mode in (DIAG, SERIES), "unsupported track")
    formal = a.mode == SERIES
    raw = window.read(a.openings, 1 << 20)
    entries = validate_openings(raw, formal)
    sidecars, binding = {}, None
    if formal:
        need(a.turn_ms == 20000 and 0 <= a.margin_ms <= 500 and len(entries) == 5,
             "move-only series requires five pairs, 20s, and <=500ms margin")
        need(a.screen and window.is_sha(a.screen_registration_sha256)
             and window.is_sha(a.screen_receipt_sha256), "both external R1 pins required")
        split, reg, proof = screen.certified_screen(
            a.screen, a.screen_registration_sha256, a.screen_receipt_sha256)
        need(raw == split, "openings differ from R1")
        sidecars = dict(zip(SIDE, (reg, proof)))
        binding = dict(registration_sha256=sha(reg), receipt_sha256=sha(proof))
    else:
        need(all(value is None for value in
                 (a.screen, a.screen_registration_sha256, a.screen_receipt_sha256)),
             "diagnostics must not consume formal screen evidence")
    # Use the frozen identity and queue protocol; its Renju diagnostic is never
    # converted into a scored run. All schema-3 games must be played from scratch.
    identity = argparse.Namespace(**vars(a))
    identity.rule, identity.mode, identity.allow_selfplay = "renju", "diagnostic", False
    m = core.inputs(identity, raw)
    need(m["assets"] == screen.ASSETS and m["baseline_sha256"] == screen.STOCK
         and m["candidate_sha256"] != screen.STOCK and m["code"] == screen.TOOLS,
         "not distinct same-version stock and variant inputs")
    version = screen.code()
    need(version["screen_renju.py"] == SCREEN_CODE, "screen source drift")
    version["rapfi_renju_match.py"] = core.filehash(Path(__file__))
    m.update(schema=3, mode=a.mode, semantics=SEMANTICS, screen=binding, code=version)
    return m, raw, sidecars


def opening_row(history):
    return dict(t="opening", plies=len(history), position_sha256=sha(pack(history)))


def verify_completed(data, m, digest, number, identities):
    """Recheck all logged decisions, verdicts and state digests before credit or resume."""
    need(0 < len(data) <= 64 << 20 and data.endswith(b"\n"), "incomplete Renju transcript")
    rows = [parse(line) for line in data[:-1].split(b"\n")]
    need(10 <= len(rows) <= 679 and b"".join(map(pack, rows)) == data,
         "wrong size or noncanonical transcript")
    first, opening = core.fixture(m, digest, number)
    need(pack(rows[0]) == pack(first) and pack(rows[1]) == pack(opening_row(opening)),
         "wrong opening or series binding")
    history = list(opening)
    for setup in rows[2:4]:
        need(any(x.startswith("MESSAGE mix9svq nnue: weight loaded in ")
                 for x in setup["messages"]), "missing Renju load completion")
    body = rows[4:-3]
    need(body and not len(body) % 3, "missing intent, move or referee event")
    need(rows[-1]["result"] in ("win", "draw", "loss"), "attempt has no score")
    # The window replay independently recomputes the protocol, clocks and result
    # over the common wire events. A translated v1 file alone lacks these verdicts.
    shared = [rows[0], rows[2], rows[3]]
    for intent, move, verdict in zip(body[::3], body[1::3], body[2::3]):
        observed = screen.adjudicate(history, move["xy"])
        need(observed["accepted"] and pack(verdict) == pack(observed),
             "quarantined, missing or inconsistent ruling")
        shared += [intent, move]
        history.append(move["xy"])
    shared += rows[-3:]
    report = window.replay(b"".join(map(pack, shared)), m, digest, number, identities)
    return report["result"]


def trace_problem(where, exc):
    return where + ": " + (str(exc) if type(exc) in (ValueError, window.BadRecord)
                           else type(exc).__name__)


def play(path, root, m, digest, n, identities):
    first, opening = core.fixture(m, digest, n)
    history, used, engines = list(opening), set(), {}
    errors, active, last = [], "runtime", 0
    result, reason = "invalid", "not played"
    with path.open("xb") as journal:
        core.append(journal, first)
        core.syncdir(path.parent)
        core.append(journal, opening_row(history))
        try:
            core.check_stage(root, m)
            for role in core.ROLES:
                active = role + " setup"
                engines[role] = core.Engine(root, role, m)
                ready = engines[role].setup()
                core.append(journal, ready)
                about = window.setup(ready, role, m)
                need(identities.setdefault(role, about) == about,
                     "engine identity changed during series")
                need(any(x.startswith("MESSAGE mix9svq nnue: weight loaded in ")
                         for x in ready["messages"]), "missing load completion")
            while len(history) < 225:
                color = 1 + len(history) % 2
                role = "candidate" if color == first["candidate_color"] else "baseline"
                info = dict(ply=len(history)+1, role=role, color=color)
                cmd = core.decision(history, role not in used)
                active = f"{role} ply {len(history)+1}"
                core.status(path.parent, state="playing", game=n, mode=m["mode"], **info)
                core.append(journal, dict(t="intent", command=cmd, **info))
                move = dict(t="move", **info, **engines[role].move(cmd))
                core.append(journal, move)
                window.check_move(move, info, last, m["turn_ms"])
                last = move["read_ns"]
                ruling = screen.adjudicate(history, move["xy"])
                core.append(journal, ruling)
                need(ruling["accepted"], "quarantined placement: " + ruling["span"]
                     + "/" + ruling["windows"])
                history.append(move["xy"])
                used.add(role)
                if ruling["span"] == "win":
                    result = "win" if role == "candidate" else "loss"
                    reason = "five"
                    break
            else:
                result, reason = "draw", "full"
        except (Exception, KeyboardInterrupt) as exc:
            errors.append(trace_problem(active, exc))
        finally:
            for role, engine in engines.items():
                try:
                    close = engine.close()
                    core.append(journal, close)
                    if not close["clean"] or close["exit"] != 0 or close["stderr_sha256"] != core.EMPTY:
                        errors.append(role + " unclean shutdown")
                except Exception as exc:
                    errors.append(trace_problem(role + " close", exc))
        end = dict(t="end", result=result, reason=reason, plies=len(history))
        try:
            core.check_stage(root, m)
            if not errors:
                data = window.read(path, 64 << 20) + pack(end)
                need(verify_completed(data, m, digest, n, identities) == result,
                     "precommit review failed")
        except Exception as exc:
            errors.append(trace_problem("postgame", exc))
        if errors:
            end.update(result="invalid", reason="; ".join(errors))
        core.append(journal, end)
        return end["result"]


def run(a):
    need(sys.platform == "linux", "requires Linux")
    need(a.prepare_only != a.resume and bool(a.manifest_sha256) == a.resume,
         "prepare first, then resume with the original manifest pin")
    need(a.stop_after is None or (a.resume and a.stop_after > 0), "bad pause point")
    out = a.output
    need(not out.is_symlink(), "linked output refused")
    base, raw, sidecars = inputs(a)
    targets = {"openings.json": raw, **sidecars}
    doc = out / "manifest.json"
    lock = out / ".lock"
    if a.resume:
        need(out.is_dir() and lock.is_file() and not lock.is_symlink(),
             "resume needs original receipts")
    else:
        out.mkdir(mode=0o700)
        core.syncdir(out.parent)
    with lock.open("r+b" if a.resume else "x+b") as ledger:
        fcntl.flock(ledger, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if a.resume:
            original = window.read(doc)
            need(a.manifest_sha256 == sha(original), "wrong manifest pin")
            m = parse(original)
            expected = dict(base, nonce=m["nonce"], created_utc=m["created_utc"])
            need(pack(expected) == original, "input, source, configuration or affinity changed")
            need({p.name for p in out.glob("screen-*")} == set(sidecars), "wrong screen inventory")
            for name, data in targets.items():
                need(window.read(out/name) == data, "changed opening or screen evidence")
        else:
            m = dict(base, nonce=secrets.token_hex(32), created_utc=core.utc())
            for name, data in targets.items():
                core.once(out/name, data)
            core.once(doc, pack(m))
        digest = core.filehash(doc)
        files, results = core.previous(out, ledger, m, digest)
        identities = {}
        for n, result in enumerate(results, 1):
            data = window.read(out / f"game-{n:03}.jsonl", 64 << 20)
            need(verify_completed(data, m, digest, n, identities) == result,
                 "previous Renju receipt failed verification")
        planned = len(m["openings"])*2
        print(json.dumps(dict(manifest_sha256=digest, mode=m["mode"], planned=planned,
                              prior_games=len(results))), flush=True)
        if a.prepare_only:
            core.status(out, state="prepared", manifest_sha256=digest)
            return 0
        with tempfile.TemporaryDirectory(dir=out.parent, prefix=".renju-") as tmp:
            root = Path(tmp)
            core.stage(root, a, m)
            for n in range(len(results)+1, planned+1):
                if a.stop_after is not None and n > a.stop_after:
                    break
                path = out / f"game-{n:03}.jsonl"
                core.status(out, state="setup", game=n, mode=m["mode"])
                result = play(path, root, m, digest, n, identities)
                h = core.filehash(path)
                core.append(ledger, dict(file=path.name, sha256=h, manifest_sha256=digest))
                files[path.name] = h
                results.append(result)
                print(json.dumps(dict(game=n, result=result, sha256=h)), flush=True)
                if result == "invalid":
                    break
        need(core.filehash(doc) == digest and all(window.read(out/p) == b for p, b in targets.items()),
             "metadata changed before seal")
        need(all(core.filehash(out/p) == h for p, h in files.items()), "game evidence changed")
        summary = dict(core.report(digest, files, results, planned), mode=m["mode"], schema=3)
        if summary["state"] != "paused":
            core.once(out / "summary.json", pack(summary))
            print(json.dumps({"summary_sha256": core.filehash(out / "summary.json")}), flush=True)
        core.status(out, **summary)
        print(json.dumps(summary), flush=True)
        return 2 if summary["invalid"] else 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate", "config-dir", "openings", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--mode", choices=(DIAG, SERIES), default=DIAG)
    p.add_argument("--threads", type=int, required=True)
    p.add_argument("--turn-ms", type=int, default=20000)
    p.add_argument("--margin-ms", type=int, default=500)
    p.add_argument("--hash-kib", type=int, default=131072)
    p.add_argument("--screen", type=Path)
    p.add_argument("--screen-registration-sha256")
    p.add_argument("--screen-receipt-sha256")
    stage = p.add_mutually_exclusive_group(required=True)
    stage.add_argument("--prepare-only", action="store_true")
    stage.add_argument("--resume", action="store_true")
    p.add_argument("--manifest-sha256")
    p.add_argument("--stop-after", type=int, help="pause after this absolute game number")
    try:
        return run(p.parse_args())
    except (ValueError, TypeError, KeyError, IndexError, OSError, RecursionError) as exc:
        print("Renju match refused:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
