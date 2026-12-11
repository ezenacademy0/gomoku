"""Independent six-board exact-five gate. No matches; pure Python certificate validation."""
import argparse
import hashlib
import json
from pathlib import Path
from audit_standard_vcf import FULL, direct, encode, from_xy, members, ray_win, shortest, verify, xy
from verify_standard_synthetic import ask, boards

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'analysis/standard_positional_holdout_v1.json'
HASH='50ce491c9b5f05614e3234c1c8e00b8abcf7e20da953e464bf2e2e17f2809a39'


def load():
    raw=DATA.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=HASH: raise ValueError('frozen diagram changed')
    return json.loads(raw)


def label(own,opp,move,goal):
    if move&(own|opp): raise ValueError('occupied selection')
    own |= move
    if ray_win(own,move): return {'label':'proves_win','reason':'terminal_exact_five'}
    if goal=='defense':
        line=shortest(opp,own,2)
        if line:
            verify(opp,own,line)
            return {'label':'proves_opponent_win','opponent_witness':encode(line)}
        return {'label':'evades_short_loss'}
    if goal!='attack': raise ValueError(goal)
    # Quantified, not optimistic: check all opposing moves including a counterwin.
    branches=0
    for reply in members(FULL&~(own|opp)):
        branches+=1
        defender=opp|reply
        if ray_win(defender,reply):
            return {'label':'unknown','defender_counterwin':xy(reply)}
        line=shortest(own,defender,2)
        if not line: return {'label':'unknown','unresolved_reply':xy(reply)}
        verify(own,defender,line)
    return {'label':'proves_win','all_defender_replies':branches} if branches else {'label':'unknown'}


def oracle(data):
    rows=[]
    for f in data['fixtures']:
        own,opp=boards(f)
        anchor=from_xy(f['anchor'])
        partial=label(own,opp,anchor,f['goal'])
        if partial['label']!=f['anchor_expected']: raise ValueError((f['id'],partial))
        row={'id':f['id'],'goal':f['goal'],'anchor':f['anchor'],'anchor_check':partial}
        if f['goal']=='attack':
            if direct(own|anchor,opp): raise ValueError('advertised quiet setup is a four')
        else:
            actual=label(own,opp,from_xy(f['decoy']),f['goal'])
            if actual['label']!=f['decoy_expected']: raise ValueError((f['id'],actual))
            survivors=[]
            for m in members(FULL&~(own|opp)):
                if label(own,opp,m,'defense')['label']!='proves_opponent_win': survivors.append(xy(m))
            row.update({'decoy':f['decoy'],'decoy_check':actual,'bounded_evasions':survivors,
                        'all_legal':(FULL&~(own|opp)).bit_count()})
        rows.append(row)
    return {'fixture_sha256':HASH,'oracle':rows,'note':'evades_short_loss is not game-theoretic safety; unknown is not a loss.'}


def grade(data,selections):
    if set(selections)!={f['id'] for f in data['fixtures']}: raise ValueError('bad move selection IDs')
    rows=[]
    for f in data['fixtures']:
        own,opp=boards(f)
        mv=selections[f['id']]
        rows.append({'id':f['id'],'goal':f['goal'],'selected':mv,
                     **label(own,opp,from_xy(mv),f['goal'])})
    return {'fixture_sha256':HASH,'rows':rows}


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    g=a.add_mutually_exclusive_group()
    g.add_argument('--pbrain',help='isolated 100 ms moves; no games')
    g.add_argument('--moves-json',help='fixed-depth choices as a JSON object mapping fixture ID to [x,y]')
    args=a.parse_args()
    data=load()
    if not args.pbrain and not args.moves_json: out=oracle(data)
    elif args.pbrain:
        out=grade(data,{f['id']:ask(args.pbrain,f,100) for f in data['fixtures']})
        out.update({'engine_sha256':hashlib.sha256(Path(args.pbrain).read_bytes()).hexdigest(),'turn_ms':100})
    else: out=grade(data,json.loads(Path(args.moves_json).read_text()))
    print(json.dumps(out,indent=2))
