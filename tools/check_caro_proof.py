#!/usr/bin/env python3
"""C++ Caro proof kernel differential. This never executes the game engine."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

import caro_adapter as ca
from check_caro_guard import cases, formats, full, invalid, twist
import verify_caro_proof as v

ROOT = Path(__file__).resolve().parents[1]
CXX = r"""
#include "caroproof.h"
#include <iostream>
#include <sstream>
int main() {
    using namespace Command::CaroGuard;
    for (std::string line; std::getline(std::cin, line);) {
        std::istringstream in(line);
        int depth, work, raw;
        std::vector<int> history;
        if (!(in >> depth >> work >> raw) || !readHistory(in, history)) {
            std::cout << "invalid\n";
            continue;
        }
        Position pos;
        for (int p : history)
            if (!pos.append(p))
                return 3;
        auto result = Prover::solve(pos, raw, depth, work);
        const auto &m = result.choice;
        if (m.point < 0) {
            std::cout << "invalid\n";
            continue;
        }
        std::cout << m.point << ' ' << m.reason << ' ' << m.wins << ' '
                  << result.work << ' ' << result.plies << ' ' << result.status
                  << ' ' << result.proof << '\n';
    }
}
"""


def load(path):
    spec = json.loads(path.read_text())
    v.check(spec["rule"] == ca.RULE and spec["size"] == 15
            and spec["kind"] == "constructed-tactical-diagnostic", "wrong variant")
    result = {row["id"]:row for row in spec["openings"]}
    v.check(len(result) == len(spec["openings"]) == 9, "bad case list")
    for x in result.values():
        a, b = v.position(x["moves"])
        v.check(not v.bit(v.as_id(x["proposal"])) & (a|b), "occupied proposal")
    return result


def unpack(text, raw):
    move, reason, win, work, plies, status, certificate = text.split()
    p = int(move)
    v.bit(p)
    v.check(win in ("0","1"), "bad win bit")
    return dict(raw=raw, xy=[p%15,p//15], reason=reason, win=win=="1", work=int(work),
                plies=int(plies), status=status, proof=json.loads(certificate))


def validate(h, answer, *, depth=9, limit=160, expect=None):
    prior = ca.decide(h, answer["raw"], "fork3")
    baseline = (prior["xy"], prior["reason"], prior["placed"]["win"])
    chosen = (answer["xy"], answer["reason"], answer["win"])
    v.check(type(answer["work"]) is int and 0 <= answer["work"] <= limit, "work exceeded")
    v.check(type(answer["plies"]) is int and 0 <= answer["plies"] <= depth and
            type(answer["win"]) is bool, "bad bound")
    selected = v.as_id(answer["xy"])
    v.check(answer["win"] == bool(v.winning(*v.position(h)) & v.bit(selected)), "win flag")
    v.check(answer["status"] in ("proved","open","limit"), "bad proof status")
    if answer["status"] == "limit":
        v.check(answer["work"] == limit, "spurious work limit")
    if expect is not None:
        v.check(answer["plies"] == expect, f"expected {expect} plies: {answer}")
    if answer["status"] != "proved":
        v.check(answer["proof"] is None and not answer["plies"] and chosen == baseline,
                "unproved override")
        v.check(prior["reason"] not in ("win-now","forced-win-in-three"), "lost v1 proof")
        return {}
    result = v.verify(h, answer["proof"], max_plies=depth)
    v.check(result["point"] == selected and result["plies"] == answer["plies"], "proof mismatch")
    if result["plies"] <= 3:
        v.check(chosen == baseline and prior["reason"] in ("win-now","forced-win-in-three")
                and answer["work"] == 0, "changed short result")
    else:
        v.check(answer["reason"] == "forced-vcf" and not answer["win"] and
                prior["reason"] in ("proposal","parry") and answer["work"] > 0, "false VCF")
    return result


def samples(fixtures, old):
    for name, row in fixtures.items():
        h, p, length = row["moves"], row["proposal"], row.get("plies")
        for i in range(8):
            for extra in ([], [[1,13]]):
                seq = [twist(x,i) for x in extra+h]
                yield "symmetry-and-color", seq, twist(p,i), 9, 160, length
        if length and length >= 5:
            for depth in range(3, length, 2):
                yield "depth-cut", h, p, depth, 160, 0
            for limit in (0,1,2,3,4):
                yield "work-cut", h, p, 9, limit, 0
    rng = random.Random(511927)
    pool = [[x,y] for y in range(15) for x in range(15)]
    for h in old.values():
        yield "v1-fixture", h, rng.choice([p for p in pool if p not in h]), 9, 160, None
    for count in (0,1,3,5,6,9,12,20,40,60,120,180):
        for _ in range(8):
            rng.shuffle(pool)
            seq = []
            a = b = 0
            for p in pool:
                if len(seq) >= count:
                    break
                stone = v.bit(v.as_id(p))
                if not stone & v.winning(a,b):
                    seq.append(p)
                    a,b = b, a|stone
            yield "random-legal", seq, rng.choice([p for p in pool if p not in seq]), 9, 160, None
    h = full()
    yield "last-empty", h[:-1], h[-1], 9, 160, 0


def run(a):
    include = a.source.resolve() / "Rapfi/command"
    fixtures = load(a.fixtures)
    old = cases(a.probes, a.race)
    rows = list(samples(fixtures, old))
    lines = [" ".join([str(d), str(n), str(v.as_id(raw)), *formats(h), "DONE"])
             for _, h, raw, d, n, _ in rows]
    malformed = ["9 160 0 " + " ".join(tokens + ["DONE"]) for tokens in invalid(old)]
    malformed += ["9 160 9 1,1,2","9 160 -1 DONE","9 160 225 DONE","9 160 0 0,0,2 DONE",
                  "2 160 5 DONE","4 160 5 DONE","11 160 5 DONE","9 -1 5 DONE","9 161 5 DONE"]
    packet = ("\n".join(lines + malformed) + "\n").encode()
    flags = ["-std=gnu++17","-O2","-Wall","-Wextra","-Werror"]
    if a.sanitize:
        flags += ["-fsanitize=address,undefined","-fno-sanitize-recover=all",
                  "-fno-omit-frame-pointer","-no-pie"]
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = Path(tmp)/"kernel.cpp", Path(tmp)/"kernel"
        src.write_text(CXX)
        subprocess.run([a.cxx,*flags,"-I",include,src,"-o",exe],check=True)
        output = subprocess.run([exe], input=packet, check=True, timeout=60,
                                stdout=subprocess.PIPE).stdout
    answers = output.decode().splitlines()
    v.check(len(answers) == len(rows) + len(malformed), "result count mismatch")
    v.check(answers[len(rows):] == ["invalid"] * len(malformed), "accepted malformed input")
    counts, by_depth, status, checks = Counter(), Counter(), Counter(), Counter()
    peak_work = 0
    for case, line in zip(rows, answers):
        kind, history, proposal, depth, limit, expected = case
        try:
            ans = unpack(line, proposal)
            metrics = validate(history,ans,depth=depth,limit=limit,expect=expected)
            if kind == "work-cut":
                v.check(ans["status"] == "limit", "ignored work cut")
        except ValueError as exc:
            raise ValueError(f"{case}: {line} => {exc}") from exc
        peak_work = max(peak_work, ans["work"])
        counts[kind] += 1
        status[ans["status"]] += 1
        by_depth[str(ans["plies"])] += 1
        checks.update({k:m for k,m in metrics.items() if k in
                       ("nodes","replies","immediate_replies","continued_replies")})
    counts["invalid"] = len(malformed)
    return dict(rule=ca.RULE, games=0, qualification=False, native_full_search=False,
                sanitizer=a.sanitize, samples=dict(counts), total=len(answers), status=dict(status),
                plies=dict(by_depth), max_work=peak_work, verified=dict(checks),
                input_sha256=sha256(packet).hexdigest(), output_sha256=sha256(output).hexdigest(),
                headers={f:sha256((include/f).read_bytes()).hexdigest()
                         for f in ("caroguard.h","caroproof.h")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    for name, basename in (("fixtures","caro-proof"), ("probes","caro-probe"),
                           ("race","caro-root-race")):
        parser.add_argument("--"+name, type=Path, default=ROOT/"openings"/(basename+".json"))
    parser.add_argument("--cxx", default=os.environ.get("CXX","g++-14"))
    parser.add_argument("--sanitize", action="store_true")
    print(json.dumps(run(parser.parse_args()), indent=2))
