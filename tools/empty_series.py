"""Linux journal for from-empty Rapfi diagnostics. No fixed-colour inference for Swap2."""
from __future__ import annotations

import argparse
import fcntl
import json
from pathlib import Path
import secrets
import sys
import tempfile

import rapfi_match as core
from rapfi_match import need

STOCK = "ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
DEPS = {"rapfi_match.py": "ce0de933d3b0eb0a8652bc51124ba7f15d82fd91ed703c88ba5155037ea931b6",
        "renju_referee.py": "f47e0120d69bb1bb7e5adf153990842d0c329e9c0572cd17b83cc8082de40e58"}


def setup_profile(a, code_file, binary, **profile):
    need(sys.platform == "linux" and 1 <= a.pairs <= 5, "requires Linux and 1 to 5 pairs")
    # Repeated empty boards are not a set of independent diagrams.
    blank = dict(size=15, rule="standard", openings=[dict(id="empty", moves=[])])
    common = argparse.Namespace(**vars(a), mode="diagnostic", rule="standard", allow_selfplay=False)
    m = core.inputs(common, core.pack(blank))
    need(m["code"] == DEPS, "unexpected runner dependencies")
    need(m["baseline_sha256"] == STOCK and m["candidate_sha256"] == binary
         and m["assets"][core.MODEL] == core.CLASSICAL["0.44.01"], "unexpected build or model")
    starts = [dict(id=f"{a.variant}-empty-{k+1:02d}", moves=[]) for k in range(a.pairs)]
    raw = core.pack(dict(variant=a.variant, pairs=a.pairs, starts=starts))
    sources = {Path(k).name: core.filehash(Path(k)) for k in (__file__, code_file)}
    m.update(variant=a.variant, openings=starts, openings_sha256=core.sha(raw),
             code={**DEPS, **sources}, **profile)
    return m, raw


def header(m, key, n):
    start, fixed = core.fixture(m, key, n)
    need(not fixed, "expected empty board")
    if m["variant"] == "swap2":
        start["candidate_seat"] = start.pop("candidate_color")
    return start


class Journal:
    def __init__(self, log, m, start):
        self.log, self.m, self.start = log, m, start
        self.moves = []
        self.board = core.board([], "standard")
        self.active = "setup"

    def write(self, row):
        core.append(self.log, row)

    def intend(self, command, **info):
        self.active = f"{info['role']} decision after {len(self.moves)}"
        core.status(Path(self.log.name).parent, mode=self.m["mode"], state="playing",
                    game=self.start["game"], **info)
        self.write(dict(t="intent", command=command, **info))

    def put(self, xy):
        won = core.place(self.board, xy, 1+len(self.moves)%2, "standard")
        self.moves.append(xy)
        return won

    def finish(self, engines, color_lab, initial=()):
        need(color_lab in (1,2), "missing color assignment")
        used = set(initial)
        while len(self.moves) < 225:
            ply, color = len(self.moves)+1, 1+len(self.moves)%2
            role = "candidate" if color == color_lab else "baseline"
            command = core.decision(self.moves, role not in used)
            info = dict(ply=ply, color=color, role=role)
            self.intend(command, **info)
            row = engines[role].move(command)
            self.write(dict(t="move", **info, **row))
            if self.put(row["xy"]):
                return ("win" if role == "candidate" else "loss"), "five"
            used.add(role)
        return "draw", "full"


def play(path, root, m, key, n, actor, decisions):
    start = header(m, key, n)
    engines, errors = {}, []
    result, reason = "invalid", "not started"
    with path.open("xb") as log:
        journal = Journal(log, m, start)
        journal.write(start)
        core.syncdir(path.parent)
        try:
            core.check_stage(root, m)
            for role in core.ROLES:
                journal.active = role + " setup"
                engine = engines[role] = actor(root, role, m)
                journal.write(engine.setup())
            result, reason = decisions(journal, engines)
            need(result in ("win", "draw", "loss"), "unknown game result")
        except (Exception, KeyboardInterrupt) as exc:
            errors.append(journal.active + ": " + (str(exc) if type(exc) is ValueError else type(exc).__name__))
        finally:
            for role, engine in engines.items():
                try:
                    row = engine.close()
                    journal.write(row)
                    need(row["clean"] and row["exit"] == 0 and row["stderr_sha256"] == core.EMPTY,
                         "unclean shutdown")
                except Exception:
                    errors.append(role + " unclean shutdown")
        try:
            core.check_stage(root, m)
        except Exception:
            errors.append("changed runtime")
        if errors:
            result, reason = "invalid", "; ".join(errors)
        journal.write(dict(t="end", plies=len(journal.moves), result=result, reason=reason))
    return result


def previous(out, ledger, m, key):
    # As in v1, a torn game or a previous invalid result is quarantined, never retried.
    need(not (out/"summary.json").exists(), "series is closed")
    ledger.seek(0)
    files, results = {}, []
    for n, row in enumerate(ledger, 1):
        path = out / f"game-{n:03d}.jsonl"
        need(n <= 2*len(m["openings"]) and path.is_file() and not path.is_symlink(), "bad game")
        blob = path.read_bytes()
        digest = core.sha(blob)
        need(row == core.pack(dict(file=path.name, sha256=digest, manifest_sha256=key)),
             "changed or torn receipt")
        need(blob.startswith(core.pack(header(m, key, n))) and blob.endswith(b"\n"), "torn game")
        end = core.parse(blob.splitlines()[-1])
        need(end["t"] == "end" and end["result"] in ("win", "draw", "loss"), "quarantined game")
        files[path.name] = digest
        results.append(end["result"])
    need(set(files) == {p.name for p in out.glob("game-*")}, "unexpected game; stop and preserve")
    return files, results


def run(a, m, raw, actor, decisions, native_stock):
    out = a.output
    need(not out.is_symlink(), "symlink output")
    if a.prepare_only:
        out.mkdir(mode=0o700)
        core.syncdir(out.parent)
    else:
        need(all((out/k).is_file() and not (out/k).is_symlink()
                 for k in ("manifest.json", "openings.json", ".lock")), "missing frozen inputs")
    with (out/".lock").open("x+b" if a.prepare_only else "r+b") as ledger:
        fcntl.flock(ledger, fcntl.LOCK_EX | fcntl.LOCK_NB)
        doc, spec = out/"manifest.json", out/"openings.json"
        if a.prepare_only:
            m.update(nonce=secrets.token_hex(32), created_utc=core.utc())
            core.once(spec, raw)
            core.once(doc, core.pack(m))
        else:
            saved = core.parse(doc.read_bytes())
            m.update(nonce=saved["nonce"], created_utc=saved["created_utc"])
            need(raw == spec.read_bytes() and core.pack(m) == doc.read_bytes(),
                 "runtime, variant, pairing or clock changed")
        key = core.filehash(doc)
        need(a.prepare_only or a.manifest_sha256 == key, "wrong prematch pin")
        files, results = previous(out, ledger, m, key)
        total = 2*a.pairs
        print(json.dumps(dict(manifest_sha256=key, planned=total, mode=m["mode"],
                              variant=a.variant, previous=len(results))), flush=True)
        if a.prepare_only:
            core.status(out, state="prepared", manifest_sha256=key)
            return 0
        with tempfile.TemporaryDirectory(dir=out.parent, prefix=".empty-stage-") as d:
            root = Path(d)
            core.stage(root, a, m)
            for n in range(len(results)+1, total+1):
                if a.stop_after is not None and n > a.stop_after:
                    break
                path = out / f"game-{n:03d}.jsonl"
                core.status(out, state="setup", game=n)
                result = play(path, root, m, key, n, actor, decisions)
                h = core.filehash(path)
                core.append(ledger, dict(file=path.name, manifest_sha256=key, sha256=h))
                files[path.name] = h
                results.append(result)
                print(json.dumps(dict(game=n, result=result, sha256=h)), flush=True)
                if result == "invalid":
                    break
        summary = dict(core.report(key, files, results, total), mode=m["mode"], variant=a.variant,
                       native_stock=native_stock, qualification=False)
        if summary["state"] != "paused":
            core.once(out/"summary.json", core.pack(summary))
            print(json.dumps({"summary_sha256": core.filehash(out/"summary.json")}), flush=True)
        core.status(out, **summary)
        print(json.dumps(summary), flush=True)
        return 2 if summary["invalid"] else 0


def main(description, variants, make_profile, actor, decisions, native_stock):
    p = argparse.ArgumentParser(description=description)
    for flag in ("baseline", "candidate", "config-dir", "output"):
        p.add_argument("--"+flag, type=Path, required=True)
    p.add_argument("--variant", required=True, choices=variants)
    p.add_argument("--pairs", type=int, default=1)
    p.add_argument("--threads", type=int, required=True)
    p.add_argument("--turn-ms", type=int, default=20000)
    p.add_argument("--margin-ms", type=int, default=500)
    p.add_argument("--hash-kib", type=int, default=131072)
    p.add_argument("--stop-after", type=int)
    start = p.add_mutually_exclusive_group(required=True)
    start.add_argument("--prepare-only", action="store_true")
    start.add_argument("--manifest-sha256", help="resume the original prepared directory, never reset")
    args = p.parse_args()
    try:
        raise SystemExit(run(args, *make_profile(args), actor, decisions, native_stock))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        p.error(str(exc))
