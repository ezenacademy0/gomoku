"""Rapfi development protocol bridge for a Renju *opening* experiment.

A single host deadline covers all requests by the active participant. A missing
or malformed line invalidates the transaction; only ABOUT can be repeated.
"""
import hashlib
import math
from pathlib import Path
from queue import Empty, Queue
import re
import subprocess
from threading import Thread
from time import monotonic_ns as now

from prepare_networks import FILES
from renju_policy import GRID, check, number, point, radius, regions

MS = 1_000_000
DEPTH = 3
HASH_KIB = 16384
NAMES = ("mix9svqrenju_bs15_black.bin.lz4", "mix9svqrenju_bs15_white.bin.lz4")
ASSETS = {Path(k).name: v for k, v in FILES.items()
          if Path(k).name in (*NAMES, "config.toml", "model210901.bin")}
ABOUT = re.compile(r'name="Rapfi", version="0\.44\.01[^"]*", author="[^"]+", country="[^"]+"')
HASH = re.compile(r"MESSAGE Transposition table full: (?:[0-9]{1,2}\.[0-9]|100\.0)%")
MOVE = re.compile(r"(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])")
DANGER = re.compile(r"failed|fallback|error|unknown|disabled:|cannot|unable|internal config", re.I)
CLEARED = "MESSAGE Transposition table cleared."
FIELDS = {"NUMPV", "DEPTH", "SELDEPTH", "NODES", "TOTALNODES", "TOTALTIME", "SPEED",
          "EVAL", "WINRATE", "BESTLINE"}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify_runtime(runtime):
    check(len(ASSETS) == 4 and all(digest(runtime / k) == v for k, v in ASSETS.items()),
          "expected the pinned development config, model and Renju weights")


def coord(s):
    check(MOVE.fullmatch(s), "bad engine coordinate")
    return tuple(map(int, s.split(",")))


def score(s):
    """Translate Yixin mate notation to an ordered integer, mover POV."""
    if re.fullmatch(r"-?(?:0|[1-9][0-9]{0,4})", s):
        v = int(s)
        check(abs(v) < 29500, "reserved engine value")
        return v
    if re.fullmatch(r"[+-]M(?:0|[1-9][0-9]{0,2})", s):
        n = int(s[2:])
        check(n < 500, "reserved mate distance")
        return (1 if s[0] == "+" else -1) * (30000-n)
    raise ValueError("unscored or wildcard variation")


def command(h, limit, count, handoff):
    """Use YXBLOCK only at the root, never stones or fictitious wall colors."""
    check(1 <= len(h) <= 6 and 1 <= count <= 225-len(h), "invalid search request")
    check(not handoff or (len(h) == 6 and limit is None and count == 1), "invalid B7")
    lines = ["YXBLOCKRESET"]
    if handoff:
        lines.append("INFO caution_factor 3")  # pinned default square3_line4
    lines.append("YXHASHCLEAR")
    if limit is not None:
        lines.extend(["YXBLOCK", *(f"{x},{y}" for x, y in GRID if radius((x, y)) > limit),
                      "DONE"])
    lines.append("BOARD" if handoff else "YXBOARD")
    # Chronological side 1 = self, not necessarily Black.
    lines.extend(f"{x},{y},{1 + (len(h)-i) % 2}" for i, (x, y) in enumerate(h))
    lines.append("DONE")
    if not handoff:
        lines.append(f"YXNBEST {count}")
    return "\n".join(lines)


def parse(lines, h, count, answer):
    """Read one complete depth. Keep each root, raw mover score and node count."""
    groups = []
    active = None
    depths, clear_count = [], 0
    for line in lines:
        if line == CLEARED:
            clear_count += 1
            continue
        if line.startswith("MESSAGE Depth "):
            m = re.match(r"^MESSAGE Depth ([0-9]+)-[0-9]+ \| Eval ", line)
            check(m, "bad depth marker")
            depths.append(int(m[1]))
            continue
        if line.startswith(("MESSAGE ", "DEBUG ")):
            check(not DANGER.search(line), "engine degraded")
            continue
        words = line.split(" ", 2)
        check(len(words) == 3 and words[0] == "INFO", "invalid search output")
        _, key, value = words
        if key == "PV" and value == "DONE":
            check(active is not None and set(active) == FIELDS, "incomplete variation")
            groups.append(active)
            active = None
        elif key == "PV":
            check(active is None and value == str(len(groups)), "variation slot mismatch")
            active = {}
        else:
            check(active is not None and key in FIELDS and key not in active,
                  "repeated or unsupported INFO")
            active[key] = value
    check(clear_count == 1 and active is None and depths == [DEPTH] and len(groups) == count,
          f"incomplete depth: clears={clear_count}, depths={depths}, roots={len(groups)}/{count}")
    rows = []
    for g in groups:
        check(g["NUMPV"] == str(count) and g["DEPTH"] == str(DEPTH), "unequal depth/width")
        for field in ("NODES", "TOTALNODES", "TOTALTIME", "SELDEPTH", "SPEED"):
            check(re.fullmatch(r"[0-9]{1,20}", g[field]), "bad search counters")
        nodes = int(g["NODES"])
        check(int(g["SELDEPTH"]) > 0 and 0 < nodes <= int(g["TOTALNODES"]), "unsearched root")
        check(math.isfinite(float(g["WINRATE"])), "invalid displayed probability")
        pv = tuple(coord(s) for s in g["BESTLINE"].split())
        check(pv and len(set(h + pv)) == len(h) + len(pv), "empty/repeated principal variation")
        rows.append([number(pv[0]), score(g["EVAL"]), nodes])
    return [number(coord(answer)), rows]


def evaluate(h, limit, count, result):
    """Check recorded roots and return their scores from Black's perspective."""
    check(isinstance(result, list) and len(result) == 2, "missing result")
    best, rows = result
    point(best)
    allowed, seen = regions(h, limit), set()
    check(isinstance(rows, list) and len(rows) == count, "wrong ranking length")
    ranks = []
    for row in rows:
        check(isinstance(row, list) and len(row) == 3, "bad ranking row")
        root, value, nodes = row
        p = point(root)
        check(type(value) is int and abs(value) <= 30000 and abs(value) != 29500
              and type(nodes) is int and nodes > 0,
              "bad score/node count")
        check(p in allowed and allowed[p] not in seen, "occupied, masked or repeated orbit")
        seen.add(allowed[p])
        ranks.append((p, -value if len(h) % 2 else value))
    top = max(r[1] for r in rows)
    check(best in {root for root, v, _ in rows if v == top},
          "final coordinate disagrees with completed native scores")
    return ranks


def setup_packet():
    return "\n".join([
        "INFO rule 4", "INFO timeout_match 0", "INFO timeout_turn 0", "INFO time_left 2147483647",
        "INFO strength 100", "INFO thread_num 1", "INFO pondering 0", f"INFO hash_size {HASH_KIB}",
        "INFO usedatabase 0", "INFO caution_factor 5", "INFO show_detail 2",
        f"INFO start_depth {DEPTH}", f"INFO max_depth {DEPTH}",
        "YXBOARD", "7,7,1", "8,7,2", "DONE", "TRACESEARCH", "YXHASHCLEAR", "RESTART", "ABOUT",
    ])


def check_startup(messages):
    configs = {Path(s.split(" from ", 1)[1].strip('"')).name for s in messages
               if s.startswith("MESSAGE Load config from ")}
    weights = {Path(s.split("load weight from ", 1)[1].strip('"')).name for s in messages
               if s.startswith("MESSAGE mix9svq nnue: load weight from ")}
    check(configs == {"config.toml"} and weights == set(NAMES)
          and "MESSAGE Evaluator set to mix9svq." in messages and CLEARED in messages
          and any(s.startswith("MESSAGE Evaluator Eval[Black]: ") for s in messages),
          "missing config, Renju weight, warmup or hash-clear confirmation")


class Engine:
    """Threaded line-oriented I/O: no POSIX-only poll, taskset or fork required."""

    def __init__(self, exe, runtime):
        self.exe, self.runtime = exe.resolve(strict=True), runtime.resolve(strict=True)
        self.inbox, self.outbox = Queue(), Queue()

    def reader(self):
        try:
            while True:
                line = self.p.stdout.readline(8193)
                if not line:
                    break
                if len(line) > 8192 or not line.endswith("\n"):
                    self.inbox.put(ValueError("oversized/unterminated engine response"))
                    return
                self.inbox.put(line.strip())
        except (OSError, UnicodeError, ValueError) as e:
            self.inbox.put(e)
        finally:
            self.inbox.put(None)

    def writer(self):
        try:
            while (packet := self.outbox.get()) is not None:
                self.p.stdin.write(packet + "\n")
                self.p.stdin.flush()
        except (OSError, ValueError) as e:
            self.inbox.put(e)

    def send(self, cmd, deadline):
        check(now() < deadline and self.p.poll() is None, "late send or closed process")
        self.outbox.put(cmd)

    def read(self, deadline):
        remaining = deadline - now()
        if remaining <= 0:
            raise Empty
        row = self.inbox.get(timeout=remaining / 1e9)
        check(row is not None and isinstance(row, str), "engine pipe closed or failed")
        check(now() <= deadline, "late engine response")
        check(not DANGER.search(row), "engine rejected command or fell back")
        return row

    def __enter__(self):
        self.sha = digest(self.exe)
        self.p = subprocess.Popen(
            [str(self.exe), "--config", "config.toml"], cwd=self.runtime,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8")
        self.threads = [Thread(target=fn, daemon=True) for fn in (self.writer, self.reader)]
        for th in self.threads:
            th.start()
        try:
            self.setup()
            return self
        except BaseException:
            self.__exit__(True, None, None)
            raise

    def setup(self):
        end, messages = now() + 30_000*MS, []

        def token():
            while True:
                s = self.read(end)
                if not s.startswith(("MESSAGE ", "DEBUG ")):
                    return s
                check(len(messages) < 512, "excess startup diagnostics")
                messages.append(s)

        self.send("START 15", end)
        check(token() == "OK", "START rejected")
        self.send(setup_packet(), end)
        check(token() == "OK", "RESTART rejected")
        self.about = token()
        check(ABOUT.fullmatch(self.about), "expected Rapfi development version")
        check_startup(messages)

    def fence(self, deadline):
        # A just-finished search may still be unwinding when the protocol sees
        # the next command. Repeat only ABOUT. Drain surplus replies with a
        # distinct FIFO marker so no search is ever issued more than once.
        sent = 0
        while True:
            self.send("ABOUT", deadline)
            sent += 1
            try:
                line = self.read(min(deadline, now() + 50*MS))
            except Empty:
                continue
            check(line == self.about, "engine not idle or identity changed")
            break
        self.send("YXSHOWHASHUSAGE", deadline)
        seen = 1
        while True:
            line = self.read(deadline)
            if line != self.about:
                check(HASH.fullmatch(line), "missing idle marker")
                return
            seen += 1
            check(seen <= sent, "extra identity data")

    def query(self, h, limit, count, handoff, deadline):
        self.send(command(h, limit, count, handoff), deadline)
        lines = []
        while True:
            reply = self.read(deadline)
            if MOVE.fullmatch(reply):
                break
            check(reply.startswith(("INFO ", "MESSAGE ", "DEBUG "))
                  and len(lines) <= 16*count + 32, "unexpected engine packet")
            lines.append(reply)
        self.fence(deadline)
        return parse(lines, h, count, reply)

    def __exit__(self, typ, *_):
        try:
            if typ is None:
                self.send("END", now() + 2_000*MS)
            elif self.p.poll() is None:
                self.p.kill()
            self.p.wait(timeout=5)
        finally:
            self.outbox.put(None)
            if self.p.poll() is None:
                self.p.kill()
                self.p.wait()
            for th in self.threads:
                th.join(timeout=2)
            self.p.stdin.close()
            self.p.stdout.close()
        if typ is None:
            check(self.p.returncode == 0 and self.inbox.get(timeout=1) is None,
                  "nonzero exit or trailing data")
            check(self.sha == digest(self.exe), "engine changed during the probe")
