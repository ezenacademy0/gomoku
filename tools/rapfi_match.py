#!/usr/bin/env python3
"""Paired Rapfi match runner for Linux. See docs/rapfi-match.md for the evidence contract."""
from __future__ import annotations

import argparse
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import select
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

import renju_referee

NS = 1_000_000
ROLES = ("baseline", "candidate")
RULES = {"standard": 1, "freestyle": 0, "renju": 4}
SIZE = 15
EMPTY = hashlib.sha256(b"").hexdigest()
HASH = re.compile(r"MESSAGE Transposition table full: (?:[0-9]{1,2}\.[0-9]|100\.0)%")
COORD = re.compile(r"(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])")
ABOUT = re.compile(r'name="Rapfi", version="0\.4[34]\.01[^"]*", author="[^"]+", country="[^"]+"')
CFG = "config.toml"
MODEL = "model210901.bin"
NETWORKS = {
    "standard": ["mix9svqstandard_bs15.bin.lz4"],
    "freestyle": ["mix9svqfreestyle_bsmix.bin.lz4"],
    "renju": ["mix9svqrenju_bs15_black.bin.lz4", "mix9svqrenju_bs15_white.bin.lz4"],
}
PINNED = {
    CFG: "32b9180c91247541d399ceef62906d5ffeb48e34eb5f261612987633820d5d3c",
    NETWORKS["standard"][0]: "84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d",
    NETWORKS["freestyle"][0]: "6bc0d1b0ff8e1d857f7f412923cd458f38f1a435087c91ae71fec3676c23ef62",
    NETWORKS["renju"][0]: "7ab8c974c30da07717ce6a504616a62ac8c981500503f0ced0fadefd3f46c5ec",
    NETWORKS["renju"][1]: "a31f318518d3b5630489054d9eb013fd5353c553999640c2bcfd8d95e6fe4e4e",
}
CLASSICAL = {
    "0.43.01": "2fa08cb15cf240d9533548c3e011b03d46809f6858362e97ee873d0632aa2015",
    "0.44.01": "b3425ab5dbb73b25aad6f1c816e4700438c1fca265bf7a9c42aa3c2c006444af",
}
now = time.monotonic_ns


def need(cond, reason):
    if not cond:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def filehash(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pack(row):
    return (json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def parse(raw):
    def unique(pairs):
        obj = dict(pairs)
        need(len(obj) == len(pairs), "duplicate JSON keys")
        return obj

    def invalid(_):
        raise ValueError("nonfinite JSON value")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def utc():
    return datetime.now(timezone.utc).isoformat()


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def append(file, row):
    file.write(pack(row))
    file.flush()
    os.fsync(file.fileno())


def once(path, data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    syncdir(path.parent)


def status(out, **row):
    # Replace only the expendable progress indicator, never the audit trail.
    with tempfile.NamedTemporaryFile(dir=out, prefix=".progress-", delete=False) as f:
        append(f, {"utc": utc(), **row})
    os.replace(f.name, out / "status.json")


def place(grid, xy, color, rule):
    need(type(xy) is list and len(xy) == 2 and
         all(type(k) is int and 0 <= k < SIZE for k in xy), "bad coordinate")
    x, y = xy
    need(not grid[y][x], "occupied coordinate")
    if rule == "renju":
        result = renju_referee.classify(grid, x, y, color)
        need(result in ("legal", "win"), "Renju foul: " + result)
        won = result == "win"
    else:
        won = False
        for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
            run = 1
            for sign in (-1, 1):
                xx, yy = x + sign*dx, y + sign*dy
                while 0 <= xx < SIZE and 0 <= yy < SIZE and grid[yy][xx] == color:
                    run += 1
                    xx += sign*dx
                    yy += sign*dy
            if run == 5 or (rule == "freestyle" and run > 5):
                won = True
    grid[y][x] = color
    return won


def board(moves, rule):
    grid = [[0] * SIZE for _ in range(SIZE)]
    for i, xy in enumerate(moves):
        need(not place(grid, xy, 1 + i % 2, rule), "opening contains a terminal move")
    return grid


def canonical(moves):
    # Ignore play order within each colour and all eight board symmetries.
    def d4(x, y, rot, reflect):
        if reflect:
            x = SIZE - 1 - x
        for _ in range(rot):
            x, y = SIZE - 1 - y, x
        return x, y
    return min(tuple(sorted((i % 2, *d4(x, y, r, f)) for i, (x, y) in enumerate(moves)))
               for r in range(4) for f in (0, 1))


def fixtures(raw, rule, acceptance):
    need(len(raw) <= 1 << 20, "oversized opening file")
    spec = parse(raw)
    need(type(spec) is dict and spec.get("rule") == rule
         and type(spec.get("size")) is int and spec["size"] == SIZE, "wrong rule or size")
    entries = spec["openings"]
    need(type(entries) is list and 1 <= len(entries) <= 499, "expected 1–499 opening pairs")
    if acceptance:
        need(len(entries) == 5, "acceptance requires five pairs")
    names, positions = set(), set()
    for entry in entries:
        name, moves = entry["id"], entry["moves"]
        need(type(name) is str and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", name)
             and name not in names, "bad or repeated opening id")
        need(type(moves) is list and len(moves) < SIZE**2, "invalid opening length")
        board(moves, rule)
        key = canonical(moves)
        need(key not in positions, "repeated opening (symmetries included)")
        names.add(name)
        positions.add(key)
    return entries


def commands(m):
    # TRACESEARCH evaluates synchronously without making a move. Warm the network
    # before either clock, verify loading, then clear the table and reset the board.
    return ["START 15", f"INFO rule {RULES[m['rule']]}", "INFO timeout_match 0",
            f"INFO timeout_turn {m['engine_ms']}", "INFO time_left 2147483647",
            "INFO strength 100", f"INFO thread_num {m['threads']}", "INFO pondering 0",
            f"INFO hash_size {m['hash_kib']}", "INFO usedatabase 0",
            "YXBOARD\n7,7,1\n8,7,2\nDONE", "TRACESEARCH", "YXHASHCLEAR", "RESTART", "ABOUT"]


def decision(moves, first):
    if not moves:
        return "BEGIN"
    if not first:
        x, y = moves[-1]
        return f"TURN {x},{y}"
    # BOARD side 1 is the engine to move, NOT always Black.
    lines = [f"{x},{y},{1 + ((i + len(moves)) % 2)}" for i, (x, y) in enumerate(moves)]
    return "\n".join(["BOARD", *lines, "DONE"])


def inputs(a, raw):
    cpus = sorted(os.sched_getaffinity(0))
    need(1 <= a.threads <= min(256, len(cpus)), "threads exceed CPU affinity")
    need(1024 <= a.hash_kib <= 2**20, "unsupported hash budget")
    need(10 <= a.turn_ms <= 20000 and 0 <= a.margin_ms < a.turn_ms, "invalid clock")
    formal = a.mode == "acceptance"
    if formal:
        need(a.turn_ms == 20000 and a.margin_ms <= 500 and not a.allow_selfplay,
             "acceptance requires 20s, <=500ms margin, no self-play")
    entries = fixtures(raw, a.rule, formal)
    assets = {name: filehash(a.config_dir / name) for name in (*PINNED, MODEL)}
    need(all(assets[k] == h for k, h in PINNED.items())
         and assets[MODEL] in CLASSICAL.values(), "unknown config or network hash")
    binaries = {role + "_sha256": filehash(getattr(a, role)) for role in ROLES}
    need(a.allow_selfplay or len(set(binaries.values())) == 2,
         "identical programs require explicit --allow-selfplay for diagnostics")
    code = {p.name: filehash(p) for p in (Path(__file__), Path(renju_referee.__file__))}
    return dict(schema=1, mode=a.mode, rule=a.rule, size=SIZE, openings=entries,
                openings_sha256=sha(raw), turn_ms=a.turn_ms, margin_ms=a.margin_ms,
                engine_ms=a.turn_ms - a.margin_ms, threads=a.threads, hash_kib=a.hash_kib,
                strength=100, pondering=False, cpus=cpus, assets=assets, code=code, **binaries)


def stage(root, a, m):
    for role in ROLES:
        d = root / role
        d.mkdir(mode=0o700)
        for name, digest in {"engine": m[role + "_sha256"], **m["assets"]}.items():
            path = getattr(a, role) if name == "engine" else a.config_dir / name
            data = path.read_bytes()
            need(sha(data) == digest, "runtime changed before staging")
            once(d / name, data)
            (d / name).chmod(0o500 if name == "engine" else 0o400)


def check_stage(root, m):
    for role in ROLES:
        d = root / role
        expected = {"engine": m[role + "_sha256"], **m["assets"]}
        need(not d.is_symlink() and {p.name for p in d.iterdir()} == set(expected),
             "unexpected runtime inputs")
        need(all(not (d / name).is_symlink() and (d / name).is_file() and
                 filehash(d / name) == digest for name, digest in expected.items()),
             "runtime changed")


class Engine:
    """One owned native process. No writes to the evidence log on a player's clock."""

    def __init__(self, root, role, m):
        self.role, self.m = role, m
        self.buf = bytearray()
        self.stderr = tempfile.TemporaryFile()
        parent = os.getpid()

        def on_child():
            # Linux: don't leave searchers running if the match owner is killed.
            if ctypes.CDLL(None).prctl(1, signal.SIGKILL, 0, 0, 0) or os.getppid() != parent:
                os._exit(125)

        try:
            self.proc = subprocess.Popen(
                ["./engine", "--config", CFG], cwd=root / role,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.stderr,
                bufsize=0, start_new_session=True,
                env={"LC_ALL": "C", "LANG": "C", "PATH": os.defpath}, preexec_fn=on_child)
        except BaseException:
            self.stderr.close()
            raise
        self.inp, self.out = self.proc.stdin.fileno(), self.proc.stdout.fileno()
        os.set_blocking(self.inp, False)
        os.set_blocking(self.out, False)

    def send(self, cmd, end):
        data = memoryview((cmd + "\n").encode("ascii"))
        while data:
            remain = end - now()
            need(remain > 0 and select.select([], [self.inp], [], remain / 1e9)[1], "write timeout")
            try:
                n = os.write(self.inp, data)
            except BlockingIOError:
                continue
            need(n > 0, "closed input")
            data = data[n:]

    def line(self, end):
        while True:
            i = self.buf.find(b"\n")
            if i >= 0:
                raw = bytes(self.buf[:i])
                del self.buf[:i + 1]
                return self.at, raw.removesuffix(b"\r").decode("utf-8", "strict")
            remain = end - now()
            if remain <= 0 or not select.select([self.out], [], [], remain / 1e9)[0]:
                return None
            try:
                chunk = os.read(self.out, 8192)
            except BlockingIOError:
                continue
            self.at = now()
            need(chunk, "engine closed response pipe")
            self.buf.extend(chunk)
            need(len(self.buf) <= 65536, "oversized response")

    def receive(self, end, messages):
        while True:
            row = self.line(end)
            if row is None:
                return None
            at, line = row
            need(at <= end, "reply after deadline")
            if HASH.fullmatch(line) or not line.startswith(("MESSAGE ", "DEBUG ")):
                return row
            need(not re.search(r"failed|fallback|error|unknown|disabled:|cannot|unable|internal config",
                               line, re.I), "engine warning or fallback")
            if line.startswith("MESSAGE Load config from "):
                need(Path(line[25:].strip('"')).name == CFG, "unexpected configuration")
                line = f"MESSAGE Load config from {CFG}"
            if "load weight from " in line:
                name = Path(line.split("load weight from ", 1)[1].strip('"')).name
                need(name in NETWORKS[self.m["rule"]], "wrong network for rule")
                line = f"MESSAGE mix9svq nnue: load weight from {name}"
            need(len(messages) < 512 and len(line) < 8192, "excessive diagnostics")
            messages.append(line)

    def setup(self):
        ops = commands(self.m)
        end = now() + 30_000 * NS
        messages = []
        self.send(ops[0], end)
        row = self.receive(end, messages)
        need(row and row[1] == "OK", "START rejected or timed out")
        self.send("\n".join(ops[1:]), end)
        row = self.receive(end, messages)
        need(row and row[1] == "OK", "RESTART rejected or timed out")
        row = self.receive(end, messages)
        need(row and ABOUT.fullmatch(row[1]), "invalid or missing Rapfi identity")
        self.about = row[1]
        need(any(f'version="{version}' in self.about and self.m["assets"][MODEL] == digest
                 for version, digest in CLASSICAL.items()), "config/model version mismatch")
        expected = {"MESSAGE Load config from config.toml", "MESSAGE Evaluator set to mix9svq.",
                    "MESSAGE Transposition table cleared.",
                    *(f"MESSAGE mix9svq nnue: load weight from {name}" for name in NETWORKS[self.m["rule"]])}
        need(expected <= set(messages) and any(x.startswith("MESSAGE Evaluator Eval[Black]: ")
             for x in messages), "unproven evaluator or reset")
        need(not self.buf and sorted(os.sched_getaffinity(self.proc.pid)) == self.m["cpus"],
             "setup desynchronized or affinity changed")
        return dict(t="ready", role=self.role, about=self.about, commands=ops, messages=messages)

    def fence(self, messages):
        # Both versions can drop a command just after emitting the coordinate.
        # Only ABOUT is idempotently retried. The distinct FIFO hash marker
        # drains surplus identity responses, never a second decision command.
        end = now() + 3_000 * NS
        sent = seen = 0
        while not seen and now() < end:
            self.send("ABOUT", end)
            sent += 1
            row = self.receive(min(end, now() + 50 * NS), messages)
            if row:
                need(row[1] == self.about, "stale data or changed engine identity")
                seen += 1
        need(seen, "post-move readiness timeout")
        self.send("YXSHOWHASHUSAGE", end)
        while True:
            row = self.receive(end, messages)
            need(row, "post-move queue timeout")
            if row[1] == self.about:
                seen += 1
                need(seen <= sent, "unmatched ABOUT reply")
                continue
            need(HASH.fullmatch(row[1]) and not self.buf, "extra data or bad queue marker")
            return dict(about_sent=sent, about_seen=seen, marker=row[1])

    def move(self, command):
        need(not self.buf and not select.select([self.out], [], [], 0)[0], "unsolicited data")
        messages = []
        start = now()
        end = start + self.m["turn_ms"] * NS
        self.send(command, end)
        row = self.receive(end, messages)
        need(row, "move timeout")
        at, reply = row
        need(COORD.fullmatch(reply), "malformed or out-of-range move")
        diag = self.fence(messages)
        return dict(xy=list(map(int, reply.split(","))), reply=reply, messages=messages,
                    start_ns=start, read_ns=at, elapsed_ns=at - start, **diag)

    def close(self):
        proc = self.proc
        ok = False
        try:
            if proc.poll() is None:
                self.send("END", now() + 2_000 * NS)
                proc.wait(timeout=3)
                ok = not self.buf and os.read(self.out, 1) == b""
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            proc.wait()
            proc.stdin.close()
            proc.stdout.close()
        self.stderr.seek(0)
        digest = hashlib.file_digest(self.stderr, "sha256").hexdigest()
        self.stderr.close()
        return dict(t="close", role=self.role, exit=proc.returncode, stderr_sha256=digest, clean=ok)


def fixture(m, digest, n):
    entry = m["openings"][(n-1)//2]
    return dict(t="start", manifest_sha256=digest, game=n, opening_id=entry["id"],
                candidate_color=1 + (n-1) % 2), entry["moves"]


def play(path, root, m, digest, n):
    first, opening = fixture(m, digest, n)
    moves = list(opening)
    grid = board(moves, m["rule"])
    engines, used = {}, set()
    active, errors = "setup", []
    result, reason = "invalid", "not started"
    with path.open("xb") as f:
        append(f, first)
        syncdir(path.parent)
        try:
            check_stage(root, m)
            for role in ROLES:
                active = role + " setup"
                engines[role] = Engine(root, role, m)
                append(f, engines[role].setup())
            while len(moves) < SIZE**2:
                ply = 1 + len(moves)
                color = 1 + len(moves) % 2
                role = "candidate" if color == first["candidate_color"] else "baseline"
                active = f"{role} ply {ply}"
                cmd = decision(moves, role not in used)
                info = dict(ply=ply, role=role, color=color)
                status(path.parent, state="playing", game=n, **info)
                append(f, dict(t="intent", command=cmd, **info))
                row = engines[role].move(cmd)
                append(f, dict(t="move", **info, **row))
                won = place(grid, row["xy"], color, m["rule"])
                moves.append(row["xy"])
                used.add(role)
                if won:
                    result = "win" if role == "candidate" else "loss"
                    reason = "five"
                    break
            else:
                result, reason = "draw", "full"
        except (Exception, KeyboardInterrupt) as exc:
            errors.append(active + ": " + (str(exc) if type(exc) is ValueError else type(exc).__name__))
        finally:
            for role, engine in engines.items():
                try:
                    row = engine.close()
                    append(f, row)
                    if not row["clean"] or row["exit"] != 0 or row["stderr_sha256"] != EMPTY:
                        errors.append(role + " unclean shutdown")
                except Exception as exc:
                    errors.append(role + " close: " + type(exc).__name__)
        try:
            check_stage(root, m)
        except (OSError, ValueError) as exc:
            errors.append("post-game runtime verification: " + type(exc).__name__)
        if errors:
            result, reason = "invalid", "; ".join(errors)
        append(f, dict(t="end", result=result, reason=reason, plies=len(moves)))
    return result


def previous(out, ledger, m, digest):
    # Only a committed game boundary is resumable. A torn journal, new
    # uncommitted game, changed digest or prior technical fault blocks rerun.
    need(not (out / "summary.json").exists(), "series is already closed")
    ledger.seek(0)
    receipts = ledger.readlines()
    need(len(receipts) <= 2 * len(m["openings"]), "too many receipts")
    files, results = {}, []
    for n, line in enumerate(receipts, 1):
        path = out / f"game-{n:03}.jsonl"
        need(not path.is_symlink() and path.is_file(), "missing or linked game")
        h = filehash(path)
        need(line == pack(dict(file=path.name, sha256=h, manifest_sha256=digest)),
             "changed or torn receipt")
        rows = path.read_bytes().splitlines(keepends=True)
        need(rows and rows[0] == pack(fixture(m, digest, n)[0]) and rows[-1].endswith(b"\n"),
             "game header or closure mismatch")
        end = parse(rows[-1])
        need(end["t"] == "end" and end["result"] in ("win", "draw", "loss"),
             "prior game invalid; do not replay it")
        files[path.name] = h
        results.append(end["result"])
    need(set(files) == {p.name for p in out.glob("game-*")},
         "uncommitted or unexpected game: preserve it and stop")
    return files, results


def report(digest, files, results, planned):
    invalid = results.count("invalid")
    return dict(manifest_sha256=digest, files=files, wins=results.count("win"),
                losses=results.count("loss"), draws=results.count("draw"), invalid=invalid,
                planned=planned, completed=len(results)-invalid,
                state="invalid" if invalid else "complete" if len(results) == planned else "paused")


def run(a):
    need(sys.platform == "linux", "live match requires Linux")
    out = a.output
    need(not out.is_symlink(), "symlink output refused")
    need(not a.prepare_only or not a.resume, "cannot prepare an existing match")
    need(not a.manifest_sha256 or a.resume, "manifest pin is for resume only")
    if a.mode == "acceptance":
        need(a.rule in ("standard", "freestyle"), "Renju is diagnostic only")
        need(a.prepare_only or (a.resume and a.manifest_sha256),
             "prepare before acceptance, then resume with --manifest-sha256")
    raw = a.openings.read_bytes()
    current = inputs(a, raw)
    doc, openings = out / "manifest.json", out / "openings.json"
    if a.resume:
        need(all(p.is_file() and not p.is_symlink() for p in (doc, openings, out / ".lock")),
             "resume requires the original manifest, openings and receipts")
    else:
        out.mkdir(mode=0o700)
        syncdir(out.parent)
    with (out / ".lock").open("r+b" if a.resume else "x+b") as ledger:
        fcntl.flock(ledger, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if a.resume:
            m = parse(doc.read_bytes())
            expected = dict(current, nonce=m["nonce"], created_utc=m["created_utc"])
            need(pack(expected) == doc.read_bytes() and raw == openings.read_bytes(),
                 "input, protocol, host affinity or manifest changed")
        else:
            m = dict(current, nonce=secrets.token_hex(32), created_utc=utc())
            once(openings, raw)
            once(doc, pack(m))
        digest = filehash(doc)
        need(not a.manifest_sha256 or digest == a.manifest_sha256, "wrong manifest pin")
        files, results = previous(out, ledger, m, digest)
        planned = 2 * len(m["openings"])
        print(json.dumps(dict(manifest_sha256=digest, mode=m["mode"], planned=planned,
                              prior_games=len(results))), flush=True)
        if a.prepare_only:
            status(out, state="prepared", manifest_sha256=digest)
            return 0
        with tempfile.TemporaryDirectory(dir=out.parent, prefix=".rapfi-stage-") as tmp:
            root = Path(tmp)
            stage(root, a, m)
            for n in range(len(results)+1, planned+1):
                if a.stop_after is not None and n > a.stop_after:
                    break
                path = out / f"game-{n:03}.jsonl"
                status(out, state="setup", game=n)
                result = play(path, root, m, digest, n)
                h = filehash(path)
                append(ledger, dict(file=path.name, sha256=h, manifest_sha256=digest))
                files[path.name] = h
                results.append(result)
                print(json.dumps(dict(game=n, result=result, sha256=h)), flush=True)
                if result == "invalid":
                    break
        summary = report(digest, files, results, planned)
        if summary["state"] != "paused":
            once(out / "summary.json", pack(summary))
            print(json.dumps({"summary_sha256": filehash(out / "summary.json")}), flush=True)
        status(out, **summary)
        print(json.dumps(summary), flush=True)
        return 2 if summary["invalid"] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate", "config-dir", "openings", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--rule", choices=RULES, default="standard")
    parser.add_argument("--mode", choices=("diagnostic", "acceptance"), default="diagnostic")
    parser.add_argument("--threads", type=int, required=True)
    parser.add_argument("--turn-ms", type=int, default=20000)
    parser.add_argument("--margin-ms", type=int, default=500)
    parser.add_argument("--hash-kib", type=int, default=131072)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--allow-selfplay", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--manifest-sha256")
    parser.add_argument("--stop-after", type=int, help="pause at this absolute game number")
    args = parser.parse_args()
    try:
        need(args.stop_after is None or args.stop_after > 0, "invalid game count")
        return run(args)
    except (ValueError, TypeError, KeyError, IndexError, OSError, RecursionError) as ex:
        print("Match refused:", ex, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
