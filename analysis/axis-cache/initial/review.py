"""Offline summary of all frozen timings and semantic identities. No engines."""
import json,statistics as st
from pathlib import Path
r=json.loads((Path(__file__).parent/'result.json').read_text())
assert r['structures']['stock']==r['structures']['variant']
def total(rows,col,rule=None):return sum(x[col] for x in rows if rule is None or x['r']==rule)
for i,p in enumerate(r['panels']):
 print('Panel',i+1)
 for trial in p['fixed']:
    for a,b in zip(trial['stock'],trial['variant']):
        assert all(a[k]==b[k] for k in ('r','j','m','n','d','s','sig'))
 for rule in (None,0,1,2,3):
    u=[total(v['stock'],'cpu',rule) for v in p['fixed']]
    w=[total(v['variant'],'cpu',rule) for v in p['fixed']]
    print('rule',rule,'CPU pooled ratio',round(sum(u)/sum(w),4),'paired median',round(st.median(x/y for x,y in zip(u,w)),4))
 assert [x['sig'] for x in p['kernel']['stock']]==[x['sig'] for x in p['kernel']['variant']]
 print('kernel CPU ratio',round(total(p['kernel']['stock'],'cpu')/total(p['kernel']['variant'],'cpu'),4))
 q=[(a,b) for a,b in zip(p['wall']['stock'],p['wall']['variant']) if 0<a['d']<10 and 0<b['d']<10]
 print('timed non-guard/non-ceiling NPS ratio',len(q),round(sum(b['n'] for a,b in q)/sum(b['cpu'] for a,b in q)*sum(a['cpu'] for a,b in q)/sum(a['n'] for a,b in q),4))
 print('fixed nodes/sample',total(p['fixed'][0]['stock'],'n'))
for k in ('stock','variant'):
 z=[w[k] for w in r['wire']];print(k,'wire hard misses',sum(x['status']!='on-time' for x in z),'max ms',max(x['ns'] for x in z if x['status']=='on-time')/1e6)
