#!/usr/bin/env python3
"""Independent offline replay of a sealed Rapfi match directory (stdlib only).

No engine invocation, network access, or import of the runner or its referee.
Checksummed logs establish internal consistency, not who produced them.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import sys


ROLES = ("baseline", "candidate")
RULES = {"freestyle": 0, "standard": 1, "renju": 4}
NETWORKS = {
    "standard": ("mix9svqstandard_bs15.bin.lz4",),
    "freestyle": ("mix9svqfreestyle_bsmix.bin.lz4",),
    "renju": ("mix9svqrenju_bs15_black.bin.lz4", "mix9svqrenju_bs15_white.bin.lz4"),
}
ASSETS = {"config.toml", "model210901.bin"}.union(*NETWORKS.values())
V1_CODE = {
    "rapfi_match.py": "ce0de933d3b0eb0a8652bc51124ba7f15d82fd91ed703c88ba5155037ea931b6",
    "renju_referee.py": "f47e0120d69bb1bb7e5adf153990842d0c329e9c0572cd17b83cc8082de40e58",
}
V2_CODE = {**V1_CODE,
           "rapfi_release_match.py": "d1889620e881ff9183564a2ec7c81822d6d477f538a70eec71f4c3f0fd738c6a"}
STABLE_SHA = "b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801"
SOURCES = set(V1_CODE)
# SHA-256 of independently read shared config/networks, plus each compatible
# classical file; these are inputs, not claims of binary provenance.
FIXED_ASSETS = {
    "config.toml": "32b9180c91247541d399ceef62906d5ffeb48e34eb5f261612987633820d5d3c",
    "mix9svqstandard_bs15.bin.lz4": "84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d",
    "mix9svqfreestyle_bsmix.bin.lz4": "6bc0d1b0ff8e1d857f7f412923cd458f38f1a435087c91ae71fec3676c23ef62",
    "mix9svqrenju_bs15_black.bin.lz4": "7ab8c974c30da07717ce6a504616a62ac8c981500503f0ced0fadefd3f46c5ec",
    "mix9svqrenju_bs15_white.bin.lz4": "a31f318518d3b5630489054d9eb013fd5353c553999640c2bcfd8d95e6fe4e4e",
}
MODEL_VERSIONS = {
    "2fa08cb15cf240d9533548c3e011b03d46809f6858362e97ee873d0632aa2015": "0.43.01",
    "b3425ab5dbb73b25aad6f1c816e4700438c1fca265bf7a9c42aa3c2c006444af": "0.44.01",
}
EMPTY_DIGEST = sha256(b"").hexdigest()
CELLS = frozenset((x, y) for x in range(15) for y in range(15))
AXES = ((1, 0), (0, 1), (1, 1), (1, -1))


class BadRecord(ValueError):
    """Untrusted evidence did not pass an invariant."""


def require(ok, why):
    if not ok:
        raise BadRecord(why)


def digest(data):
    return sha256(data).hexdigest()


def is_sha(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[a-f0-9]{64}", value))


def exact(a, b):
    """Never equate bool with int, int with float, or list containing either."""
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(exact(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(exact(x, y) for x, y in zip(a, b))
    return a == b


def fields(mapping, **expected):
    require(type(mapping) is dict, "JSON record is not an object")
    for k, value in expected.items():
        require(k in mapping and exact(mapping[k], value), f"unexpected or missing {k}")


def object_pairs(items):
    out = {}
    for name, value in items:
        require(name not in out, f"duplicate JSON key {name!r}")
        out[name] = value
    return out


def invalid_number(text):
    raise BadRecord("invalid JSON number: " + text)


def parse(raw):
    result = json.loads(raw.decode("utf-8"), object_pairs_hook=object_pairs,
                        parse_constant=invalid_number)
    require(type(result) is dict, "expected a JSON object")
    return result


def read(path, cap=4 << 20):
    require(path.is_file() and not path.is_symlink(), f"missing or linked file: {path.name}")
    with path.open("rb") as fh:
        data = fh.read(cap+1)
    require(0 < len(data) <= cap, f"empty or oversized file: {path.name}")
    return data


def point(value):
    require(type(value) is list and len(value) == 2
            and all(type(c) is int and 0 <= c < 15 for c in value), "invalid coordinate")
    return tuple(value)


def board_key(points):
    """Equivalent after D4, translation, stone reordering, or exchanging colors."""
    keys = []
    for order in (0, 1):
        for a, b in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            shifted = [(a*p[order], b*p[1-order], i % 2) for i, p in enumerate(points)]
            x0 = min((x for x, _, _ in shifted), default=0)
            y0 = min((y for _, y, _ in shifted), default=0)
            for c in (0, 1):
                keys.append(tuple(sorted((x-x0, y-y0, side ^ c) for x, y, side in shifted)))
    return min(keys)


@lru_cache(maxsize=450)
def windows(p, length):
    """All on-board segments of given length containing p, plus two flanks each side."""
    results = []
    for dx, dy in AXES:
        for offset in range(length):
            run = [(p[0]+dx*i, p[1]+dy*i) for i in range(-offset-2, length-offset+2)]
            segment = frozenset(run[2:-2])
            if segment <= CELLS:
                results.append((segment, {run[1], run[-2]}, {run[0], run[-1]}))
    return results


def black_renju(black, white, p):
    """Check an added black stone via independent segment enumeration.

    Distinct fours are sets of four stones, not counts of finishing cells.
    A possible open three must have a legal continuation to an open straight
    four; legal extensions are checked recursively with strictly more stones.
    """
    @lru_cache(maxsize=2048)
    def test(before, last):
        made = before | {last}
        over = False
        fours = set()
        for line, flank, _ in windows(last, 5):
            if line <= made:
                if not flank & made:
                    return "win"
                over = True
            elif not line & white and not flank & made and len(line & made) == 4:
                fours.add(line & made)
        if over or len(fours) >= 2:
            return "illegal"
        potential = defaultdict(set)
        for line, flank, beyond in windows(last, 4):
            if (flank <= CELLS and not (flank | line) & white
                    and not (flank | beyond) & made and len(line & made) == 3):
                potential[line & made].update(line - made)
        if len(potential) >= 2:
            count = 0
            for choices in potential.values():
                if any(test(made, q) == "play" for q in choices):
                    count += 1
                    if count == 2:
                        return "illegal"
        return "play"
    return test(frozenset(black), p)


def play(stones, p, color, rule):
    """Apply exactly one legal move; return whether it ends the game in a win."""
    mine, other = stones[color], stones[3-color]
    require(p in CELLS and p not in mine and p not in other, "occupied or off-board")
    if rule == "renju" and color == 1:
        result = black_renju(mine, other, p)
        require(result != "illegal", "forbidden black Renju move")
        won = result == "win"
        mine.add(p)
        return won
    mine.add(p)
    return any(line <= mine and (rule != "standard" or not flank & mine)
               for line, flank, _ in windows(p, 5))


def validate_manifest(m, opening_raw):
    fields(m, schema=1, size=15, strength=100, pondering=False)
    require(set(m) == {"schema", "mode", "rule", "size", "openings", "openings_sha256",
                       "turn_ms", "margin_ms", "engine_ms", "threads", "hash_kib", "strength",
                       "pondering", "cpus", "assets", "code", "baseline_sha256",
                       "candidate_sha256", "nonce", "created_utc"}, "unexpected manifest keys")
    require(m["mode"] in ("diagnostic", "acceptance") and m["rule"] in RULES, "mode/rule")
    for k in ("turn_ms", "margin_ms", "engine_ms", "threads", "hash_kib"):
        require(type(m[k]) is int, f"{k} must be integer")
    require(10 <= m["turn_ms"] <= 20_000 and 0 <= m["margin_ms"] < m["turn_ms"] and m["engine_ms"] == m["turn_ms"] - m["margin_ms"],
            "inconsistent or nonpositive clock")
    cpus = m["cpus"]
    require(type(cpus) is list and all(type(n) is int and n >= 0 for n in cpus)
            and len(set(cpus)) == len(cpus) and 1 <= m["threads"] <= min(256, len(cpus))
            and 1024 <= m["hash_kib"] <= 2**20, "invalid CPU, thread or hash settings")
    require(isinstance(m["nonce"], str) and re.fullmatch(r"[0-9a-f]{64}", m["nonce"]),
            "missing run nonce")
    require(datetime.fromisoformat(m["created_utc"]).utcoffset() == timedelta(0),
            "missing UTC identity")
    for role in ROLES:
        require(is_sha(m[role+"_sha256"]), f"bad {role} identity")
    for key, allowed in (("assets", ASSETS), ("code", SOURCES)):
        require(type(m[key]) is dict and set(m[key]) == allowed and all(map(is_sha, m[key].values())),
                f"unexpected {key} inventory or digest")
    fields(m, code=V1_CODE)
    fields(m["assets"], **FIXED_ASSETS)
    require(m["assets"]["model210901.bin"] in MODEL_VERSIONS, "unsupported evaluator version")
    fields(m, openings_sha256=digest(opening_raw))
    raw = parse(opening_raw)
    fields(raw, rule=m["rule"], size=15, openings=m["openings"])
    entries = m["openings"]
    require(type(entries) is list and 1 <= len(entries) <= 499, "bad opening count")
    ids, canonical = set(), set()
    for entry in entries:
        name, moves = entry["id"], entry["moves"]
        require(type(name) is str and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", name) and name not in ids, "invalid or duplicate opening id")
        require(type(moves) is list and len(moves) < 225, "invalid opening length")
        ids.add(name)
        points = list(map(point, moves))
        key = board_key(points)
        require(key not in canonical, "opening repeated up to symmetry")
        canonical.add(key)
        stones = {1:set(), 2:set()}
        for i, p in enumerate(points):
            require(not play(stones, p, 1+i%2, m["rule"]), "terminal position in opening")
    if m["mode"] == "acceptance":
        require(m["rule"] in ("standard", "freestyle"), "v1 Renju is diagnostic only")
        require(len(entries) == 5 and m["turn_ms"] == 20_000 and m["margin_ms"] <= 500,
                "acceptance requires 5 pairs, 20s and at most 500ms margin")
        require(m["baseline_sha256"] != m["candidate_sha256"], "self-play is not acceptance")


def validate_release(m, s, opening_raw):
    """Separate pinned release/development track. It has no acceptance mode."""
    fields(m, schema=2, mode="release-diagnostic", code=V2_CODE,
           baseline_release="250615", baseline_commit="1be1551ced57e38d53ed58f6d74bf6f8b4bdc230",
           candidate_base_commit="1387d11312190ec66665d361ff07a7c70221b78a",
           baseline_sha256=STABLE_SHA)
    fields(s, mode="release-diagnostic")
    require(m["candidate_sha256"] != STABLE_SHA, "release diagnostic cannot be self-play")
    require(type(m["assets"]) is dict and set(m["assets"]) == set(ROLES),
            "missing or unexpected per-role assets")
    for role, version in zip(ROLES, ("0.43.01", "0.44.01")):
        assets = m["assets"][role]
        common = dict(m, schema=1, mode="diagnostic", code=V1_CODE, assets=assets)
        for key in ("baseline_release", "baseline_commit", "candidate_base_commit"):
            del common[key]
        validate_manifest(common, opening_raw)
        require(MODEL_VERSIONS[assets["model210901.bin"]] == version, f"wrong {role} model")


def commands(m):
    return ["START 15", f"INFO rule {RULES[m['rule']]}", "INFO timeout_match 0",
            f"INFO timeout_turn {m['engine_ms']}", "INFO time_left 2147483647",
            "INFO strength 100", f"INFO thread_num {m['threads']}", "INFO pondering 0",
            f"INFO hash_size {m['hash_kib']}", "INFO usedatabase 0",
            "YXBOARD\n7,7,1\n8,7,2\nDONE", "TRACESEARCH", "YXHASHCLEAR", "RESTART", "ABOUT"]


def check_messages(lines):
    require(type(lines) is list and all(isinstance(s, str) and s.startswith(("MESSAGE ", "DEBUG "))
            and "\n" not in s and "\r" not in s and not re.search(
                r"(?i)error|unknown|failed|warning|fallback|classical|unrecognized|unsupported"
                r"|cannot|unable|disabled:|internal config",
                s) for s in lines), "unexpected engine output or fallback")


def setup(row, role, m):
    fields(row, t="ready", role=role, commands=commands(m))
    about = row["about"]
    require(type(about) is str and re.fullmatch(r'name="Rapfi", version="[^"\r\n]+", .+', about),
            "bad engine ABOUT")
    assets = m["assets"][role] if m["schema"] == 2 else m["assets"]
    version = MODEL_VERSIONS[assets["model210901.bin"]]
    require(about.startswith(f'name="Rapfi", version="{version}')
            and re.fullmatch(r'name="Rapfi", version="[^"]+", author="[^"]+", country="[^"]+"', about),
            "engine version disagrees with expected model")
    messages = row["messages"]
    check_messages(messages)
    expected_weights = set(NETWORKS[m["rule"]])
    prefix = "MESSAGE mix9svq nnue: load weight from "
    weights = [s[len(prefix):].strip('"') for s in messages if s.startswith(prefix)]
    require(set(weights) == expected_weights and len(weights) == len(expected_weights),
            "wrong or duplicate NNUE load")
    configs = [s for s in messages if s.startswith("MESSAGE Load config from ")]
    evaluators = [s for s in messages if s.startswith("MESSAGE Evaluator set to ")]
    require(configs == ["MESSAGE Load config from config.toml"]
            and evaluators == ["MESSAGE Evaluator set to mix9svq."]
            and any(s.startswith("MESSAGE Evaluator Eval[Black]: ") for s in messages)
            and "MESSAGE Transposition table cleared." in messages,
            "unconfirmed setup, evaluator or hash clear")
    return about


def next_command(history, first):
    if not history:
        return "BEGIN"
    if not first:
        return "TURN %d,%d" % history[-1]
    positions = [f"{x},{y},{1 if i%2 == len(history)%2 else 2}"
                 for i, (x, y) in enumerate(history)]
    return "\n".join(["BOARD", *positions, "DONE"])


def check_move(row, expected, last_read_ns, limit_ms):
    fields(row, t="move", **expected)
    p = point(row["xy"])
    fields(row, reply="%d,%d" % p)
    check_messages(row["messages"])
    require(not any("load weight from" in line or "Load config from" in line
                    or "Evaluator set to" in line for line in row["messages"]),
            "unexpected engine reconfiguration during play")
    for k in ("start_ns", "read_ns", "elapsed_ns", "about_seen", "about_sent"):
        require(type(row[k]) is int, f"{k} must be integer")
    start, end = row["start_ns"], row["read_ns"]
    require(last_read_ns <= start < end and end-start == row["elapsed_ns"]
            and end-start <= limit_ms*1_000_000, "late or inconsistent reply clock")
    require(1 <= row["about_seen"] <= row["about_sent"]
            and re.fullmatch(r"MESSAGE Transposition table full: (?:[0-9]{1,2}\.[0-9]|100\.0)%",
                             row["marker"]), "unconfirmed reply boundary")
    return p


def replay(data, m, manifest_hash, number, versions):
    """Score only complete, valid games. Quarantined attempts have no score."""
    require(data.endswith(b"\n"), "torn game log")
    rows = [parse(line) for line in data[:-1].split(b"\n")]
    require(2 <= len(rows) <= 464, "bad event count")
    entry = m["openings"][(number-1)//2]
    candidate = 1 + (number-1) % 2
    fields(rows[0], t="start", manifest_sha256=manifest_hash, game=number,
           opening_id=entry["id"], candidate_color=candidate)
    end = rows[-1]
    fields(end, t="end")
    require(all(q.get("t") not in ("start", "end") for q in rows[1:-1]),
            "unexpected internal start/end")
    if end["result"] == "invalid":
        require(type(end["plies"]) is int and len(entry["moves"]) <= end["plies"] <= 225,
                "invalid interrupted move count")
        require(type(end["reason"]) is str and end["reason"], "missing invalid reason")
        # No inference about the failure cause. A partial or failed sequence
        # can never establish a win. Do not assert that its moves were legal.
        return {"game": number, "candidate_color": candidate, "result": "invalid"}
    require(len(rows) >= 8, "incomplete game")
    for i, role in enumerate(ROLES):
        identity = setup(rows[i+1], role, m)
        require(versions.setdefault(role, identity) == identity, "identity changed between games")
        fields(rows[i-3], t="close", role=role, clean=True, exit=0, stderr_sha256=EMPTY_DIGEST)
    history = list(map(point, entry["moves"]))
    stones = {1: set(history[::2]), 2: set(history[1::2])}
    pending = set(ROLES)
    last, peak, winner = 0, 0, None
    active = rows[3:-3]
    require(active and not len(active) % 2, "incomplete intent/move pair")
    for intent, move in zip(active[::2], active[1::2]):
        require(winner is None and len(history) < 225, "play after game ended")
        color = 1 + len(history) % 2
        role = "candidate" if color == candidate else "baseline"
        common = dict(ply=len(history)+1, color=color, role=role)
        fields(intent, t="intent", command=next_command(history, role in pending), **common)
        pending.discard(role)
        p = check_move(move, common, last, m["turn_ms"])
        peak = max(peak, move["elapsed_ns"])
        last = move["read_ns"]
        history.append(p)
        if play(stones, p, color, m["rule"]):
            winner = color
    require(winner or len(history) == 225, "nonterminal game claimed as final")
    result = "win" if winner == candidate else "loss" if winner else "draw"
    fields(end, plies=len(history), reason="five" if winner else "full", result=result)
    return dict(game=number, opening_id=entry["id"], candidate_color=candidate,
                result=result, plies=len(history), peak_turn_ns=peak)


def paired_results(results):
    """Never treat a one-sided, quarantined or unplayed fixture as a completed pair."""
    counter = Counter()
    for left, right in zip(results[::2], results[1::2]):
        a, b = left["result"], right["result"]
        if "invalid" in (a, b):
            continue
        if (a, b) == ("win", "loss"):
            counter["black_sweeps"] += 1
        elif (a, b) == ("loss", "win"):
            counter["white_sweeps"] += 1
        elif a == b == "draw":
            counter["both_drawn"] += 1
        elif "loss" in (a, b):
            counter["baseline_advantage"] += 1
        else:
            counter["candidate_advantage"] += 1
    return {key: counter[key] for key in (
        "candidate_advantage", "baseline_advantage", "black_sweeps", "white_sweeps", "both_drawn")}


def verify_inputs(m, **paths):
    checked = []
    for key in ("baseline", "candidate"):
        if paths.get(key) is not None:
            require(digest(read(Path(paths[key]), 256 << 20)) == m[key+"_sha256"],
                    f"mismatched {key} binary")
            checked.append(key)
    inventory = {"code": m["code"]}
    if m["schema"] == 2:
        inventory.update({role + "_assets": m["assets"][role] for role in ROLES})
    else:
        inventory["assets"] = m["assets"]
    require(set(paths) <= set(inventory).union(ROLES), "unexpected local verification option")
    for key, files in inventory.items():
        if paths.get(key) is not None:
            for name, pin in files.items():
                require(digest(read(Path(paths[key])/name, 64 << 20)) == pin,
                        "mismatched input: " + name)
            checked.append(key)
    return checked


def audit(directory, manifest_sha256=None, summary_sha256=None, openings_sha256=None,
          *, release=False, **paths):
    directory = Path(directory)
    require(directory.is_dir() and not directory.is_symlink(), "invalid evidence directory")
    manifest = read(directory / "manifest.json")
    summary = read(directory / "summary.json")
    mhash, shash = digest(manifest), digest(summary)
    for name, actual, expected in (("manifest", mhash, manifest_sha256),
                                   ("summary", shash, summary_sha256)):
        if expected is not None:
            require(is_sha(expected) and actual == expected, f"{name} seal mismatch")
    m, s = parse(manifest), parse(summary)
    opening_raw = read(directory / "openings.json", 1 << 20)
    if release:
        validate_release(m, s, opening_raw)
    else:
        validate_manifest(m, opening_raw)
    if openings_sha256 is not None:
        fields(m, openings_sha256=openings_sha256)
    checked = verify_inputs(m, **paths)
    planned = len(m["openings"])*2
    fields(s, planned=planned, manifest_sha256=mhash)
    expected_keys = {"manifest_sha256", "files", "planned", "wins", "losses", "draws",
                     "completed", "state", "invalid"}
    if release:
        expected_keys.add("mode")
    require(set(s) == expected_keys, "unexpected summary fields")
    require(type(s["files"]) is dict and 1 <= len(s["files"]) <= planned, "invalid file count")
    names = [f"game-{i+1:03}.jsonl" for i in range(len(s["files"]))]
    require(set(names) == set(s["files"])
            == {p.name for p in directory.iterdir() if p.name.startswith("game-")},
            "game inventory mismatch")
    ledger = read(directory / ".lock")
    require(ledger.endswith(b"\n"), "torn game receipt")
    receipts = [parse(line) for line in ledger[:-1].split(b"\n")]
    require(len(receipts) == len(names), "receipt count mismatch")
    results, versions = [], {}
    for i, name in enumerate(names, 1):
        data = read(directory / name, 64 << 20)
        require(s["files"][name] == digest(data), f"bad hash for {name}")
        fields(receipts[i-1], manifest_sha256=mhash, file=name, sha256=s["files"][name])
        info = replay(data, m, mhash, i, versions)
        require(info["result"] != "invalid" or i == len(names), "games after quarantine")
        results.append(info)
    counts = Counter(r["result"] for r in results)
    completed = sum(counts[k] for k in ("win", "loss", "draw"))
    colors = Counter(r["candidate_color"] for r in results if r["result"] != "invalid")
    fields(s, wins=counts["win"], losses=counts["loss"], draws=counts["draw"],
           invalid=counts["invalid"], completed=completed,
           state="invalid" if counts["invalid"] else "complete")
    require(counts["invalid"] or completed == planned, "partial run presented as complete")
    threshold = (m["mode"] == "acceptance" and completed == 10 and colors[1] == colors[2] == 5
                 and counts["win"] >= 9 and counts["invalid"] == 0)
    anchored = manifest_sha256 is not None and summary_sha256 is not None
    return dict(audit="consistent", mode=m["mode"], rule=m["rule"], manifest_sha256=mhash,
                summary_sha256=shash, external_pins_matched=anchored, checked_inputs=checked,
                execution_provenance_verified=False, versions=versions,
                baseline_sha256=m["baseline_sha256"], candidate_sha256=m["candidate_sha256"],
                openings_sha256=m["openings_sha256"], planned=planned, completed=completed,
                black=colors[1], white=colors[2], wins=counts["win"], losses=counts["loss"],
                draws=counts["draw"], invalid=counts["invalid"], unstarted=planned-len(names),
                recorded_threshold_met=threshold, pinned_threshold_met=threshold and anchored,
                pairs=paired_results(results), games=results)


def main(*, release=False):
    description = "Separate release vs development diagnostic replay only." if release else __doc__
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--manifest-sha256", help="independently recorded pre-match digest")
    parser.add_argument("--summary-sha256", help="independently recorded post-match digest")
    parser.add_argument("--openings-sha256", help="expected frozen opening split digest")
    assets = ["baseline-assets", "candidate-assets"] if release else ["assets"]
    for key in assets:
        parser.add_argument("--"+key, type=Path, help="check config and network directory")
    for key, help_text in (("baseline", "reference executable"), ("candidate", "candidate executable"),
                           ("code", "runner tools directory")):
        parser.add_argument("--"+key, type=Path, help="check bytes, never execute: "+help_text)
    args = parser.parse_args()
    try:
        result = audit(release=release, **vars(args))
    except (OSError, ValueError, KeyError, IndexError, TypeError, OverflowError, RecursionError) as exc:
        print(f"REJECTED: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
