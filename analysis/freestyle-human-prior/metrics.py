import numpy as np,collections,json,hashlib,time
from score import D,features,scores
KM=['classical','recent','learned'];H=np.r_[0,np.cumsum(1/np.arange(1,226))]
def eval_rows(rows,model):
 out=[]
 for start in range(0,len(rows),48):
  ch=rows[start:start+48];a=features(ch);b=scores(a,model)
  for j,r in enumerate(ch):
   n=len(r['moves']);p=r['label'][1]*15+r['label'][0];mask=a[j,:,0]>0;assert mask.sum()==225-n and mask[p]
   t={'game':r['game'],'stm':'B'if n%2==0 else'W','phase':'8–15'if n<16 else'16–24'}
   for k in KM:
    s=b[k][j,mask];v=b[k][j,p];lo=int(np.sum(s>v+1e-8));tie=int(np.sum(abs(s-v)<=1e-8));assert tie>=1
    t[k]=np.array([(H[lo+tie]-H[lo])/tie,np.clip(1-lo,0,tie)/tie,np.clip(3-lo,0,tie)/tie])
   out.append(t)
 return out
def tab(rows):
 count=collections.Counter(r['game']for r in rows);games=sorted(count);G=len(games);a={k:np.array([sum(z[k]for z in rows if z['game']==g)/count[g]for g in games])for k in KM}
 t=dict(games=G,rows=len(rows),metrics={k:b.mean(0).tolist()for k,b in a.items()})
 best=max(KM[:2],key=lambda k:t['metrics'][k][0]);diff=a['learned']-a[best];rng=np.random.default_rng(0x77888371);boot=np.array([diff[rng.integers(G,size=G)].mean(0)for j in range(4000)])
 t['stronger_mrr_baseline']=best;t['paired_mu']=diff.mean(0).tolist();t['paired_95']=np.quantile(boot,[.025,.975],axis=0).tolist();return t
if __name__=='__main__':
 rows=json.loads((D/'dev-rows.private.json').read_text());m=json.loads((D/'learned.json').read_text())
 out={}
 for label,rr in [('train',[r for r in rows if r['month']!='10']),('validation',[r for r in rows if r['month']=='10'])]:
  a=eval_rows(rr,m);out[label]=dict(all=tab(a))
  for col,vals in [('stm',['B','W']),('phase',['8–15','16–24'])]:
   for v in vals:out[label][v]=tab([r for r in a if r[col]==v])
  print(label,out[label]['all'],flush=True)
 (D/'dev-metrics.json').write_text(json.dumps(out,indent=1))
