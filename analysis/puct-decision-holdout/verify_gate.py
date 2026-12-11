"""Independent positive verifier. No imported game engines, proof search or embedded winning-window solver.
Generate-pipeline encodings use 15*y+x. Ray through the new stone; exact five (never six).
"""
import argparse,functools,hashlib,json
from collections import Counter
from pathlib import Path
H='adb099d834a54f77b114a233cb090ce7ebe631768128e1fda1d222b3aa3ac292';FULL=(1<<225)-1
def bits(x):
    while x:
        b=x&-x;yield b.bit_length()-1;x^=b
def square(x,y):return 0<=x<15 and 0<=y<15
def victory(a,m):
    x,y=m%15,m//15
    for u,v in ((1,0),(0,1),(1,-1),(1,1)):
        L=1
        for t in (1,-1):
            i,j=x+t*u,y+t*v
            while square(i,j) and (a>>(15*j+i))&1:L+=1;i+=t*u;j+=t*v
        if L==5:return True
    return False
@functools.lru_cache(maxsize=30000)
def potential(a):return sum(1<<m for m in bits(FULL^a) if victory(a|1<<m,m))
def ends(a,d):return potential(a)&~d
def iv(pt):
    x,y=pt;assert square(x,y);return y*15+x
def verify(a,d,proof):
    assert proof
    for k,(m,z) in enumerate(proof):
        assert 0<=m<225 and not((a|d)>>m)&1 and 0<=k<5
        a|=1<<m
        if victory(a,m):assert z==[] and k==len(proof)-1;return k+1
        # All nonblocking opponent moves lose on an advertised endpoint, unless they win now.
        assert ends(d,a)==0
        actual=list(bits(ends(a,d)));assert actual==z and z
        if len(z)>1:assert k==len(proof)-1 and k+2<=5;return k+2
        d|=1<<z[0]
    raise ValueError('truncated line')
def board(history):
    b=[0,0]
    for j,p in enumerate(history):
        i=iv(p);assert not((b[0]|b[1])>>i)&1;b[j%2]|=1<<i;assert not victory(b[j%2],i)
    c=len(history)%2;return b[c],b[1-c]
def check(fr):
    assert hashlib.sha256(fr.read_bytes()).hexdigest()==H
    doc=json.loads(fr.read_bytes());signatures=set();results=[]
    for slot in doc['slots']:
        r=slot['board'];id=slot['id'];assert r and (slot['color']==1+len(r['history'])%2);a,d=board(r['history'])
        assert not ends(a,d) and not ends(d,a) and r['d4'] not in signatures;signatures.add(r['d4'])
        legal=list(bits(FULL&~(a|d)));assert [m for m,*_ in r['actions']]==legal and len(legal)==r['legal']
        cnt=Counter();minp=6;rev=0
        for m,g,aidx,didx in r['actions']:
            cnt[g]+=1
            if g=='W':
                assert aidx is not None and didx is None;pf=r['certificates'][aidx];assert pf[0][0]==m
                minp=min(minp,verify(a,d,pf))
            elif g=='L':assert aidx is None and didx is not None;verify(d,a|1<<m,r['certificates'][didx])
            elif g=='U':assert aidx is None and didx is None
            elif g=='QW':
                assert aidx is None and didx is None and iv(r['pivot'])==m and not ends(a|1<<m,d) and not ends(d,a|1<<m)
                A=a|1<<m;quiet=r['quiet_proof'];branch=quiet['replies']
                assert [q for q,k in branch]==list(bits(FULL&~(A|d)))
                for q,k in branch:assert not victory(d|1<<q,q);verify(A,d|1<<q,quiet['continuations'][k])
                rev=len(branch)
            else:raise AssertionError('unrecognized')
        if id[0]=='D':
            assert minp>=3
            assert all(ends(a|1<<m,d).bit_count()<2 for m in legal)  # independent no 2-turn fork
        assert {k:x for k,x in r['counts'].items() if x}==dict(cnt) and cnt['W']+cnt['QW']>0 and cnt['L']>0
        results.append(dict(id=id,legal=len(legal),W=cnt['W']+cnt['QW'],L=cnt['L'],U=cnt['U'],quiet_wins=cnt['QW'],explicit_quiet_reply_certificates=rev,direct_shortest_attacker_turns=minp if cnt['W'] else None))
    return results
if __name__=='__main__':
    q=argparse.ArgumentParser();q.add_argument('data',type=Path);a=q.parse_args()
    for r in check(a.data):print(json.dumps(r))
