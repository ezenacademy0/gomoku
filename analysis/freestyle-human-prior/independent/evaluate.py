"""Independent, game-macro, tie-aware scoring. Expects score JSON keyed by model names per row."""
import argparse,hashlib,json,math,random,statistics
from collections import defaultdict
from pathlib import Path
METHODS=('classical','recent','learned')
MET=('MRR','top1','top3')
def expected(v,k):
    if not 0<=k<len(v) or v[k] is None: raise ValueError('invalid signed action')
    s=v[k];h=sum(q is not None and q>s+1e-8 for q in v); t=sum(q is not None and abs(q-s)<=1e-8 for q in v)
    assert t>=1
    return (sum(1/r for r in range(h+1,h+t+1))/t,min(t,max(0,1-h))/t,min(t,max(0,3-h))/t)
def au(rows):
    g=defaultdict(list)
    for group,obs in rows:g[group].append(obs)
    rep={game:{m:[statistics.mean(tab[m][k] for tab in tabs) for k in range(3)] for m in METHODS} for game,tabs in g.items()}
    return rep,{m:dict(zip(MET,(statistics.mean(r[m][k] for r in rep.values()) for k in range(3)))) for m in METHODS}
def evaluate(examples,preds):
    pred={r['id']:r for r in preds}
    assert len(examples)==len(preds)==len(pred) and set(r['id'] for r in examples)==set(pred)
    buckets=defaultdict(list)
    for ex in examples:
        s=pred[ex['id']];assert s.get('game',ex['game'])==ex['game']
        occupied={15*y+x for x,y in ex['moves']};x,y=ex['label'];lab=15*y+x
        assert len(occupied)==len(ex['moves']) and lab not in occupied
        obs={}
        for method in METHODS:
            v=s[method] if method in s else s['scores'][method]
            assert len(v)==225 and all(q is None if p in occupied else isinstance(q,(int,float)) and not isinstance(q,bool) and math.isfinite(q) for p,q in enumerate(v))
            obs[method]=expected(v,lab)
        keys=('all','BW'[len(occupied)%2], '8..15' if len(occupied)<16 else '16..24')
        for z in keys:buckets[z].append((ex['game'],obs))
    out={}
    for group,rows in buckets.items():
        games,stats=au(rows);out[group]={'positions':len(rows),'games':len(games),'macro':stats}
        if group!='all':continue
        out['deltas']={}
        for rival in ('recent','classical'):
            diff=sorted((g,val['learned'][0]-val[rival][0]) for g,val in games.items())
            vals=[p[1] for p in diff];rng=random.Random(20261212)
            boot=sorted(statistics.mean(rng.choices(vals,k=len(vals))) for i in range(2000))
            # Percentile nearest-rank, no rounding before testing.
            out['deltas'][rival]={'MRR':statistics.mean(vals),'top3':stats['learned']['top3']-stats[rival]['top3'],'percentile95_paired_games':[boot[49],boot[1949]],'n_positive_games':sum(x>0 for x in vals),'n_negative_games':sum(x<0 for x in vals)}
        comp=max(('classical','recent'),key=lambda a:stats[a]['MRR'])
        d=out['deltas'][comp]
        out['gate_nov']={'stronger_MRR_baseline':comp, 'min_groups_rows':len(games)>=20 and len(rows)>=100,'MRR_plus_020':d['MRR']>=.020,'top3_no_drop_010':stats['learned']['top3']>=max(stats[b]['top3'] for b in ('classical','recent'))-.010,'paired_low_above_zero':d['percentile95_paired_games'][0]>0}
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('inputs',type=Path);p.add_argument('raw',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    xraw=a.inputs.read_bytes();assert hashlib.sha256(xraw).hexdigest()=='618f3882ed13e41e19722239b996650c2f9ab6e91b93dce04c6837c4e315c5c9'
    results=evaluate(json.loads(xraw),json.loads(a.raw.read_bytes())); results['scores_sha256']=hashlib.sha256(a.raw.read_bytes()).hexdigest();results['inputs_sha256']=hashlib.sha256(xraw).hexdigest()
    a.output.write_text(json.dumps(results,indent=2,sort_keys=True)+'\n');print(a.output.read_text())
