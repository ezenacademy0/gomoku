"""Independent geometric validation: invoke from repo root, pass compiled prototype path (the approved immutable benchmark is loaded locally)."""
import hashlib,json,sys,subprocess
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tools'))
import audit_standard_vcf as v
def diagram(id,own,op,m,c=1): return dict(id=id,own=own,op=op,m=m,c=c)
D=[(0,0),(1,2),(2,0),(0,3)]
A=[(6,6),(7,6),(8,7),(8,8)]
rot=lambda p:(14-p[1],p[0])
fixtures=[diagram('cross',D,A,(0,13)),diagram('rotated',list(map(rot,D)),list(map(rot,A)),rot((0,13))),
          diagram('preempt',D,A,(8,6)),diagram('counterwin',[(0,0),(1,0),(2,0),(0,3)],A,(3,0)),
          diagram('overline_guards',D+[(2,3),(3,1)],A+[(3,6),(11,6)],(0,13))]
groups=[]
from audit_fresh_quiet import canonical
for g in canonical():
 c=g['candidate_color'];history=[]
 for i,(x,y,t) in enumerate(g['moves']):
  if 1+i%2==c:
   aa=[(u,w) for j,(u,w) in enumerate(history) if 1+j%2!=c];dd=[pt for j,pt in enumerate(history) if 1+j%2==c]
   groups.append(diagram('G%dP%d'%(g['id'],i+1),dd,aa,(x,y),c))
  history.append((x,y))
def run(fixtures,ms):
 lines=[];rows=[]
 for f in fixtures:
  c=f['c'];stones=[(c,x,y) for x,y in f['own']]+[(3-c,x,y) for x,y in f['op']]
  lines.append(' '.join(map(str,(ms,c,*f['m'],len(stones)))))
  lines.extend(' '.join(map(str,s)) for s in stones)
 out=subprocess.run([sys.argv[1]],input='\n'.join(lines)+'\n',text=True,capture_output=True,check=True,timeout=60)
 it=iter(out.stdout.splitlines())
 for f in fixtures:
  a=sum(v.from_xy(pt) for pt in f['op']);d=sum(v.from_xy(pt) for pt in f['own'])|v.from_xy(f['m'])
  if a&d:raise ValueError('duplicate')
  ok,us,q,n=map(int,next(it).split());row=dict(id=f['id'],budget_ms=ms,elapsed_us=us,proved=bool(ok));rows.append(row)
  if not ok:
   if n or q!=-1: raise ValueError('partial witness')
   continue
  mappt=lambda k:v.from_xy((k%20,k//20))
  q=mappt(q)
  if (a|d)&q or v.ray_win(a|q,q) or v.ray_wins(a|q,d) or v.ray_wins(d,a|q):raise ValueError('not quiet')
  a|=q;legal=set(v.members(v.FULL&~(a|d)));covered=set();bundle=[]
  for _ in range(n):
   k,*seq=map(int,next(it).split()); m=mappt(k); aa,dd=a,d|m
   if v.ray_win(dd,m) or m not in legal or m in covered:raise ValueError('immediate counter-win or invalid/duplicate defender reply')
   covered.add(m);full=[]
   for choice in [*seq,-1]:
    wins=v.ray_wins(aa,dd)
    if wins:
     full.append((next(v.members(wins)),(0,)));break
    if choice<0:raise ValueError('incomplete certificate')
    r=mappt(choice)
    if (aa|dd)&r:raise ValueError('occupied certificate move')
    aa|=r;targets=tuple(v.members(v.ray_wins(aa,dd)));full.append((r,targets))
    if len(targets)>=2:break
    if len(targets)!=1:raise ValueError('nonforcing')
    dd|=targets[0]
   v.verify(a,d|m,full)
   if len(full)+(full[-1][1]!=(0,))>7:raise ValueError('overlong witness')
   bundle.append([v.xy(m),v.encode(full)])
  if covered!=legal or not covered:raise ValueError('coverage mismatch')
  row.update(setup=v.xy(q),covered=n,coverage_sha=hashlib.sha256(json.dumps(bundle,sort_keys=True,separators=(',',':')).encode()).hexdigest())
 if list(it):raise ValueError('unexpected output')
 return rows
syn=[r for ms in (100,200,500) for r in run(fixtures,ms)]
for r in syn:
 if (r['id'] in ('cross','rotated')) != r['proved']: raise ValueError(f'predeclared control disagreement: {r}')
hist=run(groups,100)
print(json.dumps(dict(tests=syn,historical=hist,scope='Proof positive only. Proposals limited to 12 intersections on two axes. Under 7 attacker-turn (6 setup) horizon. Ordinary checking moves and direct VCF are out of scope; no nested quiet proof.'),indent=2))
