"""Independent frozen comparison.
python3 -B grade.py frozen.json labels.json predictions.json trainids.json report.json
predictions keyed by id or array {id,simple,inherited,fitted}; frozen raw predictions required.
trainids = list of D4 SHA-256 board fingerprints using generate.canonical, from complete admitted training file.
"""
import argparse,json,math,hashlib
from itertools import combinations
from collections import defaultdict
from pathlib import Path
from generate import canonical
MEASURES=('simple','inherited','fitted')
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ave(xs):return sum(xs)/len(xs) if xs else None
def metrics(rr):
    fam=defaultdict(list)
    for x in rr:fam[x['group']].append(x)
    out=dict(rows=len(rr),families=len(fam),eligible_mae=len(rr)>=16 and len(fam)>=4,by_family={})
    for f,fr in sorted(fam.items()):
        pairs=[(a,b) for a,b in combinations(fr,2) if a['stm']==b['stm'] and abs(a['p']-b['p'])>=.05]
        row=dict(rows=len(fr),pairs=len(pairs))
        for m in MEASURES:
            wins=ties=0
            for a,b in pairs:
                d=a[m]-b[m]
                if abs(d)<=1e-9:ties+=1
                elif d*(a['p']-b['p'])>0:wins+=1
            row[m]=dict(mae=ave([abs(x['p']-x[m]) for x in fr]),
                        rank_right=wins,rank_tie=ties,rank_wrong=len(pairs)-wins-ties,
                        rank_rate=(wins+.5*ties)/len(pairs) if pairs else None)
        out['by_family'][f]=row
    famrows=list(out['by_family'].values());npairs=sum(f['pairs'] for f in famrows);fampairs=sum(bool(f['pairs']) for f in famrows)
    out.update(pairs=npairs,pair_families=fampairs,eligible_rank=npairs>=20 and fampairs>=4,aggregates={},side_calibration={})
    for m in MEASURES:
        r=t=w=0
        for f in famrows:
            r+=f[m]['rank_right'];t+=f[m]['rank_tie'];w+=f[m]['rank_wrong']
        out['aggregates'][m]=dict(macro_mae=ave([f[m]['mae'] for f in famrows]),micro_mae=ave([abs(x['p']-x[m]) for x in rr]),
                    macro_rank=ave([f[m]['rank_rate'] for f in famrows if f['pairs']]),
                    micro_rank=(r+.5*t)/npairs if npairs else None,rank_right=r,rank_tie=t,rank_wrong=w)
    for side in (1,2):
        sub=[x for x in rr if x['stm']==side]
        out['side_calibration'][side]={'rows':len(sub),**{key:ave([x[key] for x in sub]) for key in ('p',*MEASURES)}}
    return out
def main():
    ap=argparse.ArgumentParser()
    for k in ('boards','labels','predictions','trainids','report'):ap.add_argument(k,type=Path)
    a=ap.parse_args()
    if sha(a.boards)!='956bc0788f40d8ff487defc2e6be0dc35aa6e4376bb1027e31f5a5a3bf58ff68' or sha(a.labels)!='75b70b5327cd772b3e6b06b69e95eedd7a90eba912301361c85a3d2bd16b7c00':raise ValueError('unfrozen inputs')
    rawpred=read(a.predictions)
    if isinstance(rawpred,list):assert len({x['id'] for x in rawpred})==len(rawpred);pred={x['id']:x for x in rawpred}
    else:pred=rawpred
    train=set(read(a.trainids));assert all(isinstance(x,str) and len(x)==64 for x in train)
    cases=read(a.boards);labels={x['id']:x for x in read(a.labels)['data']}
    assert {x['id'] for x in cases}==set(labels)==set(pred) and len(pred)==60
    rr=[];excluded=[];max_prefix={}
    for row in cases:
        id=row['id'];g=row['group'];ms=row['moves']
        for i in range(1,len(ms)+1):
            if canonical(ms[:i]) in train:max_prefix[g]=max(max_prefix.get(g,0),i)
        if row['d4sha'] in train:excluded.append(id);continue
        mm={k:pred[id][k] for k in MEASURES}
        assert all(isinstance(q,(int,float)) and math.isfinite(q) and 0<=q<=1 for q in mm.values())
        lab=labels[id];rr.append(dict(id=id,group=g,ply=len(ms),stm=lab['stm'],p=lab['p'],**mm))
    out=dict(source={k:sha(getattr(a,k)) for k in ('boards','labels','predictions','trainids')},
             distinct_train_d4=len(train),excluded_scored_d4=excluded,max_train_prefix_any_per_family=max_prefix,
             all=metrics(rr),mild=metrics([x for x in rr if .2<=x['p']<=.8]),rows=rr)
    with a.report.open('x') as f:json.dump(out,f,indent=2);f.write('\n')
    for k in ('all','mild'):print(k,out[k]['rows'],out[k]['pairs'],json.dumps(out[k]['aggregates'],sort_keys=True))
if __name__=='__main__':main()
