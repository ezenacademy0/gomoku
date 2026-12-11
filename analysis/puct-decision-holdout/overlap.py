"""Read-only D4+global color-exchange duplicate audit for named prior material, not a claim about unknown datasets.
python3 -B overlap.py frozen.json /path/to/repo /path/to/developer-training-corpus.json
"""
import argparse,hashlib,json
from pathlib import Path
def sym(points):
    keys=[]
    for k in range(16):
        z=bytearray(225)
        for x,y,c in points:
            if k&1:x,y=y,x
            if k&2:x=14-x
            if k&4:y=14-y
            z[y*15+x]=c if not(k&8) else 3-c
        keys.append(bytes(z))
    return min(keys)
def hist(ms):return [[m[0],m[1],1+j%2] for j,m in enumerate(ms)]
def load(p):return json.loads(p.read_bytes())
def run(fr,repo,corpus):
    assert hashlib.sha256(fr.read_bytes()).hexdigest()=='adb099d834a54f77b114a233cb090ce7ebe631768128e1fda1d222b3aa3ac292'
    assert hashlib.sha256(corpus.read_bytes()).hexdigest()=='f3d1b283ce956ac4554ea0e2383d8b506fdf17e722581b10ee4d4640fadd5b2e'
    mine={sym(hist(r['board']['history'])):r['id'] for r in load(fr)['slots'] if r['board']};assert len(mine)==6
    sources={}
    def note(name,src):
        n=0;over=[]
        for board in src:
            n+=1
            if (k:=sym(board)) in mine:over.append(mine[k])
        sources[name]=dict(compared=n,collisions=over)
        assert not over
    note('Data-driven model developer corpus, all splits',[hist(r['moves']) for r in load(corpus)])
    rr=repo/'analysis'
    for fn in ('standard_synthetic_holdout_v1.json','standard_positional_holdout_v1.json'):
        note(fn,[[[*p,cc] for cc,side in ((1,'black'),(2,'white')) for p in row[side]] for row in load(rr/fn)['fixtures']])
    note('quiet-decision/holdout.json',[[[*p,cc] for cc,side in ((row['c'],'own'),(3-row['c'],'op')) for p in row[side]] for row in load(rr/'quiet-decision/holdout.json')])
    note('hybrid-value/exact-four-inputs.json',[[[i%15,i//15,'BW'.index(c)+1]for i,c in enumerate(''.join(row['board']))if c!='.']for row in load(rr/'hybrid-value/exact-four-inputs.json')['boards']])
    for p in [rr/'standard8_positions.jsonl',repo/'benchmarks/standard-deep-v3-500ms.jsonl']:
        seq=[]
        for ln in p.read_text().splitlines():
            ar=json.loads(ln)
            if ar.get('type')!='game':continue
            legs=hist(ar['opening']+ar['moves'])
            seq.extend(legs[:i] for i in range(20,min(34,len(legs))+1))
        note(p.name,seq)
    print(json.dumps(sources,sort_keys=True))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('fixture',type=Path);parser.add_argument('repo',type=Path);parser.add_argument('corpus',type=Path)
    q=parser.parse_args();run(q.fixture,q.repo,q.corpus)
