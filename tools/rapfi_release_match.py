#!/usr/bin/env python3
"""Release-vs-development diagnostics. Never an acceptance or same-build match."""
from __future__ import annotations

import argparse
import fcntl
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile

import rapfi_match as core

STOCK = "b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801"
RELEASE = "250615"
STABLE_COMMIT = "1be1551ced57e38d53ed58f6d74bf6f8b4bdc230"
DEV_BASE = "1387d11312190ec66665d361ff07a7c70221b78a"
MODE = "release-diagnostic"
VERSION = {"baseline": "0.43.01", "candidate": "0.44.01"}
V1 = {
    "rapfi_match.py": "ce0de933d3b0eb0a8652bc51124ba7f15d82fd91ed703c88ba5155037ea931b6",
    "renju_referee.py": "f47e0120d69bb1bb7e5adf153990842d0c329e9c0572cd17b83cc8082de40e58",
}


def inputs(a, raw):
    # Both evaluations must use byte-identical NNUE and configuration.
    # Only the classical file differs, because these ABIs are incompatible.
    shared, assets = None, {}
    for role in core.ROLES:
        profile = core.inputs(argparse.Namespace(**vars(a), mode="diagnostic",
                             config_dir=getattr(a, role + "_config_dir"),
                             allow_selfplay=False), raw)
        assets[role] = profile.pop("assets")
        core.need(assets[role][core.MODEL] == core.CLASSICAL[VERSION[role]],
                  f"{role}: incompatible classical model")
        if shared is None:
            shared = profile
        else:
            core.need(shared == profile, "input drift between profiles")
    core.need(shared["baseline_sha256"] == STOCK, "wrong official release executable")
    core.need(shared["code"] == V1, "runner v1 dependencies changed")
    shared["code"][Path(__file__).name] = core.filehash(Path(__file__))
    shared.update(schema=2, mode=MODE, assets=assets, baseline_release=RELEASE,
                  baseline_commit=STABLE_COMMIT, candidate_base_commit=DEV_BASE)
    return shared


def files(m, role):
    return {"engine": m[role + "_sha256"], **m["assets"][role]}


def stage(root, a, m):
    for role in core.ROLES:
        d = root / role
        d.mkdir(mode=0o700)
        config = getattr(a, role + "_config_dir")
        for name, expected in files(m, role).items():
            path = getattr(a, role) if name == "engine" else config / name
            data = path.read_bytes()
            core.need(core.sha(data) == expected, f"{role}: staging digest mismatch")
            core.once(d / name, data)
            (d / name).chmod(0o500 if name == "engine" else 0o400)


def verify_runtime(root, m):
    for role in core.ROLES:
        d = root / role
        expected = files(m, role)
        core.need(not d.is_symlink() and set(expected) == {p.name for p in d.iterdir()},
                  f"{role}: changed runtime inventory")
        for name, digest in expected.items():
            p = d / name
            core.need(p.is_file() and not p.is_symlink() and core.filehash(p) == digest,
                      f"{role}: changed {name}")


def play(path, root, m, digest, n):
    first, opening = core.fixture(m, digest, n)
    moves = list(opening)
    grid = core.board(moves, m["rule"])
    engines, used = {}, set()
    active, errors = "runtime", []
    result, reason = "invalid", "not started"
    with path.open("xb") as journal:
        core.append(journal, first)
        core.syncdir(path.parent)
        try:
            verify_runtime(root, m)
            for role in core.ROLES:
                active = role + " setup"
                profile = dict(m, assets=m["assets"][role])
                engines[role] = core.Engine(root, role, profile)
                ready = engines[role].setup()
                core.need(ready["about"].startswith('name="Rapfi", version="' + VERSION[role]),
                          f"{role}: wrong version")
                core.append(journal, ready)
            while len(moves) < core.SIZE ** 2:
                color, ply = 1 + len(moves) % 2, 1 + len(moves)
                role = "candidate" if color == first["candidate_color"] else "baseline"
                active = f"{role} ply {ply}"
                cmd = core.decision(moves, role not in used)
                info = dict(ply=ply, role=role, color=color)
                core.status(path.parent, state="playing", game=n, mode=MODE, **info)
                core.append(journal, dict(t="intent", command=cmd, **info))
                row = engines[role].move(cmd)
                core.append(journal, dict(t="move", **info, **row))
                won = core.place(grid, row["xy"], color, m["rule"])
                moves.append(row["xy"])
                used.add(role)
                if won:
                    result = "win" if role == "candidate" else "loss"
                    reason = "five"
                    break
            else:
                result, reason = "draw", "full"
        except (Exception, KeyboardInterrupt) as ex:
            errors.append(active + ": " + (str(ex) if type(ex) is ValueError else type(ex).__name__))
        finally:
            for role, engine in engines.items():
                try:
                    row = engine.close()
                    core.append(journal, row)
                    if not row["clean"] or row["exit"] != 0 or row["stderr_sha256"] != core.EMPTY:
                        errors.append(role + " unclean shutdown")
                except Exception as ex:
                    errors.append(role + " close: " + type(ex).__name__)
        try:
            verify_runtime(root, m)
        except (ValueError, OSError) as ex:
            errors.append("post-game runtime verification: " + type(ex).__name__)
        if errors:
            result, reason = "invalid", "; ".join(errors)
        core.append(journal, dict(t="end", result=result, reason=reason, plies=len(moves)))
    return result


def run(a):
    core.need(sys.platform == "linux", "live match requires Linux")
    core.need(not a.output.is_symlink(), "symlink output refused")
    core.need(a.stop_after is None or a.stop_after > 0, "invalid game count")
    core.need(not (a.prepare_only and a.resume), "prepare only in new directory")
    core.need(a.resume == bool(a.manifest_sha256), "resume requires a manifest SHA-256 pin")
    out = a.output
    raw = a.openings.read_bytes()
    current = inputs(a, raw)
    doc, openings, lock = out / "manifest.json", out / "openings.json", out / ".lock"
    if a.resume:
        core.need(all(p.is_file() and not p.is_symlink() for p in (doc, openings, lock)),
                  "missing or linked original files")
    else:
        out.mkdir(mode=0o700)
        core.syncdir(out.parent)
    with lock.open("r+b" if a.resume else "x+b") as ledger:
        fcntl.flock(ledger, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if a.resume:
            m = core.parse(doc.read_bytes())
            expected = dict(current, nonce=m["nonce"], created_utc=m["created_utc"])
            core.need(core.pack(expected) == doc.read_bytes() and raw == openings.read_bytes(),
                      "prior manifest or inputs do not match")
        else:
            m = dict(current, nonce=secrets.token_hex(32), created_utc=core.utc())
            core.once(openings, raw)
            core.once(doc, core.pack(m))
        pin = core.filehash(doc)
        core.need(not a.resume or pin == a.manifest_sha256, "wrong manifest pin")
        receipts, results = core.previous(out, ledger, m, pin)
        planned = 2 * len(m["openings"])
        print(json.dumps(dict(manifest_sha256=pin, mode=MODE, planned=planned,
                              prior_games=len(results))), flush=True)
        if a.prepare_only:
            core.status(out, state="prepared", mode=MODE, manifest_sha256=pin)
            return 0
        with tempfile.TemporaryDirectory(dir=out.parent, prefix=".release-stage-") as tmp:
            root = Path(tmp)
            stage(root, a, m)
            for n in range(len(results) + 1, planned + 1):
                if a.stop_after is not None and n > a.stop_after:
                    break
                path = out / f"game-{n:03}.jsonl"
                core.status(out, state="setup", mode=MODE, game=n)
                result = play(path, root, m, pin, n)
                h = core.filehash(path)
                core.append(ledger, dict(file=path.name, sha256=h, manifest_sha256=pin))
                results.append(result)
                receipts[path.name] = h
                print(json.dumps(dict(game=n, result=result, sha256=h)), flush=True)
                if result == "invalid":
                    break
        summary = dict(core.report(pin, receipts, results, planned), mode=MODE)
        if summary["state"] != "paused":
            core.once(out / "summary.json", core.pack(summary))
            print(json.dumps({"summary_sha256": core.filehash(out / "summary.json")}), flush=True)
        core.status(out, **summary)
        print(json.dumps(summary), flush=True)
        return 2 if summary["invalid"] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate", "baseline-config-dir", "candidate-config-dir",
                 "openings", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--rule", choices=core.RULES, default="standard")
    parser.add_argument("--threads", type=int, required=True)
    parser.add_argument("--turn-ms", type=int, default=20000)
    parser.add_argument("--margin-ms", type=int, default=500)
    parser.add_argument("--hash-kib", type=int, default=131072)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--manifest-sha256")
    parser.add_argument("--stop-after", type=int, help="pause after this absolute game number")
    args = parser.parse_args()
    try:
        return run(args)
    except (ValueError, TypeError, KeyError, IndexError, OSError, RecursionError) as ex:
        print("Release diagnostic refused:", ex, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
