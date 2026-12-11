"""No search outputs or timing enter fixture selection; generator is separate from both candidates.
python3 gen.py /path/to/repo/tools /path/to/old/result.json frozen.json
"""
from pathlib import Path
import random,hashlib,json,sys
from itertools import chain
sys.path.insert(0,sys.argv[1])
import renju_referee as renju
D=((1,0),(0,1),(1,1),(1,-1))
def victory(b,x,y,c,r):
    for dx,dy in D:
        n=1;caps=0
        for s in (-1,1):
            a=x+s*dx;q=y+s*dy
            while 0<=a<15 and 0<=q<15 and b[q][a]==c:n+=1;a+=s*dx;q+=s*dy
            caps+=0<=a<15 and 0<=q<15 and b[q][a]==3-c
        if (n>=5 if r==0 or r==2 and c==2 else n==5 and (r!=3 or caps<2)):return True
    return False
def dh(moves):
    zz=[]
    for t in range(8):
        p=bytearray(225)
        for j,(x,y) in enumerate(moves):
            if t&4:x,y=y,x
            if t&2:x=14-x
            if t&1:y=14-y
            p[15*y+x]=1+j%2
        zz.append(bytes(p))
    return hashlib.sha256(min(zz)).hexdigest()
prev=json.loads(Path(sys.argv[2]).read_bytes())['layout']
prior={dh([tuple(map(int,m.split(','))) for m in s.split()[3:]]) for s in prev}
rows=[];orig=len(prior)
for rule in range(4):
    for k,ply in enumerate((12,19,24,31)):
        seed=77048141+7183*rule+109*k;rng=random.Random(seed)
        for attempt in range(1,73):
            b=[[0]*15 for _ in range(15)];ms=[]
            sx,sy=[(6,8),(9,5),(4,8),(7,7)][k]
            for j in range(ply):
                for _ in range(512):
                    if k==0:x,y=sx+rng.randrange(-3,4),sy+rng.randrange(-3,4)
                    elif k==1:
                        s=j%4<2;x=(5 if s else 10)+rng.randrange(-3,4);y=(9 if s else 4)+rng.randrange(-3,4)
                    elif k==2:x,y=rng.randrange(0,10),rng.randrange(4,14)
                    else:x,y=rng.randrange(2,14),rng.randrange(1,13)
                    if b[y][x]:continue
                    c=1+j%2
                    if victory(b,x,y,c,rule):continue
                    if rule==2 and renju.classify(b,x,y,c)!='legal':continue
                    break
                else:raise RuntimeError('no usable history')
                ms.append([x,y]);b[y][x]=c
            if any(victory(b,x,y,c,rule) for y in range(15) for x in range(15) if not b[y][x] for c in (1,2)):continue
            sig=dh(ms)
            if sig in prior:continue
            prior.add(sig);rows.append(dict(rule=rule,case=k,id=f'R{rule}-s{k}',seed=seed,proposal=attempt,ply=ply,moves=ms,d4=sig));break
        else:raise RuntimeError('no quiet board')
assert len(rows)==16 and len(prior)==orig+16
raw=(json.dumps(rows,sort_keys=True,separators=(',',':'))+'\n').encode();dst=Path(sys.argv[3])
if dst.exists():assert dst.read_bytes()==raw
else:dst.write_bytes(raw)
print('SHA256:',hashlib.sha256(raw).hexdigest(),'; proposals',[r['proposal'] for r in rows])
