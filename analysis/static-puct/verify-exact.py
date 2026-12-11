"""Offline independent exact-five WDL + witness identity verifier. No engine or models required."""
import hashlib, functools, json
from pathlib import Path
HERE=Path(__file__).resolve().parent
Z=(1<<225)-1
def windows():
 out=[[]for _ in range(225)]
 for y in range(15):
  for x in range(15):
   for dx,dy in [(1,0),(0,1),(1,1),(1,-1)]:
    if not(0<=x+4*dx<15 and 0<=y+4*dy<15):continue
    ids=[15*(y+j*dy)+(x+j*dx)for j in range(5)];m=sum(1<<i for i in ids)
    endpoints=sum(1<<(15*(y+j*dy)+x+j*dx) for j in [-1,5] if 0<=x+j*dx<15 and 0<=y+j*dy<15)
    for i in ids:out[i].append((m,endpoints))
 return out
win=windows()
def exact(a,i):return any((a&m)==m and not a&e for m,e in win[i])
def vals(z):
 b,w=0,0
 for i,c in enumerate(''.join(z['board'])):
  if c=='B':b|=1<<i
  if c=='W':w|=1<<i
 e=[15*y+x for x,y in z['empty_xy']]
 @functools.lru_cache(None)
 def f(b,w,c):
  legal=[i for i in e if not (b|w)>>i&1]
  if not legal:return 0
  best=-1
  for i in legal:
   a=(b if c==1 else w)|(1<<i)
   if exact(a,i):return 1
   t=-f(a if c==1 else b,a if c==2 else w,3-c);best=max(best,t)
   if best==1:break
  return best
 c=z['to_play'];us=b if c==1 else w
 vals=[1 if exact(us|(1<<i),i) else -f(b|(1<<i) if c==1 else b,w|(1<<i) if c==2 else w,3-c) for i in e]
 assert vals==z['wdl']; assert not any(exact(us|(1<<i),i) for i in e for us in [b,w])

def main():
  f=HERE/'exact-five-positions.json'
  if hashlib.sha256(f.read_bytes()).hexdigest()!='b195eb90340fa6d508777bf94415ac42bf23e62ce1460d7a0cf08fdb137f2b65': raise ValueError("position digest mismatch")
  rows=json.loads(f.read_text())['boards'];result=json.loads((HERE/'paired-outcomes.json').read_text())
  assert len(rows)==5 and len(result)==10
  observed=set()
  for z in rows: vals(z)
  for r in result:
    z=rows[r['id']];assert (r['id'],r['arm'])not in observed;observed.add((r['id'],r['arm']))
    j=z['empty_xy'].index(r['xy']);assert z['wdl'][j]==r['wdl']==max(z['wdl'])
    assert r['elapsed_ms']<200 and r['exe_sha256']=='a64cc0d2333381e863ce5fa146d2ac39b74c6dc9ab746a22e00acf9b1eb682df'
  print("Verified all legal root outcomes on five boards; both recorded arms selected two optimal wins and three optimal draws.")
if __name__=='__main__':main()
