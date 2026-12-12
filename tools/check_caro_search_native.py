#!/usr/bin/env python3
"""Real YXCAROSEARCH differential. Diagnostics only, no games."""
import argparse
from collections import Counter
import json
from pathlib import Path
from time import monotonic, monotonic_ns

from check_pro import check, coord, digest
from check_caro_native import guard, ordinary, rejects
from check_caro_proof import validate as validate_v2
from check_caro_proof_native import Player, V2
from check_caro_search import add_inputs, collect, validate
import verify_caro_search as s

V3 = ' Gomoku-Lab 1 Caro-search-v3"'
PREFIX = "MESSAGE CARO search-v3 "
LEGACY = ("two-replies-five","three-bridges-nine","preempt-three-black-0","preempt-five-black-0",
          "only-gap-draws-white-0","only-cap-draws-white-0")
CONTROL = "quiet-center-black-0"


def command(h):
    return guard(h).replace("YXCARO","YXCAROSEARCH",1)


def bad(old):
    packets = {k:x.replace("YXCARO","YXCAROSEARCH") for k,x in rejects(old).items()}
    for key,options in {
        "short":"INFO max_moves 0\nINFO timeout_turn 99",
        "match":"INFO timeout_turn 500\nINFO timeout_match 5000",
        "nodes":"INFO timeout_match 0\nINFO max_node 3",
        "depth":"INFO max_node 0\nINFO max_depth 2",
        "strength":"INFO max_depth 6\nINFO strength 75",
        "draw":"INFO strength 100\nINFO draw_result 1",
    }.items():
        packets[key] = options+"\n"+command([])
    return packets


class SearchPlayer(Player):
    def hash_usage(self):
        self.send("YXSHOWHASHUSAGE")
        line = self.read(monotonic()+5)
        check(line.startswith("MESSAGE Transposition table full:"), "missing hash usage")
        return line

    def search(self,h,reset=True):
        if reset:
            self.reset()
        self.lines.events.clear()
        before = self.hash_usage()
        start = monotonic_ns()
        self.send(command(h))
        # The pure Caro command must not emit a Standard PV or score.
        point = list(coord(self.read(monotonic()+5)))
        elapsed = monotonic_ns()-start
        self.fence()
        after = self.hash_usage()
        check(len(self.lines.events)==1 and self.lines.events[0].startswith(PREFIX),
              "unexpected or missing marker")
        return dict(point=point,elapsed_ns=elapsed,before=before,after=after,
                    answer=json.loads(self.lines.events[0][len(PREFIX):]))


def audit(r,data,old):
    check(r["rule"] == s.RULE and r["games"] == 0 and r["qualification"] is False
          and r["standard_search"] is False and r["threads"] == 1 and r["turn_ms"] == 500,
          "changed experiment")
    check(V2 in r["v2"] and V3 in r["v3"] and r["hashes"]["v2"]!=r["hashes"]["v3"],
          "wrong binaries")
    check(r["ordinary_before"] == r["ordinary_after"] == r["ordinary_v2"] and
          set(r["ordinary_v2"]) == set(ordinary()),"ordinary regression")
    check(set(r["cases"]) == set(data) and set(r["legacy"]) == set(LEGACY)
          and r["legacy"] == r["legacy_v3"], "lost v2 behavior")
    modes = Counter()
    excluded = 0
    endpoint = {}
    for name,fixture in data.items():
        row = r["cases"][name]
        answer = row["answer"]
        check(s.CELL[answer["point"]] == row["point"] and row["before"] == row["after"],
              "coordinate or occupancy mismatch")
        check(0 < row["elapsed_ns"] <= 500000000, "host exceeded move budget")
        excluded += validate(fixture,answer)
        modes[answer["mode"]] += 1
        if "draw" in fixture:
            endpoint[name] = {str(s.CELL[k]):value for k,value in s.verify_fixture(fixture).items()}
        if name in LEGACY:
            prev = r["legacy"][name]
            validate_v2(fixture["moves"],prev)
            if "draw" in fixture:
                check(str(prev["xy"]) in endpoint[name], "illegal v2 endpoint")
        if "loses" in fixture and "draw" not in fixture:
            s.verify_fixture(fixture)
    rec = r["recovery"]
    check(rec["warm"]["answer"] == rec["fresh"]["answer"] == r["cases"][CONTROL]["answer"]
          and all(rec[key]["before"] == rec[key]["after"] for key in ("warm","fresh"))
          and rec["invalid"].startswith("ERROR YXCAROSEARCH") and
          "not valid or empty" in rec["occupied"], "failed post-error/warm control")
    check(set(r["rejections"]) == set(bad(old))|{"wrong-size"} and
          all(x.startswith("ERROR YXCAROSEARCH") for x in r["rejections"].values()),
          "wrong rejection")
    return dict(cases=len(data),rejected=len(r["rejections"]),modes=dict(modes),
                peak_nodes=max(x["answer"]["nodes"] for x in r["cases"].values()),
                peak_wire_ns=max(x["elapsed_ns"] for x in r["cases"].values()),
                proved_losing_candidates=excluded,exact_endings=endpoint)


def run(a,data,old):
    ref,exe,runtime = (p.resolve() for p in (a.baseline,a.candidate,a.runtime))
    report = dict(rule=s.RULE,qualification=False,games=0,standard_search=False,
                  threads=1,turn_ms=500,cases={},hashes=dict(v2=digest(ref),v3=digest(exe)))
    report["hashes"].update({f.name:digest(f) for f in
                             [runtime/"config.toml",runtime/"model210901.bin",
                              *sorted(runtime.glob("mix9svq*.bin.lz4"))]})
    with SearchPlayer(ref,runtime) as engine:
        engine.setup()
        report["v2"] = engine.identity
        report["ordinary_v2"] = {k:engine.request(x) for k,x in ordinary().items()}
        report["legacy"] = {k:engine.proof(data[k]["moves"]) for k in LEGACY}
        check(engine.loaded, "v2 control network missing")
    with SearchPlayer(exe,runtime) as engine:
        engine.setup()
        report["v3"] = engine.identity
        report["ordinary_before"] = {k:engine.request(x) for k,x in ordinary().items()}
        report["legacy_v3"] = {k:engine.proof(data[k]["moves"]) for k in LEGACY}
        check(engine.loaded, "v3 control network missing")
        engine.send("INFO timeout_turn 500")
        for name,row in data.items():
            report["cases"][name] = engine.search(row["moves"])
        h = data[CONTROL]["moves"]
        engine.send("INFO timeout_turn 0")
        engine.request(ordinary()["standard"])
        engine.send("INFO timeout_turn 500")
        rec = report["recovery"] = dict(warm=engine.search(h,reset=False))
        rec["invalid"] = engine.request("YXCAROSEARCH\n0,0,1\nDONE",reject="ERROR YXCAROSEARCH",
                                        reset=False)
        x,y = rec["warm"]["point"]
        rec["occupied"] = engine.request(f"TURN {x},{y}",reject="ERROR Coord",reset=False)
        report["rejections"] = {k:engine.request(packet,reset=False,reject="ERROR YXCAROSEARCH")
                                for k,packet in bad(old).items()}
        engine.send("INFO draw_result 0\nSTART 13")
        check(engine.read(monotonic()+10)=="OK","size setup")
        report["rejections"]["wrong-size"] = engine.request(command(h),reset=False,
                                                             reject="ERROR YXCAROSEARCH")
        engine.send("START 15")
        check(engine.read(monotonic()+10)=="OK","size restore")
        rec["fresh"] = engine.search(h)
        engine.setup()
        report["ordinary_after"] = {k:engine.request(x) for k,x in ordinary().items()}
    report["summary"] = audit(report,data,old)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    add_inputs(p)
    for k in ("baseline","candidate","runtime","replay"):
        p.add_argument("--"+k,type=Path)
    a = p.parse_args()
    data,old = collect(a)
    if a.replay:
        report = json.loads(a.replay.read_text())
        check(audit(report,data,old) == report["summary"],"summary changed")
        print(json.dumps(report["summary"],indent=2))
    else:
        if not all((a.baseline,a.candidate,a.runtime)):
            p.error("supply --baseline --candidate --runtime or --replay")
        print(json.dumps(run(a,data,old),indent=2))
