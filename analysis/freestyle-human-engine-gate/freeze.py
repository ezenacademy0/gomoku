"""Stand-alone Freestyle full positive tactical certificates; no engines and no external dependencies."""
from functools import lru_cache
from pathlib import Path
from collections import Counter
import hashlib,json,random,sys
N=15;S=20
FULL=sum(1<<(S*y+x)for y in range(N)for x in range(N))
DIR=((1,0),(0,1),(1,1),(-1,1))
GS=[(dx+S*dy,sum(1<<(x+S*y)for y in range(N)for x in range(N)if 0<=x+4*dx<N and 0<=y+4*dy<N))for dx,dy in DIR]
def bit(cell):return 1<<(cell%15+S*(cell//15))
def cells(mask):
    while mask:
        b=mask&-mask;yield b;mask^=b
def ix(b):
    i=b.bit_length()-1;return 15*(i//S)+i%S
def win(s):return any((s&(s>>d)&(s>>(2*d))&(s>>(3*d))&(s>>(4*d))&start)for d,start in GS)
@lru_cache(65536)
def threats(s,opp,need):
    out=0;vac=FULL&~(s|opp)
    for d,start in GS:
        z=[s>>(d*i)for i in range(5)]
        u=[vac>>(d*i)for i in range(5)]
        for i in range(5):
            for j in (range(i+1,5) if need==2 else (i,)):
                a=start&u[i]&u[j]
                for t in range(5):
                    if t!=i and t!=j:a&=z[t]
                out|=(a<<(i*d))|(a<<(j*d))
    return out
def ends(s,d):return threats(s,d,1)
def forcing(s,d):return threats(s,d,2)
@lru_cache(65536)
def solve(s,d,h):
    e=ends(s,d)
    if e:return ((ix(e&-e),()),)
    if h<2:return ()
    danger=ends(d,s)
    cand=forcing(s,d)&(danger if danger else FULL)
    for m in cells(cand):
        if danger&~m:continue
        q=ends(s|m,d)
        seq=(ix(m),tuple(ix(i)for i in cells(q)))
        if q.bit_count()>=2:return (seq,)
        if h>=3 and q:
            f=solve(s|m,d|q,h-1)
            if f:return (seq,)+f
    return ()
def direct(s,d,m):
    if win(s|m):return ((ix(m),()),)
    if ends(d,s|m):return ()
    q=ends(s|m,d);seq=(ix(m),tuple(ix(i)for i in cells(q)))
    if q.bit_count()>1:return (seq,)
    if q and (f:=solve(s|m,d|q,4)):return (seq,)+f
    return ()
def root(moves):
    s=[0,0]
    for i,p in enumerate(moves):
        assert 0<=p<225 and not bit(p)&(s[0]|s[1])
        s[i%2]|=bit(p);assert not win(s[i%2])
    return s[len(moves)%2],s[(len(moves)+1)%2]
def characterize(moves,pivot=None,quiet=None):
    s,d=root(moves); bank=[];ids={}; actions=[]
    def code(p):
        if not p:return None
        if p not in ids:ids[p]=len(bank);bank.append(p)
        return ids[p]
    for m in cells(FULL&~(s|d)):
        a=direct(s,d,m);o=() if win(s|m)else solve(d,s|m,5);assert not(a and o)
        g='W'if a else 'L'if o else 'U'
        if quiet and ix(m)==pivot:assert g=='U';g='QW'
        actions.append([ix(m),g,code(a),code(o)])
    qcert=[[p,code(pf)]for p,pf in (quiet or ())]
    return {'moves':moves,'actions':actions,'witnesses':bank,'quiet':qcert,'pivot':pivot,'counts':dict(Counter(r[1] for r in actions))}
def composed(white,r,trial):
    # Fresh dual same-side diagonals crossed against an interrupted horizontal line;
    # second position deliberately has a gapped asymmetric vertical progression.
    own=([(0,-3),(0,-1),(1,1),(2,2)]if white else [(-2,-2),(-1,-1),(-2,2),(-1,1)])
    opp=([(-3,0),(-2,0),(1,0)]if white else [(-2,0),(-1,0),(1,0)])
    cx,cy=(8,6)if white else (6,7)
    xy=lambda p:(cx+p[0],cy+p[1]);own=list(map(xy,own));opp=list(map(xy,opp))
    sets=[opp,own]if white else[own,opp];n=(17 if white else 14)+2*(trial%3)
    seen=set(sets[0]+sets[1]+[(cx,cy)])
    for i,grp in enumerate(sets):
        target=(n+1-i)//2
        while len(grp)<target:
            x,y=r.randrange(15),r.randrange(15)
            if max(abs(x-cx),abs(y-cy))>=5 and(x,y)not in seen:seen.add((x,y));grp.append((x,y))
        r.shuffle(grp)
    cv=lambda xy:xy[1]*15+xy[0]
    return [cv(sets[i%2][i//2])for i in range(n)],cv((cx,cy))
def allparries(s,d,p):
    a=s|p
    if win(a)or ends(a,d)or ends(d,a):return None
    res=[]
    for q in cells(FULL&~(a|d)):
        if win(d|q)or not (line:=solve(a,d|q,5)):return None
        res.append((ix(q),line))
    return res
def build(arc):
    assert hashlib.sha256(arc.read_bytes()).hexdigest()=='b9506197aa0ecc71c8aeee30ebf91f0acd8b337a0b74613851ce2a1553b94c48'
    originals=[json.loads(l)for l in arc.read_text().splitlines()];slots=[]
    for white,id,seed in ((False,'QB',781251103),(True,'QW',281812747)):
        ok=None;r=random.Random(seed);reject=Counter()
        for trial in range(12):
            ms,p=composed(white,r,trial);s,d=root(ms);low=next(cells(FULL&~(s|d)));why='ok'
            if ends(s,d) or ends(d,s)or solve(s,d,5):why='existing_check'
            elif not solve(d,s|low,5):why='no_refuted_offtarget'
            elif not (q:=allparries(s,d,bit(p))):why='not_proved_quiet'
            else:ok=characterize(ms,p,q);break
            reject[why]+=1
        slots.append([id,ok,dict(reject)])
    for j in (1,2):
        row=originals[j];assert row['status']=='won'; ms=[y*15+x for x,y,_ in row['moves']];ok=None;scan=Counter()
        for n in range(8,min(25,len(ms))):
            prefix=ms[:n];s,d=root(prefix)
            if ends(s,d)or ends(d,s):scan['already_check']+=1;continue
            own=bool(solve(s,d,5))
            if own!=(j==1):scan['wrong_attack_type']+=1;continue
            if not any(solve(d,s|m,5)for m in cells(FULL&~(s|d))):scan['no_positively_lost_alternative']+=1;continue
            evaluated=characterize(prefix);v=evaluated['counts']
            if j==2 and not v.get('U'):scan['all_refuted']+=1;continue
            ok=evaluated;break
        slots.append(['R'+str(j),ok,dict(scan)])
    a=[2+15*7,3+15*7,4+15*7,6+15*7,7+15*7];w=[0,29,52,83,140];ms=[u for p in zip(a,w)for u in p];s,d=root(ms)
    target=5+7*15;assert ends(s,d)==bit(target)and not ends(d,s)
    slots.append(['C',characterize(ms),{}]);return slots
if __name__=='__main__':
    path=Path(sys.argv[1]);target=Path(sys.argv[2]);out=build(path)
    bs=(json.dumps(out,separators=(',',':'))+'\n').encode()
    if target.exists():assert bs==target.read_bytes()
    else:target.write_bytes(bs)
    print(hashlib.sha256(bs).hexdigest(),[(id,(r['counts'],len(r['quiet']))if r else None,rej) for id,r,rej in out])
