"""Same neutral preregistered fixtures. Fixed-depth scouts vs full-window + clocked stock."""
import json,os,subprocess,statistics,sys,hashlib
from pathlib import Path
exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);assert os.sched_getaffinity(0)=={4,5,6}
def one(f,ms,t,d,b):
 z=json.loads(subprocess.check_output([str(exe),str(f),str(ms),str(t),str(d),str(b)],timeout=12));assert z['threads_after']==z['threads_before']==1 and z['affinity']==3;return z
rows=[];checks=[]
for f in range(5):
 for d in (3,4,5):
  exact=one(f,3500,1,d,0);rows.append(exact); scouts=[one(f,3500,n,-d,0) for n in (1,2,3)];rows+=scouts
  assert exact['depth']==d and all(x['depth']==d and [x[k] for k in ('score','x','y')]==[exact[k] for k in ('score','x','y')] for x in scouts),(f,d,exact,scouts)
  assert all([x[k] for k in ('nodes','root_scores')]==[scouts[0][k] for k in ('nodes','root_scores')] for x in scouts)
  a=scouts[0]['root_scores'][0];v=scouts[0]['root_scores'];assert len(v)==len(exact['root_scores']) and a==exact['root_scores'][0]
  assert all((p==q if p>a else q<=a) for p,q in zip(v,exact['root_scores'])),(f,d,a,scouts[0],exact)
  checks.append([f,d,exact['root_scores'].count(exact['score']),sum(p==a for p in v),sum(p>a for p in v)])
for f in (5,6):
 for t in (1,2,3):
  x=one(f,200,t,0,0);rows.append(x);assert x['depth']==0 and ((x['x'],x['y']) in ((6,7),(11,7)) if f==5 else (x['x'],x['y'])==(8,12))
choices=[(1,1),(1,0),(2,0),(3,0)]
for f in range(4):
 for ms in (200,600):
  for rep in range(2):
   for t,stock in choices if (f+rep)%2==0 else choices[::-1]:
    x=one(f,ms,t,0,stock);x['repeat']=rep;rows.append(x)
with out.open('x') as fp:json.dump({'binary_sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'affinity':[4,5,6],'fixed_checks':checks,'rows':rows},fp,separators=(',',':'))
for ms in (200,600):
 for t,stock in choices:
  z=[x for x in rows if x.get('repeat') is not None and x['ms']==ms and x['requested']==t and x['stock']==stock]
  print(ms,('stock' if stock else f'T{t}'),[x['depth'] for x in z],sum(x['nodes'] for x in z),max(x['elapsed_us'] for x in z),max(x['proc_hwm_kib'] for x in z))
for depth in (-3,-4,-5):
 print('fixed',depth,[sum(x['elapsed_us'] for x in rows if x['fixed']==depth and x['requested']==t) for t in (1,2,3)])
print('fixed exact comparisons',len(checks),'ties',sum(r[2]>1 for r in checks))
