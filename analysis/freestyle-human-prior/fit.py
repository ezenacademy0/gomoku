from pathlib import Path
import collections,json,time,hashlib
import numpy as np
from scipy.optimize import minimize
from score import D,features,scores
rows=json.loads((D/'dev-rows.private.json').read_text())
train=[r for r in rows if r['month']!='10'];X=np.memmap(D/'features.private.f32',dtype=np.float32,mode='w+',shape=(len(train),225,49));mask=np.zeros(X.shape[:2],bool);pos=np.array([15*r['label'][1]+r['label'][0]for r in train]);groups=collections.Counter(r['game']for r in train);gw=np.array([1/len(groups)/groups[r['game']]for r in train],np.float64)
sum1=np.zeros(49);sum2=sum1.copy();n=0
for st in range(0,len(train),32):
 ch=train[st:st+32];a=features(ch);z=a[:,:,3:];ok=a[:,:,0]>0;X[st:st+len(ch)]=z;mask[st:st+len(ch)]=ok;v=z[ok].astype(float);sum1+=v.sum(axis=0);sum2+=(v*v).sum(axis=0);n+=len(v)
sd=np.maximum(np.sqrt(np.maximum(0,sum2/n-(sum1/n)**2)),.15) # mild floor avoids amplifying vanishing features
for st in range(0,len(train),128):X[st:st+128]/=sd.astype('f')
A=X.reshape(-1,49);idx=np.arange(len(train))
def fg(w):
 z=(A@w.astype('f')).astype('d').reshape(mask.shape);z[~mask]=-1e20;shift=np.max(z,axis=1);exp=np.exp(z-shift[:,None]);ds=exp.sum(axis=1);p=exp/ds[:,None]
 loss=(gw@(shift+np.log(ds)-z[idx,pos]))+.5*.015*(w@w)
 p[idx,pos]-=1;p*=gw[:,None];grad=(A.T@p.astype('f').ravel()).astype('d')+.015*w
 return loss,grad
t=time.process_time()
sol=minimize(fg,np.zeros(49),jac=True,method='L-BFGS-B',options={'maxiter':60,'ftol':1e-10,'gtol':1e-5})
model={'raw_coef':(sol.x/sd).tolist(),'features':49,'optimizer_iters':int(sol.nit),'optimizer_success':bool(sol.success),'train_games':len(groups),'train_rows':len(train)}
p=D/'learned.json';assert not p.exists();p.write_text(json.dumps(model,separators=(',',':')))
print('FROZEN',hashlib.sha256(p.read_bytes()).hexdigest(),'iters',sol.nit,'status',sol.message,'CPU',time.process_time()-t,flush=True)
