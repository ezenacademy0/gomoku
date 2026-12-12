"""Supplemental Linux setup-only evidence for the frozen Rapfi v1/v2 engines."""
import argparse
import ctypes
import os
from pathlib import Path
import re
import struct
import tempfile

import rapfi_match as core
from rapfi_match import need

V1 = {"rapfi_match.py": "ce0de933d3b0eb0a8652bc51124ba7f15d82fd91ed703c88ba5155037ea931b6",
      "renju_referee.py": "f47e0120d69bb1bb7e5adf153990842d0c329e9c0572cd17b83cc8082de40e58"}
V2 = {**V1, "rapfi_release_match.py": "d1889620e881ff9183564a2ec7c81822d6d477f538a70eec71f4c3f0fd738c6a"}
CONFIG = "MESSAGE Load config from "
WEIGHT = "MESSAGE mix9svq nnue: load weight from "
EXTRA = ["YXBOARD\n7,7,2\nDONE", "TRACESEARCH", "YXHASHCLEAR", "RESTART", "ABOUT"]
EVAL = re.compile(r"MESSAGE Evaluator Eval\[Black\]: -?\d+ WR: (\d\.\d+) LR: (\d\.\d+) DR: (\d\.\d+)")
EVENT = struct.Struct("=iIII")
# Monitor all ordinary events. Reject writes, renames, deletion and queue loss.
READ_EVENTS = {0x20: "open", 0x01: "access", 0x10: "close_nowrite"}
SETTINGS = ("rule", "size", "threads", "strength", "hash_kib", "turn_ms", "margin_ms",
            "engine_ms", "pondering", "cpus")


def source_profile(args):
    """Bind to one trusted engine digest or to the exact setup profile of a pinned run."""
    if args.manifest is None:
        need(args.rule and args.engine_sha256 and not args.manifest_sha256 and not args.assets_only,
             "supply --rule and --engine-sha256, or a pinned manifest")
        return None, args.engine_sha256
    need(args.manifest_sha256 and not args.engine_sha256 and not args.rule,
         "use --manifest-sha256 with --manifest; setup parameters come from that manifest")
    raw = args.manifest.read_bytes()
    need(core.sha(raw) == args.manifest_sha256, "wrong manifest digest")
    src = core.parse(raw)
    need(type(src["schema"]) is int and src["schema"] in (1, 2), "unsupported manifest")
    v2 = src["schema"] == 2
    need(src["code"] == (V2 if v2 else V1), "different runner version")
    need(src["mode"] in (("release-diagnostic",) if v2 else ("acceptance", "diagnostic")),
         "unknown runner mode")
    if v2:
        need(core.filehash(Path(core.__file__).with_name("rapfi_release_match.py"))
             == V2["rapfi_release_match.py"], "changed v2 runner")
    return src, src[args.role + "_sha256"]


def profile(args):
    src, pin = source_profile(args)
    settings = src or dict(rule=args.rule, threads=1, hash_kib=131072, turn_ms=20000, margin_ms=500)
    if args.assets_only:
        settings = dict(src, threads=1, hash_kib=131072)
    rule = settings["rule"]
    need(rule in core.RULES, "unsupported rule")
    names = ("threads", "hash_kib", "turn_ms", "margin_ms")
    need(all(type(settings[k]) is int for k in names), "noninteger setup parameter")
    spec = core.pack(dict(rule=rule, size=15, openings=[dict(id="setup-only", moves=[])]))
    a = argparse.Namespace(baseline=args.engine, candidate=args.engine,
                           config_dir=args.config_dir, mode="diagnostic", allow_selfplay=True,
                           rule=rule, **{k: settings[k] for k in names})
    m = core.inputs(a, spec)
    need(m["code"] == V1 and m[args.role + "_sha256"] == pin, "different v1 code or executable")
    if src:
        files = src["assets"] if src["schema"] == 1 else src["assets"][args.role]
        keys = set(SETTINGS) - ({"threads", "cpus", "hash_kib"} if args.assets_only else set())
        need(files == m["assets"] and all(core.pack(src[k]) == core.pack(m[k]) for k in keys),
             "different runtime files, profile, or CPU affinity")
    return a, m, src


def watch(d):
    libc = ctypes.CDLL(None, use_errno=True)
    fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
    if fd < 0:
        raise OSError(ctypes.get_errno(), "inotify_init1 failed")
    wd = libc.inotify_add_watch(fd, os.fsencode(d), 0xfff)
    if wd < 0:
        os.close(fd)
        raise OSError(ctypes.get_errno(), "inotify_add_watch failed")
    return fd, wd


def read_events(fd, wd, names):
    events = {name: [] for name in names}
    while True:
        try:
            chunk = os.read(fd, 65536)
        except BlockingIOError:
            return events
        need(chunk, "lost watch")
        i = 0
        while i < len(chunk):
            w, mask, cookie, n = EVENT.unpack_from(chunk, i)
            i += EVENT.size
            need(i+n <= len(chunk) and w == wd and mask in READ_EVENTS and not cookie,
                 "unexpected file activity, overflow, or damaged watch")
            name = chunk[i:i+n].rstrip(b"\0").decode()
            i += n
            need(name in events, "non-staged file access")
            events[name].append(READ_EVENTS[mask])


def evidence(events, wanted):
    for name, rows in events.items():
        depth = 0
        for kind in rows:
            if kind == "open":
                depth += 1
            else:
                need(depth > 0 and kind in ("access", "close_nowrite"), "broken read sequence")
                depth -= int(kind == "close_nowrite")
        need(depth == 0, "unclosed asset")
    need(all("access" in events[k] for k in wanted), "missing required read evidence")


def selected(rows, directory, rule):
    # Compare the *original* output before v1 removes path information. The only
    # accepted representations are the exact local basename or its absolute path.
    out = {}
    for line in rows:
        if line.startswith(CONFIG):
            raw, names = line[len(CONFIG):], [core.CFG]
        elif "load weight from " in line:
            need(line.startswith(WEIGHT), "unexpected evaluator")
            raw, names = line[len(WEIGHT):], core.NETWORKS[rule]
        else:
            continue
        if raw.startswith('"') and raw.endswith('"'):
            raw = raw[1:-1]
        name = Path(raw).name
        need(name in names and raw in (name, str(directory / name)), "unexpected raw path")
        out[name] = "absolute" if Path(raw).is_absolute() else "cwd-relative"
    need(set(out) == {core.CFG, *core.NETWORKS[rule]}, "missing config or active network")
    return out


def evaluation(messages):
    rows = [x for x in messages if x.startswith("MESSAGE Evaluator Eval[Black]: ")]
    need(len(rows) == 1, "missing or ambiguous evaluator trace")
    found = EVAL.fullmatch(rows[0])
    need(found is not None, "malformed evaluator result")
    probs = list(map(float, found.groups()))
    need(all(0 <= v <= 1 for v in probs) and abs(sum(probs)-1) <= .0002, "invalid probabilities")
    return rows[0]


class Tracer(core.Engine):
    def line(self, end):
        row = super().line(end)
        if row is not None:
            self.raw.append(row[1])
        return row

    def white(self):
        end, messages = core.now() + 30_000 * core.NS, []
        self.send("\n".join(EXTRA), end)
        for text in ("OK", self.about):
            row = self.receive(end, messages)
            need(row and row[1] == text, "supplemental trace failed")
        need("MESSAGE Transposition table cleared." in messages and not self.buf, "trace reset failed")
        return messages


def observe(root, role, m):
    d = root / role
    hashes = {"engine": m[role + "_sha256"], **m["assets"]}
    required = [core.CFG, core.MODEL, *core.NETWORKS[m["rule"]]]
    core.check_stage(root, m)
    sizes = {k: (d/k).stat().st_size for k in hashes}
    # No staged content reads by the probe between watch activation and close.
    fd, wd = watch(d)
    try:
        eng = Tracer(root, role, m)
        eng.raw = []
        try:
            ready = eng.setup()
            p = Path("/proc", str(eng.proc.pid))
            need(os.readlink(p/"cwd") == str(d) and os.readlink(p/"exe") == str(d/"engine"),
                 "child cwd or executable mismatch")
            paths = selected(eng.raw, d, m["rule"])
            headers = [x.replace(str(d) + "/", "<cwd>/") for x in eng.raw
                       if x.startswith((CONFIG, WEIGHT)) or x == "MESSAGE Evaluator set to mix9svq."]
            timings = [x for x in eng.raw if re.fullmatch(
                r"MESSAGE mix9svq nnue: weight loaded in [0-9.]+(?:ms|s)", x)]
            if 'version="0.44.01' in ready["about"]:
                need(timings, "development engine did not report completed loading")
            black = evaluation(ready["messages"])
            white = evaluation(eng.white())
            need(paths == selected(eng.raw, d, m["rule"]), "load changed between traces")
        finally:
            close = eng.close()
        need(close["exit"] == 0 and close["clean"] and close["stderr_sha256"] == core.EMPTY,
             "unclean engine exit")
        events = read_events(fd, wd, hashes)
    finally:
        os.close(fd)
    core.check_stage(root, m)
    evidence(events, required)
    files = {k: dict(raw_sha256=h, bytes=sizes[k], events=events[k]) for k, h in hashes.items()}
    return dict(files=files, reported_paths=paths, selected_weights=core.NETWORKS[m["rule"]],
                other_weights_accessed=sorted(k for k in events if k not in required
                                              and k != "engine" and "access" in events[k]),
                load_markers=headers + timings, about=ready["about"], cwd_and_exe_checked=True, hashes_checked_before_and_after=True,
                setup=ready["commands"], additional_setup=EXTRA,
                evaluator_by_side_to_move={"black": black, "white": white}, close=close)


def run(args):
    need(not args.output.exists() and not args.output.is_symlink(), "refusing output overwrite")
    a, m, src = profile(args)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        root = Path(tmp).resolve()
        core.stage(root, a, m)
        report = observe(root, args.role, m)
    return dict(kind="rapfi-asset-probe-v1", competitive_plies=0, role=args.role, utc=core.utc(),
                binding=("assets-only" if args.assets_only else "profile" if src else "standalone"),
                source_manifest_sha256=args.manifest_sha256, source_schema=src and src["schema"],
                probe_sha256=core.filehash(Path(__file__)), core_code=m["code"],
                settings={k: m[k] for k in SETTINGS}, **report)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine", type=Path, required=True)
    p.add_argument("--config-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--role", choices=core.ROLES, required=True)
    p.add_argument("--manifest", type=Path)
    p.add_argument("--manifest-sha256")
    p.add_argument("--assets-only", action="store_true",
                   help="use manifest files and rule but local affinity, one thread, 128 MiB hash")
    p.add_argument("--rule", choices=core.RULES)
    p.add_argument("--engine-sha256")
    args = p.parse_args()
    try:
        blob = core.pack(run(args))
        core.once(args.output, blob)
    except (OSError, ValueError, KeyError, TypeError, struct.error) as exc:
        p.error(str(exc))
    print("setup only, 0 competitive plies; receipt sha256:", core.sha(blob))


if __name__ == "__main__":
    main()
