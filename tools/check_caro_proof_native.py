#!/usr/bin/env python3
"""One-thread differential via real YXCARO and YXCAROPROOF engine requests."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic

import caro_adapter as ca
from check_caro_guard import cases
from check_caro_native import (Actor, DEPTH, INFO, PATCH as V1, guard, ordinary, ordinary_trace,
                               rejects)
from check_caro_proof import ROOT, load, unpack, validate
from check_pro import check, coord, digest
import verify_caro_proof as v

V2 = ' Gomoku-Lab 1 Caro-proof-v2"'
PREFIX = "MESSAGE CARO proof-v2 standard "
CHAINS = ("two-replies-five","countercheck-five","two-bridges-seven","three-bridges-nine")


def command(h):
    return guard(h).replace("YXCARO","YXCAROPROOF",1)


class Player(Actor):
    def proof(self, h):
        self.reset()
        self.lines.events.clear()
        self.send(command(h))
        deadline = monotonic() + 15
        trace = []
        while True:
            line = self.read(deadline)
            if not line.startswith("INFO "):
                break
            if INFO.match(line):
                trace.append(line)
        self.fence()
        check(len(self.lines.events) == 1 and self.lines.events[0].startswith(PREFIX),
              "absent or duplicate proof marker")
        packet = self.lines.events[0][len(PREFIX):]
        raw, details = packet.split(" ", 1)
        answer = unpack(str(v.as_id(list(coord(line)))) + " " + details, list(coord(raw)))
        answer.update(trace_sha256=sha256("\n".join(trace).encode()).hexdigest(),
                      depths=[int(s.split()[2]) for s in trace if s.startswith("INFO DEPTH ")])
        return answer


def as_xy(n):
    v.bit(n)
    return [n%15,n//15]


def defended(h, answer):
    """Prefer an outer cap as a test reply when one is available."""
    past = h + [answer["xy"]]
    children = answer["proof"][1]
    if children:
        return past + [as_xy(children[-1][0])]
    return past + [next(as_xy(p) for p in range(225) if as_xy(p) not in past)]


def packets(data):
    return {k:x.replace("YXCARO","YXCAROPROOF") for k,x in rejects(data).items()}


def audit(report, fresh, data):
    check(report["qualification"] is False and report["games"] == 0 and
          report["native_full_search"] is False and report["rule"] == ca.RULE,
          "not a proof-only diagnostic")
    check(report["depth"] == DEPTH and report["threads"] == 1 and report["strength"] == 100,
          "unexpected search settings")
    check(V1 in report["baseline"] and V2 in report["candidate"] and
          report["hashes"]["baseline"] != report["hashes"]["candidate"], "wrong builds")
    check(report["ordinary_before"] == report["ordinary_after"] == report["ordinary_v1"] and
          set(report["ordinary_before"]) == set(ordinary()), "ordinary regression")
    check(report["ordinary_v1"]["standard"]["depths"] == list(range(2,DEPTH+1)),
          "no full-depth control")
    rows = report["rows"]
    check(set(rows) == set(data), "case coverage")
    work = Counter()
    proved = Counter()
    for name, h in data.items():
        row = rows[name]
        old, answer = row["baseline"], row["answer"]
        check(row["moves"] == h and old == row["guard"], name + ": v1 changed")
        check(answer["raw"] == old["raw"] and ordinary_trace(answer) == ordinary_trace(old),
              name + ": proposal trace changed")
        guard_expected = ca.decide(h,old["raw"],"fork3")
        check((old["xy"],old["reason"],old["win"]) ==
              (guard_expected["xy"],guard_expected["reason"],guard_expected["placed"]["win"]),
              name + ": v1 oracle mismatch")
        metrics = validate(h,answer,expect=fresh.get(name,{}).get("plies"))
        if metrics:
            proved[str(metrics["plies"])] += 1
            work.update({k:m for k,m in metrics.items() if k in
                         ("nodes","replies","continued_replies","immediate_replies")})
    lure = rows["two-replies-five"]
    check(lure["baseline"]["xy"] == [10,1] and lure["answer"]["xy"] == [6,7],
          "false five trap not demonstrated")
    check(rows["after-capped-five"]["answer"]["depths"], "stopped at a dead five")
    check(set(report["chains"]) == set(CHAINS), "missing chain")
    for name, trail in report["chains"].items():
        h, answer = data[name], rows[name]["answer"]
        for step in trail:
            check(not answer["win"] and answer["plies"] >= 3, "continued past win")
            h = defended(h, answer)
            check(step["moves"] == h, "corrupt handoff")
            child = step["answer"]
            validate(h, child)
            check(0 < child["plies"] <= answer["plies"] - 2, "lost forcing line")
            answer = child
        check(answer["win"] is True and answer["plies"] == 1, "no actual five")
    check(set(report["rejections"]) == set(packets(data)) | {"wrong-size"} and
          all(x.startswith("ERROR YXCARO") for x in report["rejections"].values()),
          "missing rejection")
    rec = report["recovery"]
    check(rec["initial"] == lure["answer"] and rec["fresh"] == rec["initial"]
          and rec["bad"].startswith("ERROR YXCARO") and "not valid or empty" in rec["occupied"]
          and rec["reply"]["xy"] not in data["two-replies-five"] + [[6,7],[9,7]],
          "invalid post-error state")
    return dict(cases=len(data), rejections=len(report["rejections"]), proved=dict(proved),
                verified=dict(work), continued=len(report["chains"]),
                changes=sum(row["baseline"]["xy"] != row["answer"]["xy"] for row in rows.values()),
                max_work=max(row["answer"]["work"] for row in rows.values()))


def run(baseline,candidate,runtime,fresh,data):
    report = dict(rule=ca.RULE, games=0, qualification=False, native_full_search=False,
                  depth=DEPTH,threads=1,strength=100,rows={},chains={},
                  hashes=dict(baseline=digest(baseline),candidate=digest(candidate)))
    report["hashes"].update({path.name:digest(path) for path in
                              (runtime/"config.toml",runtime/"model210901.bin",
                               *sorted(runtime.glob("mix9svq*.bin.lz4")))})
    with Player(baseline,runtime) as ref:
        ref.setup()
        report["baseline"] = ref.identity
        report["ordinary_v1"] = {k:ref.request(x) for k,x in ordinary().items()}
        check(ref.loaded, "network missing")
        for name,h in data.items():
            report["rows"][name] = dict(moves=h, baseline=ref.request(guard(h),expect_guard=True))
    with Player(candidate,runtime) as engine:
        engine.setup()
        report["candidate"] = engine.identity
        report["ordinary_before"] = {k:engine.request(x) for k,x in ordinary().items()}
        check(engine.loaded, "network missing")
        for name,h in data.items():
            row = report["rows"][name]
            row["guard"] = engine.request(guard(h),expect_guard=True)
            row["answer"] = engine.proof(h)
            validate(h,row["answer"],expect=fresh.get(name,{}).get("plies"))
        for name in CHAINS:
            h = data[name]
            answer = report["rows"][name]["answer"]
            trail = report["chains"][name] = []
            while not answer["win"]:
                check(answer["plies"] >= 3 and len(trail)<4, "unproved continuation")
                h = defended(h, answer)
                answer = engine.proof(h)
                validate(h, answer)
                trail.append(dict(moves=h,answer=answer))

        h = data["two-replies-five"]
        rec = report["recovery"] = dict(initial=engine.proof(h))
        rec["bad"] = engine.request("YXCAROPROOF\n0,0,1\nDONE",reject="ERROR YXCARO",reset=False)
        rec["occupied"] = engine.request("TURN 6,7",reject="ERROR Coord",reset=False)
        rec["reply"] = engine.request("TURN 9,7",reset=False)
        report["rejections"] = {k:engine.request(x,reset=False,reject="ERROR YXCARO")
                                for k,x in packets(data).items()}
        engine.send("INFO max_moves 0\nSTART 13")
        check(engine.read(monotonic()+10) == "OK", "failed size setup")
        report["rejections"]["wrong-size"] = engine.request(command(h),reset=False,
                                                             reject="ERROR YXCARO")
        engine.send("START 15")
        check(engine.read(monotonic()+10) == "OK", "failed size restore")
        rec["fresh"] = engine.proof(h)
        report["ordinary_after"] = {k:engine.request(x) for k,x in ordinary().items()}
    report["summary"] = audit(report, fresh, data)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ("baseline","candidate","runtime","replay"):
        parser.add_argument("--"+item,type=Path)
    for name, basename in (("fixtures","caro-proof"),("probes","caro-probe"),
                           ("race","caro-root-race")):
        parser.add_argument("--"+name,type=Path,default=ROOT/"openings"/(basename+".json"))
    a = parser.parse_args()
    fresh = load(a.fixtures)
    data = cases(a.probes,a.race)
    check(not set(data) & set(fresh), "duplicate fixture")
    data.update({name:x["moves"] for name,x in fresh.items()})
    if a.replay:
        report = json.loads(a.replay.read_text())
        check(audit(report,fresh,data) == report["summary"], "summary changed")
        print(json.dumps(report["summary"],indent=2))
    else:
        if not all((a.baseline,a.candidate,a.runtime)):
            parser.error("give --baseline --candidate --runtime or --replay")
        print(json.dumps(run(a.baseline.resolve(),a.candidate.resolve(),a.runtime.resolve(),
                             fresh,data),indent=2))


if __name__ == "__main__":
    main()
