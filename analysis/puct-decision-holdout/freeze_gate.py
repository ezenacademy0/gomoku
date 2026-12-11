"""Usage: taskset -c 1 python3 -B freeze_gate.py /path/to/original/tools new-frozen.json
No engine allowed. Finite generation + full root enumeration. Additional independent ray checks in verify_gate.py."""
import argparse,hashlib,json,random,sys,time
from pathlib import Path
from collections import Counter
args=argparse.ArgumentParser();args.add_argument('tools',type=Path);args.add_argument('output',type=Path);aa=args.parse_args()
sys.path.insert(0,str(aa.tools.resolve()))
import audit_standard_vcf as v
import freeze_pro_policy_gate as o
def canon(ms):
    seq=[]
    for k in range(8):
        a=bytearray(225)
        for j,(x,y) in enumerate(ms):
            if k&4:x,y=y,x
            if k&2:x=14-x
            if k&1:y=14-y
            a[y*15+x]=1+j%2
        seq.append(bytes(a))
    return hashlib.sha256(min(seq)).hexdigest()
def normal(rng,c,kind,trial):
    n=(22 if kind=='R' else 30)+(c-1)+2*((trial-1)%2)
    b=[[],[],[]];hist=[];seen=set()
    for k in range(n):
        who=1+k%2
        for _ in range(1000):
            if kind=='R':p=(rng.randrange(3,12),rng.randrange(3,12))
            else:
                # Interlocking battles across a wider footprint, no pre-planted winning threats.
                xx,yy=((7,7) if rng.randrange(5)<3 else ((5,9) if k%4<2 else (10,5)))
                p=(xx+rng.randrange(-3,4),yy+rng.randrange(-3,4))
            if p in seen:continue
            bit=v.cell(*p);s=sum(v.cell(*w) for w in b[who])
            if not v.ray_win(s|bit,bit):break
        else:raise RuntimeError('generation cap')
        hist.append(list(p));b[who].append(p);seen.add(p)
    return hist,None
def composed(rng,c,trial):
    px,py=rng.choice((6,7,8)),rng.choice((6,7,8));k=rng.randrange(8)
    def transform(t):
        x,y=t
        if k&1:x=-x
        if k&2:y=-y
        if k&4:x,y=y,x
        return x+px,y+py
    # B: clamp closed end of opponent's three before plugging the free mouth.
    # W: instead plug their split three's gap, while assembling adjacent + gapped axes.
    own=[(-5,0),(0,-1),(0,1),(-1,-1),(1,1)] if c==1 else [(0,-2),(0,-1),(-1,1),(1,-1)]
    enemy=[(-3,0),(-2,0),(-1,0)] if c==1 else [(-1,0),(1,0),(2,0)]
    gr=[[],[],[]];gr[c]=list(map(transform,own));gr[3-c]=list(map(transform,enemy))
    seen=set(gr[c]+gr[3-c])|{(px,py)}
    area=[(x,y) for y in range(1,14) for x in range(1,14) if max(abs(px-x),abs(py-y))>=4]
    n=24+c-1+2*((trial-1)%3)
    for side,j in ((1,(n+1)//2),(2,n//2)):
        while len(gr[side])<j:
            p=rng.choice(area)
            if p not in seen:gr[side].append(p);seen.add(p)
        rng.shuffle(gr[side])
    hist=[list(gr[1+i%2][i//2]) for i in range(n)]
    return hist,[px,py]
def root(ms,c):
    assert c==1+len(ms)%2 and 20<=len(ms)<=34 and len(set(map(tuple,ms)))==len(ms)
    a=[0,0,0]
    for i,xy in enumerate(ms):
        m=v.from_xy(xy);side=1+i%2
        if v.ray_win(a[side]|m,m):return None
        a[side]|=m
    return a[c],a[3-c]
def quietcert(a,d,p):
    new=a|p
    if v.ray_win(new,p) or o.endings(new,d) or o.endings(d,new):return None
    codes=[];pool=[];ids={}
    for q in v.members(v.FULL&~(new|d)):
        if v.ray_win(d|q,q):return None
        line=o.shortest(new,d|q)
        if not line:return None
        if line not in ids:ids[line]=len(pool);pool.append(o.encode(line))
        codes.append([o.idx(q),ids[line]])
    return dict(continuations=pool,replies=codes)
def selection(hist,p,c,kind):
    b=root(hist,c)
    if not b:return 'history_terminal',None
    a,d=b
    if o.endings(a,d) or o.endings(d,a):return 'initial_immediate_win',None
    low=next(v.members(v.FULL&~(a|d)))
    if kind=='Q' and low==v.from_xy(p):return 'pass_is_pivot',None
    if not o.shortest(d,a|low):return 'pass_not_refuted',None
    if kind=='Q':
        cert=quietcert(a,d,v.from_xy(p))
        if cert is None:return 'pivot_not_fully_certified',None
    else:
        own=o.shortest(a,d)
        if not own:return 'no_own_direct_proof',None
        if kind=='D' and o.horizon(own)<3:return 'only_easier_stratum',None
        cert=None
    return 'ok',cert
def main():
    rows=[];seen=set();start=time.process_time()
    for ki,kind in enumerate(('R','D','Q')):
        for c in (1,2):
            base=88150271+ki*701+c*317;rng=random.Random(base);reject=Counter();answer=None
            for attempt in range(1,97):
                hist,p=composed(rng,c,attempt) if kind=='Q' else normal(rng,c,kind,attempt)
                status,q=selection(hist,p,c,kind)
                if status!='ok':reject[status]+=1;continue
                h=canon(hist)
                if h in seen:reject['equivalent_board']+=1;continue
                seen.add(h);a,d=root(hist,c)
                details=o.all_moves(a,d,0)
                if ki==2:
                    i=o.idx(v.from_xy(p))
                    match,=[r for r in details['actions'] if r[0]==i];assert match[1]=='U'
                    match[1]='QW';details['counts']['U']-=1;details['counts']['QW']=1
                assert sum(details['counts'].get(k,0)for k in ('W','QW'))>0 and details['counts']['L']>0
                answer=dict(d4=h,history=hist,legal=225-len(hist),pivot=p,quiet_proof=q,**details)
                break
            rows.append(dict(id=kind+('B' if c==1 else 'W'),seed=base,color=c,proposals=attempt,rejections=dict(reject),board=answer))
            print(rows[-1]['id'],attempt,reject,'counts',answer and answer['counts'],round(time.process_time()-start,2),flush=True)
    data=dict(schema='Independent bounded predicate W (direct), QW (quiet all-response proof), L (opponent direct), U (unknown); no draw labels. Encoded moves use 15*y+x.',attacker_turn_limit=o.H,preregister=hashlib.sha256(Path(__file__).with_name('PREREG.md').read_bytes()).hexdigest(),
              ref_source_hashes={k:hashlib.sha256((aa.tools/k).read_bytes()).hexdigest() for k in ('audit_standard_vcf.py','freeze_pro_policy_gate.py')},slots=rows)
    bs=(json.dumps(data,sort_keys=True,separators=(',',':'))+'\n').encode()
    if aa.output.exists():assert aa.output.read_bytes()==bs
    else:aa.output.write_bytes(bs)
    print('SHA256',hashlib.sha256(bs).hexdigest())
if __name__=='__main__':main()
