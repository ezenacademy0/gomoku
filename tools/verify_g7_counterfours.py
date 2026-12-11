"""Engine-independent Standard G7, before Black ply 49. No search clocks or game.
Run from project root: python3 -B tools/verify_g7_counterfours.py.
Only positive certificates carry meaning. Unknown is explicitly not a save.
"""
import hashlib
import json
from pathlib import Path
import audit_standard_vcf as r

def analyze():
    fixture=Path("analysis/standard8_positions.jsonl")
    if r.digest(fixture)!="abba068c5b2bea46ffe87ec13b90c00465ddf7d2ee179032bdd7142eecc63fd1":
        raise ValueError("wrong fixtures")
    g=next(j for j in r.load_games(fixture) if j["id"]==7)
    moves=(g["opening"]+g["moves"])[:48];black=white=0
    for j,p in enumerate(moves):
        m=r.from_xy(p)
        if m&(black|white):raise ValueError("duplicate stone")
        if j%2==0:black|=m;s=black
        else:white|=m;s=white
        if r.ray_win(s,m):raise ValueError("preexisting terminal")
    nodes=[]
    def check(ours,op,remaining,prefix):
        # Black to play; cover EVERY empty cell, independent of engine pruning.
        candidates=[];warm=[];certsum=hashlib.sha256();unknown=[];direct=compound=0
        for m in r.members(r.FULL&~(ours|op)):
            new=ours|m
            if r.ray_win(new,m):unknown.append(r.xy(m));continue
            line=None
            for cached in warm:
                # Fast filtering for known lines before independent ray verification.
                a,d=op,new;valid=True
                for t,rs in cached:
                    if t&(a|d):valid=False;break
                    a|=t
                    if rs==(0,):
                        if not r.ray_win(a,t):valid=False
                    elif r.direct(d,a) or tuple(r.members(r.direct(a,d)))!=rs:
                        valid=False;break
                    elif len(rs)==1:d|=rs[0]
                if valid:line=cached;break
            if line is None:
                # Eight here allows up to seven *forcing* attacks ending at a
                # two-end fork. Do not conflate this convention with a ply horizon.
                line=r.shortest(op,new,8)
                if line is not None:warm.append(line)
            if line:
                r.verify(op,new,line);direct+=1
                certsum.update(json.dumps([r.xy(m),r.encode(line)],sort_keys=True,separators=(",",":")).encode()+b"\n");continue
            forced=r.ray_wins(new,op)
            if not remaining or forced.bit_count()!=1 or r.ray_wins(op,new):
                unknown.append(r.xy(m));continue
            # White failing to occupy this single Black win loses immediately.
            reply=forced
            if r.ray_win(op|reply,reply):raise ValueError("winning counter")
            child=check(new,op|reply,remaining-1,prefix+[r.xy(m),r.xy(reply)])
            if not child["unknown"] and child["legal"]:
                compound+=1;candidates.append(dict(played=r.xy(m),mandatory=r.xy(reply)))
            else:unknown.append(r.xy(m))
        node=dict(prefix=prefix,legal=(r.FULL&~(ours|op)).bit_count(),direct=direct,compound=compound,verified_children=candidates,unknown=unknown,witnesses_sha256=certsum.hexdigest())
        nodes.append(node);return node
    root=check(black,white,2,[])
    return dict(game=7,ply=49,rule="standard_15_exact",perspective="all black choices",summary=root,nodes=nodes)
if __name__=="__main__":print(json.dumps(analyze(),indent=2))
