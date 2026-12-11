"""Build or check frozen labels using disjoint exact-five windows and Python whole-game minimax.
Every legal move is considered; the only early-out is an immediate win. No engine dependency.
Reproduce: g++ -O2 -std=c++17 freeze.cpp -o freeze; ./freeze > raw.txt;
python3 -B verify_freeze.py raw.txt frozen.json    (creates, or independently checks byte-for-byte)
"""
import sys, functools, json, hashlib
from pathlib import Path
D=((1,0),(0,1),(1,1),(1,-1))
def windows():
    hits=[[]for _ in range(225)]
    for y in range(15):
        for x in range(15):
            for dx,dy in D:
                if not(0<=x+4*dx<15 and 0<=y+4*dy<15):continue
                cc=[(x+i*dx)+15*(y+i*dy) for i in range(5)]
                ends=[(x+i*dx)+15*(y+i*dy) for i in (-1,5) if 0<=x+i*dx<15 and 0<=y+i*dy<15]
                for q in cc:hits[q].append((sum(1<<i for i in cc),sum(1<<i for i in ends)))
    return hits
win=windows()
def exact(us,i):
    return any(us & cover==cover and not(us&ends) for cover,ends in win[i])
def solve(s,c):
    e=[i for i,v in enumerate(s) if v=='.'];n=len(e)
    # Reconstruct an explicit prefix. No prefix is terminal.
    by=[[i for i,v in enumerate(s) if v==k] for k in 'BW']
    assert len(s)==225 and len(by[0])-len(by[1])==(c==2) and len(by[0])+len(by[1])+n==225
    hist=[by[k%2][k//2] for k in range(225-n)]
    occ=[0,0]
    for k,i in enumerate(hist):
        occ[k%2]|=1<<i
        assert not exact(occ[k%2],i)
    assert all(not exact(occ[k]|1<<i,i) for k in (0,1) for i in e)
    # Precompute independently from exact-five windows with two endpoint exclusions.
    T=[]
    for side in (0,1):
        threat=[0]*(1<<n);q=[0]*(1<<n);q[0]=occ[side]
        for h in range(1,1<<n):
            lo=h&-h;q[h]=q[h^lo]|1<<e[lo.bit_length()-1]
        for h,a in enumerate(q):
            threat[h]=sum(1<<j for j,i in enumerate(e) if not (h>>j)&1 and exact(a|(1<<i),i))
        T.append(threat)
    full=(1<<n)-1
    # Current root player vs other, signed ply score gives W-in-n/D/L-in-n using their full choice sets.
    @functools.lru_cache(None)
    def optimal(me,op,side):
        avail=full^(me|op)
        if not avail:return 0
        if avail&T[side][me]:return avail.bit_count()+1
        vs=[]
        while avail:
            m=avail&-avail;avail^=m
            vs.append(-optimal(op,me|m,1-side))
        return max(vs)
    out=[-optimal(0,1<<j,2-c) for j in range(n)]
    return e,out,hist,optimal.cache_info().currsize
def main():
    raw=Path(sys.argv[1]).read_text().splitlines();res=[]
    while raw:
        a=raw.pop(0).split();h=a[0]=='H';n,seed,tries,solves=map(int,a[1:5])
        r=dict(vacant=n,seed=seed,proposals=tries,quiet_full_solves=solves,accepted=h)
        if h:
            c=int(a[5]);s=raw.pop(0);old=list(map(int,raw.pop(0).split()));e,vals,hist,nodes=solve(s,c)
            assert old==vals
            r.update(to_play=c,rows=[s[i:i+15] for i in range(0,225,15)],
                legal_history_rowmajor=hist,verified_states=nodes,
                moves=[dict(xy=[i%15,i//15],wdl=('W' if v>0 else 'L' if v<0 else 'D'),
                            terminal_plies=n+2-abs(v) if v else n) for i,v in zip(e,vals)])
        res.append(r)
    out={'description':'Synthetic; every move exact terminal W/D/L and plies with optimal quick win/slow loss. Draw means forced full-board draw, never a timeout.', 'strata':res}
    data=(json.dumps(out,indent=2)+'\n').encode();target=Path(sys.argv[2])
    if target.exists():assert target.read_bytes()==data
    else:
        with target.open('xb') as fp:fp.write(data)
    print('SHA256',hashlib.sha256(data).hexdigest())
    for r in res:
        print(r['vacant'],r['accepted'],r.get('verified_states'),[i for i in r.get('moves',[])if i['wdl']!='D'])
if __name__=='__main__':main()
