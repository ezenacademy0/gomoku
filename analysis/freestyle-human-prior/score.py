"""Frozen scores over every legal move, in 15*y+x order; no ending metadata used."""
from pathlib import Path
import numpy as np, subprocess,sys,json
D=Path(__file__).resolve().parent
def features(rows):
 msg=''.join(str(len(r['moves']))+' '+' '.join(str(15*y+x)for x,y in r['moves'])+'\n'for r in rows)
 r=subprocess.run([D/'human-features'],input=msg.encode(),capture_output=True,check=True)
 return np.frombuffer(r.stdout,np.float32).reshape(len(rows),225,52)
def scores(a,m):
 # Intersections indexed row-major; use float64 at deployment to preserve tied scores.
 return {'classical':a[:,:,1].astype(float),'recent':a[:,:,2].astype(float),'learned':a[:,:,3:].astype(np.float64)@np.asarray(m['raw_coef'])}
def ranking(rows):
 m=json.loads((D/'learned.json').read_text());out=[]
 for start in range(0,len(rows),48):
  chunk=rows[start:start+48];a=features(chunk);v=scores(a,m)
  for j,r in enumerate(chunk):
   mask=a[j,:,0]>0;item={'id':r['id'],'game':r['game']}
   for k,t in v.items():item[k]=[float(z)if ok else None for z,ok in zip(t[j],mask)]
   out.append(item)
 return out
if __name__=='__main__':
 rows=json.loads(Path(sys.argv[1]).read_text());out=ranking(rows)
 if len(sys.argv)>2:Path(sys.argv[2]).write_text(json.dumps(out,separators=(',',':'),allow_nan=False))
 else:print(json.dumps(out,separators=(',',':'),allow_nan=False))
