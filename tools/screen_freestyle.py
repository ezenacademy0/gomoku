#!/usr/bin/env python3
"""Replay or create a registered Freestyle F1 screen. No engine runs by default."""
from __future__ import annotations

from argparse import ArgumentParser, Namespace
from contextlib import contextmanager
import fcntl
from hashlib import shake_256
from itertools import product
import os
from pathlib import Path
import re
import signal
import tempfile

import rapfi_match as core
from rapfi_match import need, pack, parse, sha

PREREG = "03828cddfb22818316b72ad35ce82c3451620f02fc30cd7a5deb8ac292bc4d23"
STOCK = "ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
TOOLS = {"rapfi_match.py": "ce0de933d3b0eb0a8652bc51124ba7f15d82fd91ed703c88ba5155037ea931b6",
         "renju_referee.py": "f47e0120d69bb1bb7e5adf153990842d0c329e9c0572cd17b83cc8082de40e58"}
ASSETS = {**core.PINNED, core.MODEL: core.CLASSICAL["0.44.01"]}
NET = core.NETWORKS["freestyle"][0]
LENGTHS = (7, 8, 15, 16, 17, 18)
MAXIMUM, CAP = 500_000, 2048
PROFILE = dict(rule="freestyle", size=15, strength=100, threads=1, hash_kib=32768,
               turn_ms=20000, engine_ms=15000, margin_ms=5000, pondering=False, cpus=[2])
REGION = set(product(range(3, 12), repeat=2))
NEAR = {p: {q for q in REGION if max(abs(p[0]-q[0]), abs(p[1]-q[1])) == 1}
        for p in REGION}
LINES = {p: set() for p in REGION}
for x, y in product(range(15), repeat=2):
    for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
        if 0 <= x+4*dx < 15 and 0 <= y+4*dy < 15:
            line = frozenset((x+i*dx, y+i*dy) for i in range(5))
            for point in line & REGION:
                LINES[point].add(line)


def registration(folder):
    raw = (folder / "preregistration.json").read_bytes()
    need(sha(raw) == PREREG, "preregistration drift")
    for name, digest in parse(raw).items():
        need(core.filehash(folder / name) == digest, "changed " + name)
    files = {Path(mod.__file__).name: core.filehash(Path(mod.__file__))
             for mod in (core, core.renju_referee)}
    need(files == TOOLS, "wrong shared runner")
    return dict(format="freestyle-f1-screen", preregistration_sha256=PREREG,
                selector_sha256=core.filehash(Path(__file__)), tools=TOOLS, assets=ASSETS,
                stock_sha256=STOCK, profile=PROFILE, max_depth=13)


def draw(seed, k):
    n = LENGTHS[k % len(LENGTHS)]
    entropy = shake_256(b"gomoku:freestyle:F1\x00" + seed + k.to_bytes(4, "big")).digest(4*(n-1))
    pts = [(7, 7)]
    frontier = NEAR[pts[0]].copy()
    for i in range(0, len(entropy), 4):
        choice = int.from_bytes(entropy[i:i+4], "big") % len(frontier)
        pts.append(sorted(frontier)[choice])
        frontier.update(NEAR[pts[-1]])
        frontier.difference_update(pts)
    return pts


def key(pts):
    # Same coordinate/color convention as the committed exclusion fingerprints.
    forms = []
    for t, sx, sy in product((0, 1), (-1, 1), (-1, 1)):
        view = sorted((sx*p[t], sy*p[1-t], i % 2) for i, p in enumerate(pts))
        x0, y0, c0 = view[0]
        forms.append([(x-x0, y-y0, c ^ c0) for x, y, c in view])
    return sha(pack(min(forms)))


def admissible(pts):
    if len(set(pts)) != len(pts) or not set(pts) <= REGION:
        return False
    black, white = set(pts[::2]), set(pts[1::2])
    twos, three = [0, 0], False
    for line in set().union(*(LINES[p] for p in pts)):
        b, w = len(black & line), len(white & line)
        if b and w:
            continue
        if b+w >= 4:
            return False
        if b+w == 3:
            three = True
        if b+w == 2:
            twos[int(w > 0)] += 1
    return three and min(twos) >= 2


def stream(seed, blocked):
    seen = set()
    for k in range(MAXIMUM):
        pts = draw(seed, k)
        if not admissible(pts):
            continue
        identity = key(pts)
        if identity in seen or any(key(pts[:j]) in blocked for j in range(6, len(pts)+1)):
            continue
        moves = [list(p) for p in pts]
        core.board(moves, "freestyle")     # check every prefix, not just the last stone
        seen.add(identity)
        yield dict(t="intent", trial=len(seen), k=k, key=identity), moves
        if len(seen) >= CAP:
            return


def classify(lines):
    """Only completed iterations count. The final Speed line is not another iteration."""
    values, mate = {}, False
    for line in lines:
        need(type(line) is str and line.startswith(("MESSAGE ", "DEBUG ")), "unexpected diagnostic")
        need(not re.search(r"(?i)failed|fallback|error|unknown|disabled:|cannot|unable|internal config|pondering", line),
             "unsafe diagnostic")
        match = re.match(r"MESSAGE Depth (\d+)-\d+ \| Eval (\S+) \|", line)
        if match:
            depth = int(match[1])
            need(max(values, default=0) < depth <= 13, "duplicate or out-of-order depth")
            tok = match[2]
        elif line.startswith("MESSAGE Speed ") and " | Depth " in line:
            summary = re.search(r" \| Depth \d+-\d+ \| Eval (\S+) \|", line)
            need(summary, "malformed final depth")
            tok = summary[1]
        else:
            need("Depth " not in line and " | Eval " not in line, "malformed depth")
            continue
        if re.fullmatch(r"[+-]?M(?:\d+|\*)", tok):
            mate = True
            score = tok
        else:
            need(re.fullmatch(r"[+-]?\d+", tok), "unknown evaluation")
            score = int(tok)
        if match:
            values[depth] = score
    scores = [values.get(d) for d in (7, 10, 13)]
    if mate:
        reason = "mate"
    elif None in scores:
        reason = "early"
    elif max(abs(scores[0]), abs(scores[1])) > 350 or not 75 <= abs(scores[2]) <= 250:
        reason = "outside"
    else:
        reason = "eligible"
    return reason, scores


class Picker:
    """First of each stratum plus the earliest surplus, never best-by-score."""
    def __init__(self):
        self.first = {}
        self.extra = None
        self.total = 0
        self.counts = dict(mate=0, early=0, outside=0, eligible=0)

    def complete(self):
        return self.extra is not None and len(self.first) == 4

    def consume(self, intent, moves, reason, scores):
        need(not self.complete() and intent["trial"] == self.total + 1, "past stopping point or gap")
        self.total += 1
        self.counts[reason] += 1
        if reason == "eligible":
            item = dict(trial=self.total, k=intent["k"], moves=moves, depths=scores)
            stratum = (len(moves) % 2, scores[2] > 0)
            if stratum not in self.first:
                self.first[stratum] = item
            elif self.extra is None:
                self.extra = item

    def output(self):
        if not self.complete():
            return None, []
        chosen = sorted([*self.first.values(), self.extra], key=lambda item: item["trial"])
        openings = [dict(id="f1-%06d" % item["k"], moves=item["moves"]) for item in chosen]
        split = pack(dict(rule="freestyle", size=15, openings=openings))
        core.fixtures(split, "freestyle", True)
        return split, [{k: item[k] for k in ("trial", "k", "depths")} for item in chosen]


def check_result(row, trial, moves):
    need(set(row) == {"trial", "t", "about", "setup", "decision", "close"}
         and row["t"] == "result" and type(row["trial"]) is int and row["trial"] == trial,
         "unknown outcome or trial mismatch")
    need(core.ABOUT.fullmatch(row["about"]) and 'version="0.44.01' in row["about"],
         "not development Rapfi")
    setup = row["setup"]
    required = {"MESSAGE Load config from config.toml", "MESSAGE Evaluator set to mix9svq.",
                "MESSAGE mix9svq nnue: load weight from " + NET, "MESSAGE Transposition table cleared."}
    need(required <= set(setup) and any(x.startswith("MESSAGE Evaluator Eval[Black]: ") for x in setup)
         and any(x.startswith("MESSAGE mix9svq nnue: weight loaded in ") for x in setup),
         "missing network or warmup")
    need(all("load weight from " not in x or x == "MESSAGE mix9svq nnue: load weight from " + NET
             for x in setup), "foreign network")
    need(not any(re.search(r"(?i)failed|fallback|error|unknown|cannot|unable|internal config", x)
                 for x in setup), "setup warning")
    decision = row["decision"]
    need(core.COORD.fullmatch(decision["reply"]) and
         pack(decision["xy"]) == pack(list(map(int, decision["reply"].split(",")))) and
         decision["xy"] not in moves, "malformed or occupied decision")
    need(all(type(decision[k]) is int for k in ("elapsed_ns", "start_ns", "read_ns", "about_seen", "about_sent"))
         and 0 < decision["elapsed_ns"] == decision["read_ns"] - decision["start_ns"] <= 20000*core.NS
         and 1 <= decision["about_seen"] <= decision["about_sent"] and core.HASH.fullmatch(decision["marker"]),
         "clock or response queue error")
    need(pack(row["close"]) == pack(dict(t="close", role="baseline", exit=0, clean=True,
                                          stderr_sha256=core.EMPTY)), "bad process exit")
    return classify(decision["messages"])


@contextmanager
def runtime(folder, stock, assets):
    need(sorted(os.sched_getaffinity(0)) == [2], "run under taskset -c 2")
    need(core.filehash(stock) == STOCK, "only pinned unmodified development stock is permitted")
    a = Namespace(baseline=stock, candidate=stock, config_dir=assets, mode="diagnostic",
                  allow_selfplay=True, **PROFILE)
    spec = pack(dict(rule="freestyle", size=15, openings=[dict(id="identity-only", moves=[])]))
    m = core.inputs(a, spec)
    need(m["assets"] == ASSETS and m["code"] == TOOLS and
         all(m[role+"_sha256"] == STOCK for role in core.ROLES) and
         all(m[k] == v for k, v in PROFILE.items()), "profile mismatch")
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        root = Path(tmp).resolve()
        # Stage just the single stock process. No opponent or candidate ever starts.
        d = root / "baseline"
        d.mkdir(mode=0o700)
        expected = {"engine": STOCK, **ASSETS}
        for name, digest in expected.items():
            data = (stock if name == "engine" else assets/name).read_bytes()
            need(sha(data) == digest, "changed staging bytes")
            core.once(d / name, data)
            (d / name).chmod(0o500 if name == "engine" else 0o400)

        def identity():
            result = {}
            for p in d.iterdir():
                st = p.lstat()
                result[p.name] = (st.st_dev, st.st_ino, st.st_size, st.st_ctime_ns)
            return result
        pinned = identity()

        def query(trial, moves):
            need(identity() == pinned, "staged input changed")
            engine = core.Engine(root, "baseline", m)
            try:
                ready = engine.setup()
                decision = engine.move("INFO max_depth 13\n" + core.decision(moves, True))
            finally:
                close = engine.close()
            need(identity() == pinned, "staged input changed")
            return dict(t="result", trial=trial, about=ready["about"], setup=ready["messages"],
                        decision=decision, close=close)

        yield query
        need(identity() == pinned and all(core.filehash(d/name) == h for name, h in expected.items()),
             "staged input changed")


def row_from(raw):
    need(raw and len(raw) < (1 << 20), "incomplete or oversized record")
    obj = parse(raw)
    need(pack(obj) == raw, "torn or noncanonical record")
    return obj


def replay(journal, seq, reg):
    journal.seek(0)
    head = row_from(journal.readline())
    need(head == dict(t="f1", registration_sha256=reg), "different preflight")
    picker = Picker()
    for line in journal:
        item = next(seq, None)
        need(item and not picker.complete(), "journal extends beyond stopping point")
        intent, moves = item
        need(pack(row_from(line)) == pack(intent), "unexpected trial order or key")
        evidence = row_from(journal.readline())
        reason, scores = check_result(evidence, intent["trial"], moves)
        picker.consume(intent, moves, reason, scores)
    return picker


def materialize(folder, picker, reg, live):
    split, chosen = picker.output()
    receipt = dict(format="freestyle-f1-receipt", registration_sha256=reg,
                   journal_sha256=core.filehash(folder / "stock.jsonl"),
                   state="complete" if split else "exhausted", trials=picker.total,
                   counts=picker.counts, chosen=chosen, split_sha256=sha(split) if split else None)
    final = pack(receipt)
    if split is None:
        need(not (folder / "openings.json").exists(), "unearned split")
    for name, data in (("openings.json", split), ("receipt.json", final)):
        if data is None:
            continue
        path = folder / name
        if live and not path.exists():
            core.once(path, data)
        need(path.read_bytes() == data, "tampered " + name)
    print(receipt["state"], "trials", picker.total, "split", receipt["split_sha256"],
          "journal", receipt["journal_sha256"], "receipt", sha(final))


def execute(args, reg):
    folder = args.folder
    seed = (folder / "seed.bin").read_bytes()
    blocked = parse((folder / "blocked.json").read_bytes())
    need(len(seed) == 32 and len(blocked) == 1948 and blocked == sorted(set(blocked)), "bad inputs")
    seq = stream(seed, set(blocked))
    live = args.stock is not None
    stop = False

    def pause(*_):
        nonlocal stop
        stop = True
    if live:
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, pause)
    path = folder / "stock.jsonl"
    new = live and not path.exists()
    if args.expect_receipt:
        need(not live and core.filehash(folder / "receipt.json") == args.expect_receipt,
             "external receipt digest mismatch")
    if new:
        need(not (folder / "receipt.json").exists() and not (folder / "openings.json").exists(),
             "previous run missing journal")
    mode = "x+b" if new else "r+b" if live else "rb"
    with path.open(mode) as journal:
        fcntl.flock(journal, (fcntl.LOCK_EX if live else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        if new:
            core.append(journal, dict(t="f1", registration_sha256=reg))
            core.syncdir(folder)
        picker = replay(journal, seq, reg)
        prior = picker.total
        finished = picker.complete() or prior == CAP
        if not finished and (not live or (folder/"receipt.json").exists()):
            need(next(seq, None) is None, "screen not complete")
            finished = True
        if not finished and live:
            need(not (folder / "receipt.json").exists() and not (folder / "openings.json").exists(),
                 "premature terminal evidence")
            with runtime(folder, args.stock, args.assets) as query:
                while not picker.complete() and picker.total < CAP:
                    if stop or (folder/"PAUSE").exists() or picker.total-prior >= args.max_new:
                        print("paused", picker.total, "journal", core.filehash(path), flush=True)
                        return
                    item = next(seq, None)
                    if item is None:
                        break
                    intent, moves = item
                    core.append(journal, intent)
                    row = query(intent["trial"], moves)
                    reason, scores = check_result(row, intent["trial"], moves)
                    core.append(journal, row)
                    picker.consume(intent, moves, reason, scores)
                    if picker.total % 32 == 0:
                        print("completed", picker.total, flush=True)
        need(sha(pack(registration(folder))) == reg, "registration drift")
        materialize(folder, picker, reg, live)


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--folder", type=Path, required=True)
    p.add_argument("--registration", help="external SHA-256 of registration.json")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--register", action="store_true")
    g.add_argument("--audit", action="store_true")
    g.add_argument("--stock", type=Path, help="explicit live mode: path to trusted stock only")
    p.add_argument("--assets", type=Path)
    p.add_argument("--expect-receipt", help="optional external SHA-256 checked during --audit")
    p.add_argument("--max-new", type=int, default=CAP, help="pause after N new trials")
    a = p.parse_args()
    try:
        reg = pack(registration(a.folder))
        path = a.folder / "registration.json"
        need(bool(a.stock) == bool(a.assets) and 1 <= a.max_new <= CAP, "bad mode or step limit")
        need(not a.expect_receipt or a.audit, "--expect-receipt requires --audit")
        if a.register:
            need(not (a.folder/"stock.jsonl").exists(), "cannot register after starting")
            core.once(path, reg)
        need(path.read_bytes() == reg, "different registration file")
        print("registration", sha(reg), flush=True)
        if a.audit or a.stock:
            need(a.registration == sha(reg), "supply the pinned --registration hash")
            execute(a, sha(reg))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
