#!/usr/bin/env python3
"""One-process protocol and PV checks for the opt-in Pro opening patch.

This is a fixed-depth correctness test, not a game or a strength benchmark.
Inputs are two local executable files and a verified Rapfi NNUE runtime folder.
"""
import argparse
import hashlib
import json
from pathlib import Path
from queue import Empty, Queue
import re
import subprocess
from threading import Thread
from time import monotonic

CENTER = (7, 7)
STANDARD_WEIGHT = "mix9svqstandard_bs15.bin.lz4"
MODES = {"YXPRO": 3, "YXLONGPRO": 4}
MOVE = re.compile(r"(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def coord(s):
    check(MOVE.fullmatch(s), "bad coordinate: " + s)
    return tuple(map(int, s.split(",")))


def distance(p):
    return max(abs(p[0] - 7), abs(p[1] - 7))


def position(moves, command="BOARD"):
    """Chronological EGC dialect, with 1=self, 2=opponent."""
    lines = ["BOARD" if command == "BOARD" else "YXBOARD"]
    for i, (x, y) in enumerate(moves):
        lines.append(f"{x},{y},{1 + ((len(moves) - i) % 2)}")
    lines.append("DONE")
    if command != "BOARD":
        lines.append(command)
    return "\n".join(lines)


def verify(moves, command, answer, pvs):
    """Validate every printed line, not just the final coordinate."""
    check(command == "BOARD" or command in MODES, "unknown command")
    check(len(moves) in (1, 2) and moves[0] == CENTER, "bad input")
    check(pvs and pvs[-1] and pvs[-1][0] == answer, "absent or inconsistent PV")
    restricted = MODES.get(command)
    checked = 0
    for pv in pvs:
        check(pv, "empty PV")
        line = moves + pv
        check(all(type(z) is int and 0 <= z < 15 for p in line for z in p), "invalid point")
        check(len(set(line)) == len(line), "PV repeats a stone")
        if len(line) >= 3:
            checked += 1
            if restricted:
                check(distance(line[2]) >= restricted,
                      f"{command} contains prohibited B3 in {line}")
    check(checked > 0, "no actual B3 seen, inconclusive")
    return checked


class Probe:
    """Dedicated test client; no rewinds, no retries of decisions."""

    def __init__(self, engine, runtime):
        self.engine = engine
        self.runtime = runtime
        self.lines = Queue()
        self.loaded = False

    def __enter__(self):
        self.p = subprocess.Popen(
            [str(self.engine), "--config", "config.toml"], cwd=self.runtime,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8")
        def reader():
            try:
                for line in self.p.stdout:
                    self.lines.put(line.strip())
            finally:
                self.lines.put(None)
        self.reader = Thread(target=reader, daemon=True)
        self.reader.start()
        try:
            self.send("ABOUT\nSTART 15")
            self.identity = self.read(monotonic() + 15)
            check(self.identity.startswith('name="Rapfi"'), self.identity)
            check(self.read(monotonic() + 15) == "OK", "startup failure")
            self.send("INFO rule 1\nINFO thread_num 1\nINFO strength 100\n"
                      "INFO pondering 0\nINFO show_detail 2")
            return self
        except BaseException:
            self.__exit__(True, None, None)
            raise

    def __exit__(self, typ, *_):
        try:
            if typ is not None:
                self.p.kill()
            else:
                self.send("END")
            self.p.wait(timeout=5)
        finally:
            if self.p.poll() is None:
                self.p.kill()
                self.p.wait()
            self.reader.join(timeout=2)
            self.p.stdin.close()
            self.p.stdout.close()
        if typ is None:
            check(self.p.returncode == 0, "unclean engine exit")
            check(self.lines.get(timeout=2) is None, "unexpected trailing output")

    def send(self, commands):
        self.p.stdin.write(commands + "\n")
        self.p.stdin.flush()

    def read(self, until):
        while True:
            check(monotonic() < until, "protocol timeout")
            s = self.lines.get(timeout=max(0, until - monotonic()))
            check(s is not None, "premature engine exit")
            if "load weight from" in s and STANDARD_WEIGHT in s:
                self.loaded = True
            if s.startswith("MESSAGE Transposition table full:"):
                return s
            if s.startswith("MESSAGE "):
                check(not re.search("fail|fallback|disabled|unknown|internal config", s, re.I), s)
                continue
            return s

    def fence(self):
        # The protocol can drop a token just after printing a best move.
        # Retry *only* the read-only ABOUT and drain it with a distinct marker.
        deadline = monotonic() + 5
        attempts = 0
        while True:
            check(monotonic() < deadline, "no idle acknowledgement")
            self.send("ABOUT")
            attempts += 1
            try:
                s = self.read(min(deadline, monotonic() + .15))
            except Empty:
                continue
            check(s == self.identity, "unexpected data before idle fence: " + s)
            break
        self.send("YXSHOWHASHUSAGE")
        s = self.read(deadline)
        while s == self.identity:
            attempts -= 1
            check(attempts > 0, "duplicate identity")
            s = self.read(deadline)
        check(s.startswith("MESSAGE Transposition table full:"), "missing idle fence")

    def decision(self, moves, command, depth):
        self.send(f"INFO max_depth {depth}\n" + position(moves, command))
        pvs, depths = [], []
        deadline = monotonic() + 15
        while True:
            s = self.read(deadline)
            if s.startswith("INFO BESTLINE "):
                pvs.append([coord(v) for v in s.split()[2:]])
            elif s.startswith("INFO DEPTH "):
                depths.append(int(s.split()[-1]))
            elif s.startswith("INFO "):
                continue
            else:
                answer = coord(s)
                break
        check(self.loaded, "missing Standard NNUE load")
        check(depths == list(range(2, depth + 1)) and len(depths) == len(pvs),
              f"incomplete depth sequence: {depths}")
        checked = verify(moves, command, answer, pvs)
        self.fence()
        return {"move": answer, "pv_b3": [p[2 - len(moves)] if len(p) + len(moves) >= 3 else None
                                          for p in pvs], "checked": checked}

    def reject(self, commands):
        self.send(commands)
        s = self.read(monotonic() + 10)
        check(s.startswith("ERROR Pro needs "), "unexpected rejection: " + s)
        self.fence()


def run(stock, candidate, runtime, full):
    report = {
        "kind": "opening-probe", "games": 0, "qualification": False,
        "depth": 10, "threads": 1, "strength": 100, "size": 15,
        "hashes": {"stock": digest(stock), "candidate": digest(candidate),
                   **{name: digest(runtime / name)
                      for name in ("config.toml", "model210901.bin", STANDARD_WEIGHT)}},
    }
    with Probe(stock, runtime) as q:
        report["stock_w2"] = q.decision([CENTER], "BOARD", 10)
    with Probe(candidate, runtime) as q:
        report["candidate_w2_off"] = q.decision([CENTER], "BOARD", 10)
        check(report["stock_w2"] == report["candidate_w2_off"],
              "unrestricted W2/B3 depth traces differ (test this patch alone)")
        # Interleave variants and ordinary calls in a single loaded engine.
        for mode in MODES:
            report[mode] = q.decision([CENTER], mode, 10)
        report["ordinary_after_pro"] = q.decision([CENTER], "BOARD", 10)
        report["ordinary_after_pro"]["central_reply_seen"] = any(
            p and distance(p) < 3 for p in report["ordinary_after_pro"]["pv_b3"])
        check(report["ordinary_after_pro"]["central_reply_seen"], "possible leaked opening mask")
        bad = [
            "YXBOARD\nDONE\nYXPRO",
            position([(6, 7)], "YXLONGPRO"),
            position([CENTER, (8, 8), (10, 10)], "YXPRO"),
            "INFO rule 0\n" + position([CENTER], "YXPRO"),
            "INFO rule 1\nYXBLOCK\n2,2\nDONE\n" + position([CENTER], "YXLONGPRO"),
            "YXBLOCKRESET\nINFO pondering 1\n" + position([CENTER], "YXPRO"),
            "INFO pondering 0\nYXBOARD\n7,7,1\n7,6,1\nDONE\nYXPRO",
        ]
        for case in bad:
            q.reject(case)
        report["rejections"] = len(bad)
        # Force a narrow candidate heuristic. Every single available W2 must
        # still admit a legal B3, including Long Pro with no central candidates.
        q.send("INFO caution_factor 0")
        points = [(x, y) for x in range(15) for y in range(15) if (x, y) != CENTER] if full else [
            (7, 6), (0, 0), (14, 7), (5, 5), (7, 4), (11, 7)]
        routes = {}
        for name, d in MODES.items():
            replies = []
            for white in points:
                r = q.decision([CENTER, white], name, 2)
                replies.append((white, r["move"]))
            routes[name] = {"legal_b3": len(replies), "minimum_distance": d,
                            "reply_pairs": replies}
        report["root_replies"] = routes
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--all-replies", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.stock.resolve(), args.candidate.resolve(),
                         args.runtime.resolve(), args.all_replies), separators=(",", ":")))
