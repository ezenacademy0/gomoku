"""Independent ray-only >=5 proof replayer; no search or generated move ordering imported."""
import hashlib,json,sys
from collections import Counter
from functools import lru_cache
from pathlib import Path
SHA='dd67b709fc10a5e1eff001bcf48cbdab6314cd37146722331952232336cd86a2'
FULL=(1<<225)-1
def bits(x):
    while x:b=x&-x;yield b.bit_length()-1;x^=b
def span(s,m):
    x,y=m%15,m//15;best=0
    for u,v in ((1,0),(0,1),(1,1),(1,-1)):
        n=1
        for t in (-1,1):
            i=x+t*u;j=y+t*v
            while 0<=i<15 and 0<=j<15 and s&(1<<(15*j+i)):n+=1;i+=t*u;j+=t*v
        best=max(n,best)
    return best
@lru_cache(20000)
def options(s):return sum(1<<m for m in bits(FULL&~s) if span(s|1<<m,m)>=5)
def recent(s,m):return span(s,m)>=5
def check(s,d,line):
    assert line
    for j,(m,nexts) in enumerate(line):
        assert (s|d)&(1<<m)==0 and j<5;s|=1<<m
        if recent(s,m):assert nexts==[] and j==len(line)-1;return
        assert (options(d)&~s)==0  # ignoring a threat cannot itself win now
        e=list(bits(options(s)&~d));assert e and e==nexts
        if len(e)>1:assert j==len(line)-1 and j+2<=5;return
        d|=1<<e[0]  # only nonlosing reply
    raise AssertionError('finite certificate unfinished')
def validate(f):
    assert hashlib.sha256(f.read_bytes()).hexdigest()==SHA;report=[]
    for key,row,rej in json.loads(f.read_bytes()):
        if not row:report.append((key,'miss',rej));continue
        b=[0,0];h=row['moves']
        for j,k in enumerate(h):
            assert 0<=k<225 and (b[0]|b[1])&1<<k==0
            b[j%2]|=1<<k;assert not recent(b[j%2],k)
        s,d=b[len(h)%2],b[1-len(h)%2]; assert 8<=len(h)<=24
        if key!='C':assert not(options(s)&~d) and not(options(d)&~s)
        else:
            mask=options(s)&~d;assert mask.bit_count()==1 and span(s|mask,next(bits(mask)))==6
        assert list(bits(FULL&~(s|d)))==[a[0]for a in row['actions']]
        bank=row['witnesses'];counts=Counter()
        for m,g,a,opp in row['actions']:
            if g=='W':
                assert a is not None and opp is None and bank[a][0][0]==m;check(s,d,bank[a])
            elif g=='L':
                assert a is None and opp is not None and not recent(s|1<<m,m);check(d,s|1<<m,bank[opp])
            elif g=='QW':
                assert a is None and opp is None and m==row['pivot'];s2=s|1<<m
                assert not recent(s2,m)and not(options(s2)&~d)and not(options(d)&~s2)
                assert list(bits(FULL&~(s2|d)))==[p for p,_ in row['quiet']]
                for p,i in row['quiet']:assert not recent(d|1<<p,p);check(s2,d|1<<p,bank[i])
            else:assert g=='U'and a is None and opp is None
            counts[g]+=1
        assert counts==row['counts'];report.append((key,len(h),'BW'[len(h)%2],dict(counts),len(row['quiet'])))
    return report
if __name__=='__main__':print(json.dumps(validate(Path(sys.argv[1]))))
