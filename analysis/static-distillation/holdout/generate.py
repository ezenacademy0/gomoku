"""Independent seeded trajectories. No model, IO data, or teacher.
Run python3 -B generate.py frozen.json (create, or check identical)."""
import hashlib,json,random,sys
from pathlib import Path
SAMPLES=range(8,36,3);N=15
DIR=((1,0),(0,1),(1,1),(1,-1))
def wins(g,i,c):
    x,y=i%15,i//15
    for dx,dy in DIR:
        r=1
        for sign in (1,-1):
            a,b=x+sign*dx,y+sign*dy
            while 0<=a<15 and 0<=b<15 and g[15*b+a]==c:r+=1;a+=sign*dx;b+=sign*dy
        if r==5:return True
    return False
def quiet(g):
    return all(not wins(g,i,c) for i,p in enumerate(g) if not p for c in (1,2))
def canonical(moves):
    out=[]
    for g in range(8):
        a=bytearray(225)
        for i,(x,y) in enumerate(moves):
            if g&4:x,y=y,x
            if g&2:x=14-x
            if g&1:y=14-y
            a[15*y+x]=1+i%2
        out.append(bytes(a))
    return hashlib.sha256(min(out)).hexdigest()
def new(f):
    seed=182603461+f*137;rng=random.Random(seed);g=[0]*225;hist=[];rows=[]
    for ply in range(1,36):
        c=1+(ply-1)%2;rank=[]
        for i,cell in enumerate(g):
            if cell:continue
            x,y=i%15,i//15
            def dist(a,b):return max(abs(x-a),abs(y-b))
            def near(us,d):return sum(dist(a,b)<=d for k,(a,b) in enumerate(hist) if k%2==us-1)
            a=near(c,1);b=near(3-c,1);u=near(c,2);v=near(3-c,2);ctr=dist(7,7)
            jitter=rng.randrange(36)
            if f==0:q=-5*ctr+6*a+5*b+min(4,u+v)
            elif f==1:q=-6*min(dist(4,9),dist(10,5))+3*a+2*b+max(-6,-abs(u+v-3))
            elif f==2:q=-8*ctr+4*min(4,u)+3*min(5,v)
            elif f==3:q=-5*min(dist(3,4),dist(11,9))+2*a+6*b+min(6,u+v)
            elif f==4:q=-4*ctr+9*b+min(5,v)+2*a
            else:q=-4*abs((x-y)//2)-3*ctr+4*min(3,u)+3*min(2,b)
            rank.append((q+jitter,i))
        for _,i in sorted(rank,reverse=True):
            if wins(g,i,c):continue
            g[i]=c
            if quiet(g):break
            g[i]=0
        else:break
        hist.append([i%15,i//15])
        if ply in SAMPLES:
            assert len({tuple(p) for p in hist})==ply
            rows.append(dict(id='F%d-p%02d'%(f,ply),group='DT-HO-v1-F%d'%f,moves=hist[:],d4sha=canonical(hist)))
    assert len(rows)==len(SAMPLES)
    return rows
def main():
    z=sum([new(f) for f in range(6)],[])
    assert len({r['d4sha'] for r in z})==len(z)==60
    b=(json.dumps(z,sort_keys=True,separators=(',',':'))+'\n').encode()
    path=Path(sys.argv[1])
    if path.exists():assert path.read_bytes()==b
    else:path.write_bytes(b)
    print('trajectories=6 rows=60',hashlib.sha256(b).hexdigest())
if __name__=='__main__':main()
