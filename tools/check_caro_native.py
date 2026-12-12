#!/usr/bin/env python3
"""Differential YXCARO protocol probe. This does not run or score games."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from queue import Queue
import re
from time import monotonic

import caro_adapter as ca
from check_caro_guard import ROOT, cases, formats, invalid
from check_pro import CENTER, STANDARD_WEIGHT, Probe, check, coord, digest, position

DEPTH = 6
QUIET = [[7, 7], [6, 7], [8, 8], [9, 9], [7, 5], [7, 8]]
INFO = re.compile(r"INFO (?:DEPTH|SELDEPTH|NODES|TOTALNODES|BESTLINE|WINRATE|EVAL) ")
MARK = re.compile(r"MESSAGE CARO root-v1 standard (\d+,\d+) ([a-z-]+) ([01])")
LAB = ' Gomoku-Lab 1"'
PATCH = ' Gomoku-Lab 1 Caro-root-v1"'


def guard(history):
    return "\n".join(["YXCARO", *formats(history), "DONE"])


class Tap(Queue):
    def __init__(self):
        super().__init__()
        self.events = []

    def put(self, line, *args, **kwargs):
        if line and line.startswith("MESSAGE CARO"):
            self.events.append(line)
        return super().put(line, *args, **kwargs)


class Actor(Probe):
    def __init__(self, *args):
        super().__init__(*args)
        self.lines = Tap()

    def setup(self):
        self.send(f"INFO max_depth {DEPTH}\nINFO timeout_turn 0\nINFO timeout_match 0\n"
                  "INFO max_node 0\nINFO usedatabase 0\nINFO hash_size 32768")
        self.fence()

    def reset(self):
        self.send("YXHASHCLEAR\nRESTART")
        check(self.read(monotonic()+10) == "OK", "reset rejected")

    def request(self, command, *, expect_guard=False, reject=None, reset=True):
        if reset:
            self.reset()
        self.lines.events.clear()
        self.send(command)
        deadline = monotonic() + 15
        trace = []
        while True:
            line = self.read(deadline)
            if not line.startswith("INFO "):
                break
            if INFO.match(line):
                trace.append(line)
        self.fence()
        events = self.lines.events
        check(len(events) == int(expect_guard), f"wrong guard marker count: {events}")
        if reject:
            check(line.startswith(reject), "unexpected result: " + line)
            return line
        answer = list(coord(line))
        out = {"xy": answer, "trace_sha256": sha256("\n".join(trace).encode()).hexdigest(),
               "depths": [int(r.split()[2]) for r in trace if r.startswith("INFO DEPTH ")]}
        if expect_guard:
            m = MARK.fullmatch(events[0])
            check(m is not None, f"unrecognized marker: {events}")
            out.update(raw=list(coord(m[1])), reason=m[2], win=m[3] == '1')
        return out


def ordinary():
    return {
        "standard": position(QUIET),
        "pro": position([CENTER], "YXPRO"),
        "long-pro": position([CENTER, (8, 7)], "YXLONGPRO"),
        "freestyle": "INFO rule 0\n" + position(QUIET),
        "renju": "INFO rule 4\n" + position(QUIET),
        "standard-after": "INFO rule 1\n" + position(QUIET),
    }


def rejects(data):
    packets = {"bad-packet-" + str(i): "\n".join(["YXCARO", *tokens, "DONE"])
               for i, tokens in enumerate(invalid(data))}
    for key, edit in {
        "freestyle": "INFO rule 0", "renju": "INFO rule 4",
        "mask": "INFO rule 1\nYXBLOCK\n2,2\nDONE",
        "ponder": "YXBLOCKRESET\nINFO pondering 1",
        "cutoff": "INFO pondering 0\nINFO max_moves 50",
    }.items():
        packets[key] = edit + "\n" + guard(QUIET)
    return packets


def ordinary_trace(result):
    return {name: result[name] for name in ("trace_sha256", "depths")}


def validate(report, data):
    check(report["qualification"] is False and report["games"] == 0
          and report["native_full_search"] is False and report["rule"] == ca.RULE,
          "not a root-only diagnostic")
    check(report["depth"] == DEPTH and report["threads"] == 1 and report["strength"] == 100,
          "changed settings")
    check(LAB in report["baseline"] and PATCH in report["candidate"]
          and report["hashes"]["baseline"] != report["hashes"]["candidate"], "wrong binaries")
    check(report["ordinary_before"] == report["ordinary_after"] == report["ordinary_lab1"]
          and set(report["ordinary_after"]) == set(ordinary()), "ordinary mode changed")
    check(report["ordinary_lab1"]["standard"]["depths"] == list(range(2, DEPTH+1)),
          "no full-depth Standard control")
    check(set(report["rows"]) == set(data), "wrong cases")
    for name, history in data.items():
        row = report["rows"][name]
        check(history == row["moves"] and row["baseline"] == row["off"], name + ": off mismatch")
        guarded = row["guarded"]
        check(guarded["raw"] == row["off"]["xy"] and
              ordinary_trace(guarded) == ordinary_trace(row["off"]), name + ": proposal mismatch")
        expected = ca.decide(history, guarded["raw"], "fork3")
        check(expected["xy"] == guarded["xy"] and expected["reason"] == guarded["reason"]
              and expected["placed"]["win"] is guarded["win"], name + ": oracle mismatch")
    rows = report["rows"]
    check(rows["unique-shared-cap"]["guarded"]["xy"] == [8, 7], "missed shared cap")
    check(rows["after-capped-five"]["guarded"]["depths"], "no search after capped five")
    check(rows["capped-race-synthetic"]["guarded"]["xy"] == [7, 10], "missed real fork")
    check(rows["capped-race-synthetic"]["guarded"]["raw"] == [6, 3], "no false five lure")
    check(not rows["false-fork"]["guarded"]["reason"] == "forced-win-in-three",
          "accepted a capped fork")
    check(set(report["rejections"]) == set(rejects(data)) | {"wrong-size"} and
          all(x.startswith("ERROR YXCARO") for x in report["rejections"].values()),
          "unexpected or missed rejection")
    recovery = report["recovery"]
    check(recovery["selected"] == [8, 7] and recovery["raw"] in ([8, 4], [5, 7])
          and "not valid or empty" in recovery["occupied"] and
          recovery["bad"].startswith("ERROR YXCARO"), "incorrect persisted board")
    corrected = data["unique-shared-cap"] + [recovery["selected"], recovery["raw"]]
    check(recovery["reply"]["xy"] not in corrected, "unusable post-override response")
    check(recovery["fresh"] == rows["after-capped-five"]["guarded"], "failed to recover")
    return dict(cases=len(rows), overrides=sum(v["guarded"]["raw"] != v["guarded"]["xy"]
                                               for v in rows.values()),
                reasons=dict(Counter(v["guarded"]["reason"] for v in rows.values())),
                rejections=len(report["rejections"]))


def run(baseline, candidate, runtime, data):
    report = dict(rule=ca.RULE, qualification=False, games=0, native_full_search=False,
                  depth=DEPTH, threads=1, strength=100, rows={},
                  hashes={"baseline": digest(baseline), "candidate": digest(candidate),
                          **{n:digest(runtime / n)
                             for n in ("config.toml", "model210901.bin", STANDARD_WEIGHT)}})
    with Actor(baseline, runtime) as ref:
        ref.setup()
        report["baseline"] = ref.identity
        report["ordinary_lab1"] = {k:ref.request(v) for k, v in ordinary().items()}
        check(ref.loaded, "Standard network not loaded by reference")
        for name, h in data.items():
            report["rows"][name] = {"moves":h, "baseline":ref.request(position(h))}
    with Actor(candidate, runtime) as player:
        player.setup()
        report["candidate"] = player.identity
        report["ordinary_before"] = {k:player.request(v) for k, v in ordinary().items()}
        check(player.loaded, "Standard network not loaded by candidate")
        for name, h in data.items():
            row = report["rows"][name]
            row["off"] = player.request(position(h))
            row["guarded"] = player.request(guard(h), expect_guard=True)

        # An error must not replace the board. Verify that the selected cap is
        # occupied and the raw Standard gap remains available to a normal TURN.
        answer = player.request(guard(data["unique-shared-cap"]), expect_guard=True)
        raw = answer["raw"]
        recovery = {"selected":answer["xy"], "raw":raw}
        recovery["bad"] = player.request("YXCARO\n0,0,1\nDONE", reject="ERROR YXCARO", reset=False)
        recovery["occupied"] = player.request("TURN 8,7", reject="ERROR Coord", reset=False)
        recovery["reply"] = player.request(f"TURN {raw[0]},{raw[1]}", reset=False)
        report["rejections"] = {k: player.request(v, reset=False, reject="ERROR YXCARO")
                                for k, v in rejects(data).items()}
        player.send("INFO max_moves 0\nSTART 13")
        check(player.read(monotonic()+10) == "OK", "failed size setup")
        report["rejections"]["wrong-size"] = player.request(guard(QUIET), reset=False,
                                                            reject="ERROR YXCARO")
        player.send("START 15")
        check(player.read(monotonic()+10) == "OK", "failed size restore")
        recovery["fresh"] = player.request(guard(data["after-capped-five"]), expect_guard=True)
        report["recovery"] = recovery
        report["ordinary_after"] = {k:player.request(v) for k, v in ordinary().items()}
    report["summary"] = validate(report, data)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate", "runtime", "replay"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--fixtures", type=Path, default=ROOT / "openings/caro-probe.json")
    parser.add_argument("--race", type=Path, default=ROOT / "openings/caro-root-race.json")
    a = parser.parse_args()
    data = cases(a.fixtures, a.race)
    if a.replay:
        result = json.loads(a.replay.read_text())
        check(validate(result, data) == result["summary"], "summary mismatch")
        print(json.dumps(result["summary"], indent=2))
    else:
        if not all((a.baseline, a.candidate, a.runtime)):
            parser.error("supply --baseline, --candidate and --runtime, or --replay")
        print(json.dumps(run(a.baseline.resolve(), a.candidate.resolve(), a.runtime.resolve(),
                             data), indent=2))


if __name__ == "__main__":
    main()
