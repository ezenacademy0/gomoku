"""Deep detector vs independent fixed probes and actual choices. No engine games."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from audit_standard_vcf import from_xy, ray_win, shortest, verify
from verify_standard_synthetic import HASH, boards, classify, load


def query(binary,rows,timeout=75):
    data=[]; indices=[]
    for num,(f,target,what) in enumerate(rows,1):
        black,white=f['black'],f['white']
        history=[]
        for j,m in enumerate(black):
            history.append(m)
            if j<len(white): history.append(white[j])
        flat=[v for pair in history for v in pair]
        data.append(" ".join(map(str,[num,len(history),*target,f['candidate'],*flat])))
        indices.append((f['id'],what))
    p=subprocess.run([str(Path(binary).resolve())],input='\n'.join(data)+'\n',
        text=True,capture_output=True,timeout=timeout,check=True)
    output={}
    for i,line in enumerate(p.stdout.splitlines()):
        n,poison=re.search(r"^(\d+).*?\bproof=(\d+)/8",line).groups()
        if int(n)!=i+1: raise ValueError("detector result ID mismatch")
        m=re.search(r"\bdirect=(\d+)/8",line)
        output[indices[i]]={'rejected_transforms_of_8':int(poison),
                              'direct_transforms_of_8':int(m[1]) if m else None}
    if len(output)!=len(indices): raise ValueError("incomplete detector rows")
    return output


def compare(data,choices,probes):
    runs=list(map(lambda p:json.loads(Path(p).read_text()),choices))
    if not all(r['fixture_sha256']==HASH for r in runs):raise ValueError("fixture mismatch")
    if not all(len(r['rows'])==17 for r in runs):raise ValueError("expected 17 selections")
    by_sha={r['candidate_sha256']:{t['id']:t['engine_move'] for t in r['rows']} for r in runs}
    if len(by_sha)!=len(runs): raise ValueError("repeated candidate input")
    selecteds={f['id']:sorted(set(tuple(tab[f['id']]) for tab in by_sha.values()))
               for f in data['fixtures']}
    queryrows=[]
    for f in data['fixtures']:
        queryrows.append((f,f['probe'],'probe'))
        for mv in selecteds[f['id']]:
            queryrows.append((f,mv,','.join(map(str,mv))))
    detectors={hashlib.sha256(Path(p).read_bytes()).hexdigest():query(p,queryrows) for p in probes}
    out=[]
    for f,m,what in queryrows:
        own,opp=boards(f);move=from_xy(m)
        result=classify(own,opp,move,7)
        direct_cert=None if ray_win(own|move,move) else shortest(opp,own|move,7)
        if direct_cert:verify(opp,own|move,direct_cert)
        out.append({'id':f['id'],'role':what,'move':m,'oracle_7':result['label'],
                    'opponent_direct_vcf_within_7':bool(direct_cert),
                    'detectors':{k:v[f['id'],what] for k,v in detectors.items()}})
    return {'fixture_sha256':HASH,'choices':by_sha,'records':out,
            'note':'Probe false means inconclusive. True can signify immediate loss rather than poisoned four. A board without these certificates is not proven safe.'}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--choices',nargs='+',required=True)
    parser.add_argument('--probe',nargs='+',required=True)
    args=parser.parse_args()
    print(json.dumps(compare(load(),args.choices,args.probe),indent=2))
