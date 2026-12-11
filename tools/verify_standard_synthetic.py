"""Read-only synthetic holdout. CLI never starts a game. Requires audit_standard_vcf.py."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from audit_standard_vcf import (FULL, direct, from_xy, members, ray_win, ray_wins,
                                shortest, solve, verify, xy)

HASH="6ced437e0755dd96c31ba10af697a36cae53496d5b210655dad9e27e0a280094"
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"analysis/standard_synthetic_holdout_v1.json"
# This protocol budget was chosen before seeing the new candidate's outputs.
TURN_MS=200


def load(path=DATA):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=HASH:
        raise ValueError("fixture file changed; regenerate a versioned holdout, not labels")
    return json.loads(raw)


def boards(f):
    b,w=tuple(sum(from_xy(pt) for pt in f[k]) for k in ("black","white"))
    c=f["candidate"]
    if (b&w or b.bit_count()!=len(f["black"]) or w.bit_count()!=len(f["white"])
            or c not in (1,2) or b.bit_count()-w.bit_count()!=c-1):
        raise ValueError("invalid colors, overlap, or turn")
    if any(ray_win(s,m) for s in (b,w) for m in members(s)):
        raise ValueError("fixture begins with a terminal position")
    return (b,w) if c==1 else (w,b)


def classify(own,opp,p,horizon):
    """Classify only the proposed move, not the minimax value of the whole position."""
    if p&(own|opp):
        raise ValueError("probe occupied")
    new=own|p
    if ray_win(new,p):
        return {"label":"candidate_wins_immediately"}
    if ray_wins(opp,new):
        return {"label":"opponent_immediate_win"}
    forced=ray_wins(new,opp)
    if not forced:
        return {"label":"no_forcing_four"}
    if forced.bit_count()>1:
        return {"label":"candidate_fork_proved_win"}
    block=forced
    # The forced block might also be a terminal; earlier opponent-immediate
    # check rules that out.  Include ALL candidate moves, not just a shortlist.
    legal, losing, escapes=0,0,[]
    position=opp|block
    for reply in members(FULL & ~(new|position)):
        legal+=1
        if not ray_win(new|reply,reply):
            witness=solve(position,new|reply,horizon)
            if witness:
                verify(position,new|reply,witness)
                losing+=1
                continue
        escapes.append(xy(reply))
    return {"label":"poisoned_four_proved" if legal>0 and not escapes else
                  "forced_reply_but_no_universal_certificate_within_bound",
            "forced_block":xy(block),"legal_replies_after_block":legal,"proven_losing_replies":losing,
            "number_of_unresolved_replies":len(escapes)}


def ask(exe,f,ms):
    """One fresh process per immutable position. No persona, openings or prior memory."""
    rec=["START 15","INFO rule 1",f"INFO timeout_turn {ms}","BOARD"]
    for color,name in [(1,"black"),(2,"white")]:
        rec+= [f"{x},{y},{1 if color==f['candidate'] else 2}" for x,y in f[name]]
    rec+=["DONE","END"]
    result=subprocess.run([str(Path(exe).resolve())],input="\n".join(rec)+"\n",capture_output=True,
                          text=True,timeout=5)
    choices=re.findall(r"^([0-9]+),([0-9]+)$",result.stdout,re.MULTILINE)
    if result.returncode or len(choices)!=1:
        raise ValueError(f"pbrain did not return one move: {result.stdout[:150]!r}")
    return list(map(int,choices[0]))


def run(data,engine=None):
    h=data["attacker_turns_after_reply"]
    rows=[]
    for f in data["fixtures"]:
        own,opp=boards(f)
        probe=from_xy(f["probe"])
        res=classify(own,opp,probe,h)
        if res["label"]!=f["expected"]:
            raise ValueError(f"{f['id']}: frozen label disagrees with independent proof")
        row={"id":f["id"],"family":f["family"],"probe":f["probe"],**res}
        if engine:
            move=ask(engine,f,TURN_MS)
            m=from_xy(move)
            actual=classify(own,opp,m,h)
            # A DIFFERENT move is not necessarily good. Check immediate bounded
            # continuous-fours after it, independent of the named probe.
            vcf=None if ray_win(own|m,m) else shortest(opp,own|m,h)
            if vcf: verify(opp,own|m,vcf)
            row.update({"engine_move":move,"engine_selected_probe":move==f["probe"],
                        "engine_move_class":actual["label"],
                        "opponent_direct_vcf_after_engine_move":bool(vcf)})
        rows.append(row)
    return {"fixture_sha256":HASH,"fixtures":len(rows),"families":len({r["family"] for r in rows}),
            "turn_ms":TURN_MS if engine else None,
            "candidate_sha256":hashlib.sha256(Path(engine).read_bytes()).hexdigest() if engine else None,
            "rows":rows}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine",help="optional pre-approved fixed pbrain executable (one move per position)")
    args=parser.parse_args()
    print(json.dumps(run(load(),args.engine),indent=2))
