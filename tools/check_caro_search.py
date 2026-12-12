#!/usr/bin/env python3
"""Run autonomous Caro v3 cross-checks, not a strength or speed test."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile

from check_caro_guard import cases, formats, full, invalid
from check_caro_proof import load
import verify_caro_proof as v
import verify_caro_search as s

CPP = r"""
#include "carosearch.h"
#include <iostream>
#include <sstream>
int main() {
    using namespace Command::CaroGuard;
    for (std::string line; std::getline(std::cin,line); ) {
        std::istringstream input(line);
        std::vector<int> history;
        int nodes, ms;
        if (!(input >> nodes >> ms) || !readHistory(input, history)) {
            std::cout << "invalid\n";
            continue;
        }
        Position p;
        for (int cell : history)
            if (!p.append(cell))
                return 3;
        auto answer = CaroSearch::select(p, nodes, ms);
        if (answer.point == -1)
            std::cout << "invalid\n";
        else
            std::cout << answer.json() << '\n';
    }
}
"""


def add_inputs(parser):
    for arg,name in (("fixtures","caro-search"),("proofs","caro-proof"),
                     ("probes","caro-probe"),("race","caro-root-race")):
        parser.add_argument("--"+arg,type=Path,default=s.ROOT/"openings"/(name+".json"))


def collect(a, expanded=False):
    old = cases(a.probes,a.race)
    data = {k:{"moves":h} for k,h in old.items()}
    for k,row in load(a.proofs).items():
        data[k] = {"moves":row["moves"],"bound":row.get("plies")}
    data.update(s.fixtures(a.fixtures,expanded))
    return data,old


def validate(row,answer,cap=2048,*,complete=True):
    losses = s.verify(row,answer,cap=cap,require_complete=complete)
    if row.get("bound") is not None:
        v.check(row["bound"] == answer["plies"], "v2 proof changed")
    return losses


def run(a):
    data,old = collect(a,True)
    rows = [(k,x,2048,100) for k,x in data.items()]
    rows.extend(("random-ending",row,2048,100) for row in s.random_endings())
    quiet = data["quiet-center-black-0"]
    for cap in (0,1,2,5,10):
        rows.append(("cut-nodes",quiet,cap,100))
    rows.append(("cut-time",quiet,2048,0))
    rows.append(("last",{"moves":full()[:-1]},2048,100))
    commands = [" ".join([str(n),str(ms),*formats(x["moves"]),"DONE"])
                for _,x,n,ms in rows]
    bad = ["2048 100 " + " ".join([*tokens,"DONE"]) for tokens in invalid(old)]
    bad += ["2048 100 0,0,2","2049 100 DONE","-1 100 DONE","1 -1 DONE","1 101 DONE"]
    blob = ("\n".join(commands+bad)+"\n").encode()
    include = a.source.resolve()/"Rapfi/command"
    flags = ["-std=gnu++17","-Wall","-Wextra","-Werror","-O2"]
    if a.sanitize:
        flags += ["-fsanitize=address,undefined","-fno-sanitize-recover=all",
                  "-fno-omit-frame-pointer","-no-pie"]
    with tempfile.TemporaryDirectory() as tmp:
        src,exe = Path(tmp)/"kernel.cpp",Path(tmp)/"kernel"
        src.write_text(CPP)
        subprocess.run([a.cxx,*flags,"-I",include,src,"-o",exe],check=True)
        result = subprocess.run([exe],input=blob,stdout=subprocess.PIPE,timeout=60,check=True)
    lines = result.stdout.decode().splitlines()
    v.check(len(lines) == len(rows)+len(bad) and lines[len(rows):] == ["invalid"]*len(bad),
            "invalid request not refused")
    modes,stops,outcomes = Counter(),Counter(),Counter()
    excluded = peak = 0
    for (name,row,cap,ms),line in zip(rows,lines):
        try:
            answer = json.loads(line)
            excluded += validate(row,answer,cap,complete=not name.startswith("cut-"))
            if name.startswith("cut-"):
                v.check(answer["stop"] == ("clock" if not ms else "nodes") and
                        not answer["depth"] and answer["wdl"] is None, "cutoff misreported")
            if row.get("oracle"):
                table = s.outcomes(row["moves"])
                v.check(answer["mode"] in ("exact","guard") and
                        table[answer["point"]] == max(table.values()), "wrong endpoint choice")
                outcomes["random_ending"] += 1
            if "draw" in row:
                outcomes["sole_draw"] += 1
            if "plies" in row:
                outcomes["preempt_"+str(row["plies"])] += 1
            modes[answer["mode"]] += 1
            stops[answer["stop"]] += 1
            peak = max(peak,answer["nodes"])
        except ValueError as exc:
            raise ValueError(f"{name}: {line} => {exc}") from exc
    return dict(rule=s.RULE,qualification=False,games=0,standard_search=False,
                total=len(lines),invalid=len(bad),modes=dict(modes),stops=dict(stops),
                defenses=dict(outcomes),proved_losing_candidates=excluded,max_nodes=peak,
                sanitizer=a.sanitize,input_sha256=sha256(blob).hexdigest(),
                output_sha256=sha256(result.stdout).hexdigest(),
                headers={item: sha256((include/item).read_bytes()).hexdigest() for item in
                         ("caroguard.h","caroproof.h","carosearch.h")})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    add_inputs(p)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--cxx",default=os.environ.get("CXX","g++-14"))
    p.add_argument("--sanitize",action="store_true")
    print(json.dumps(run(p.parse_args()),indent=2))
