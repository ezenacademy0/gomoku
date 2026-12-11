"""Recompute all 38 legal root W/D/L scores and check the logged per-engine moves, without either engine."""
import functools,hashlib,json
from pathlib import Path
D=Path(__file__).resolve().parent
q=D/'exact-four-inputs.json'; manifest=json.loads(q.read_text()); results=json.loads((D/'exact-four-choices.json').read_text())
assert hashlib.sha256(q.read_bytes()).hexdigest()==results['cases_sha256']
wins=[[]for _ in range(225)]
for y in range(15):
 for x in range(15):
  for dx,dy in [(1,0),(0,1),(1,1),(1,-1)]:
   if not(0<=x+4*dx<15 and 0<=y+4*dy<15):continue
   cells=[15*(y+j*dy)+x+j*dx for j in range(5)];mask=sum(1<<i for i in cells)
   guards=sum(1<<(15*(y+j*dy)+x+j*dx) for j in [-1,5] if 0<=x+j*dx<15 and 0<=y+j*dy<15)
   for i in cells:wins[i].append((mask,guards))
def exact(a,i):return any(a&m==m and not a&g for m,g in wins[i])
for k,z in enumerate(manifest['boards'],1):
 b=w=0
 for j,c in enumerate(''.join(z['board'])):
  if c=='B':b|=1<<j
  if c=='W':w|=1<<j
 e=[15*y+x for x,y in z['empty_xy']];side=z['to_play']
 assert len(e) in (9,10) and len(set(e))==len(e) and b.bit_count()-w.bit_count()==(side==2)
 # A 5+ run, not just an exact five, is absent from either initial diagram.
 # Thus insertion of any alternating history leading here cannot have ended earlier.
 assert not any(t&mask==mask for lst in wins for mask,_ in lst for t in [b,w])
 assert not any(exact(t|1<<j,j) for j in e for t in [b,w])
 @functools.lru_cache(None)
 def value(b,w,c):
  vacant=[j for j in e if not (b|w)>>j&1]
  if not vacant:return 0
  best=-1
  for j in vacant:
   t=(b if c==1 else w)|(1<<j)
   if exact(t,j):return 1
   v=-value(t if c==1 else b,t if c==2 else w,3-c);best=max(best,v)
   if best==1:break
  return best
 v=[-value(b|1<<j if side==1 else b,w|1<<j if side==2 else w,3-side) for j in e]
 assert v==z['wdl']
 rs=[r for r in results['rows'] if r['id']==k];assert len(rs)==4 and len({(r['engine'],r['fixed_depth']) for r in rs})==4
 for r in rs:
  i=z['empty_xy'].index(r['move']);assert r['wdl']==v[i] and r['best']==max(v) and r['exit']==0
 print(k,'all',len(e),'root outcomes verified;',sum(r['wdl']==max(v) for r in rs),'optimal recorded choices of 4')
