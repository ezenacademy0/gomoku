import json,sys
from pathlib import Path
base=Path(sys.argv[1])
cases=json.loads((base/'cases.json').read_text())['cases']
rows=json.loads((base/'root.json').read_text())['synthetic']
def idx(p):return p[0]+p[1]*15
for row in rows:
 r=row['positive']['cert2']
 if 'proof'not in r or r['independent_bound_covers_claim']:continue
 i=row['id']; case=cases[i]; h=case['history']
 occupied=set(map(tuple,h))|{tuple(r['move'])}
 us=set(map(tuple,h[len(h)%2::2]))
 setups=[]
 for y in range(15):
  for x in range(15):
   if (x,y) in occupied:continue
   for u,v in [(0,1),(1,0),(-1,0),(0,-1)]:
    for t in [-1,1]:
     p=lambda a,b:(x+a*u-b*v*t,y+a*v+b*u*t)
     if {p(2,0),p(4,0),p(3,-1),p(3,2),p(0,-1),p(0,1)}<=us: setups.append((x,y))
 setups=list(dict.fromkeys(setups+[tuple(case['target'])]))
 print(i,len(h),r['proof']['plies_at_most'],idx(r['move']),len(setups),*map(idx,setups),*map(idx,h))
