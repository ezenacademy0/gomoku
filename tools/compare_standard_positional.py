"""Paired blinded positional gate; positional candidate and baseline, no live matches."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from verify_standard_positional import HASH, from_xy, label, load, boards


def ask(path, f, fixed):
    cmd=['START 15','INFO rule 1','INFO timeout_turn 100','BOARD']
    for color,k in [(1,'black'),(2,'white')]:
        cmd += [f"{x},{y},{1 if color==f['candidate'] else 2}" for x,y in f[k]]
    env={**os.environ,'GOMOKU_FIXED_DEPTH':'3'}
    p=subprocess.run([path],input='\n'.join(cmd+['DONE','END','']),text=True,
                     env=env,capture_output=True,check=True,timeout=20)
    coords=re.findall(r'^([0-9]+),([0-9]+)$',p.stdout,re.MULTILINE)
    if len(coords)!=1: raise ValueError(('PBrain outputs',p.stdout))
    out={'move':list(map(int,coords[0]))}
    stats=re.search(r'^fixed (\d+) (\d+)$',p.stderr,re.MULTILINE)
    if fixed and stats:
        out['nodes'], out['measured_us']=map(int,stats.groups())
    elif fixed: out['shortcut_without_search_report']=True
    return out


def compare(data, paths):
    ids=('base','candidate')
    sha={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in paths.items()}
    modes={}
    for mode in ('timed_100ms','fixed_depth_3'):
        fixed=mode=='fixed_depth_3'
        rows=[]
        for i,f in enumerate(data['fixtures']):
            out={}
            for engine in ids[::1 if i%2==0 else -1]:
                key=engine+('_depth' if fixed else '')
                out[engine]=ask(paths[key],f,fixed)
            own,opp=boards(f)
            for engine,r in out.items():
                r['grade']=label(own,opp,from_xy(r['move']),f['goal'])
            rows.append({'id':f['id'],'goal':f['goal'],**out})
        modes[mode]=rows
    return {'fixture_sha256':HASH,'binary_sha256':sha,'modes':modes,
            'note':'Independent hand-designed six-board gate, one call per binary per board, alternating A/B order across fixtures. A successful short defense is not a global save.'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('base','candidate','base_depth','candidate_depth'):
        p.add_argument('--'+k.replace('_','-'),dest=k,type=Path,required=True)
    args=p.parse_args()
    print(json.dumps(compare(load(),{k:v.resolve() for k,v in vars(args).items()}),indent=2))
