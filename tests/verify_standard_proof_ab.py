#!/usr/bin/env python3
"""Small held-in A/B diagnostic. Not a strength estimate or an independent position set."""
from verify_standard_proof import fixture, run, transform, require
from pathlib import Path
import argparse, hashlib, json

def identity(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--baseline', type=Path, required=True)
    ap.add_argument('--engine', type=Path, required=True)
    ap.add_argument('--config', type=Path, required=True)
    args=ap.parse_args()
    moves=fixture()
    output={'baseline':identity(args.baseline), 'engine':identity(args.engine), 'side':'White',
            'threads':1, 'max_depth':39, 'hash_kib':131072, 'trials':[]}
    for ms in (350,3000):
        for t in range(8):
            board=[transform(p,t) for p in moves[:-1]]
            expected=transform(moves[-1],t)
            trial={'symmetry':t,'turn_ms':ms,'witness':expected}
            order=('baseline','engine') if t % 2 == 0 else ('engine','baseline')
            for name in order:
                ans=run(getattr(args,name),args.config,board,ms=ms)
                label='Gomoku-Lab 1"' if name=='baseline' else 'Gomoku-Lab 1 Cert-1"'
                require(label in ans.pop('identity'),name,ans)
                ans['witness_chosen']=ans['move']==expected
                require('proof' not in ans or (name=='engine' and ans['witness_chosen']),ans)
                trial[name]=ans
            output['trials'].append(trial)
    print(json.dumps(output,indent=2))

if __name__=='__main__':
    main()
