"""Single candidate; four preselected historical decision probes, never game scores.
Run at project root: python3 -B tools/probe_standard_20s.py BINARY NEW_JSONL
Fresh process per position. No substitutes or re-attempts on timeout.
"""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import audit_standard_vcf as judge
from match import Brain,MatchError,req

TARGETS=((4,20),(5,35),(7,49),(8,20))
FIXTURE="abba068c5b2bea46ffe87ec13b90c00465ddf7d2ee179032bdd7142eecc63fd1"
ENGINE="811c02dc78fa20e37c5d08327aec034706c88c294f2466b8c5a0158151f3b122"
CLOCK=20000

def verdict(own,opp,xy):
    m=judge.from_xy(xy)
    if (own|opp)&m:raise ValueError("occupied move")
    if judge.ray_win(own|m,m):return {"result":"own_immediate_win"}
    line=judge.shortest(opp,own|m,7)
    if not line:return {"result":"unresolved_no_direct_vcf_through_7"}
    judge.verify(opp,own|m,line)
    return {"result":"proven_short_opponent_win","line":judge.encode(line)}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("binary",type=Path);ap.add_argument("output",type=Path)
    a=ap.parse_args();exe=a.binary.resolve();source=Path("analysis/standard8_positions.jsonl")
    if judge.digest(exe)!=ENGINE or judge.digest(source)!=FIXTURE:raise ValueError("unregistered binary or corpus")
    games={g["id"]:g for g in judge.load_games(source)}
    with a.output.open("x") as f:
        def record(x):f.write(json.dumps(x,sort_keys=True)+"\n");f.flush()
        record(dict(procedure="20s historical Standard decisions (not matches)",engine=ENGINE,source=FIXTURE,clock_ms=CLOCK,declared_targets=TARGETS,affinity=sorted(os.sched_getaffinity(0))))
        for game,ply in TARGETS:
            g=games[game]; hist=g["opening"]+g["moves"]; color=1+(ply-1)%2; assert color==g["candidate_color"]
            own=opp=0;fields=[]
            for j,(x,y) in enumerate(hist[:ply-1]):
                m=judge.from_xy((x,y));assert not ((own|opp)&m)
                if 1+j%2==color:own|=m;side=1
                else:opp|=m;side=2
                assert not judge.ray_win(own if side==1 else opp,m)
                fields.append(f"{x},{y},{side}")
            cmd="\n".join(["BOARD",*fields,"DONE"]);b=Brain([str(exe)],str(exe.parent))
            move=None; elapsed=None; fail=None
            try:
                if req(b,"START 15",5000)[0]!="OK":raise ValueError("bad START")
                b.send("INFO rule 1");b.send(f"INFO timeout_turn {CLOCK}")
                if "name=" not in req(b,"ABOUT",5000)[0]:raise ValueError("bad ABOUT")
                reply,elapsed=req(b,cmd,CLOCK)
                if not re.fullmatch(r"[0-9]{1,2},[0-9]{1,2}",reply):raise ValueError(reply)
                move=list(map(int,reply.split(",")))
                if not all(0<=p<15 for p in move):raise ValueError("out of bounds")
            except (MatchError,ValueError) as ex:fail=str(ex)
            finally:b.close()
            row=dict(game=game,ply=ply,candidate_color=color,historical_move=hist[ply-1],historical_verdict=verdict(own,opp,hist[ply-1]),board_sha256=hashlib.sha256(cmd.encode()).hexdigest(),wall_ns=elapsed,move=move,exit_code=b.p.returncode)
            if fail or b.p.returncode!=0:record({**row,"error":fail or "unclean process exit"});return 2
            record({**row,"verdict":verdict(own,opp,move)})
        return 0
if __name__=="__main__":raise SystemExit(main())
