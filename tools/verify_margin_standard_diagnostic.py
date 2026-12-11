"""Replay a separately anchored Standard pair. The older 2500/2500 ledger is immutable."""
import base64
from collections import Counter
from pathlib import Path
import json
from verify_deep_standard_diagnostic import CANDIDATE, STOCK, pinned, need
FOLDER='standard-deep-08b0e60f-margin-3000-2300'
PROFILE='standard-deep-margin3000-nominal2300-shared3'
NOM,HARD=2300,3000
OPEN=((7,7),(8,8),(6,8),(8,6),(9,9),(5,7))
CODE={'buffered_wire_v3.py','margin_standard_pair_v3.py','deep_standard_match_v2.py','formal_setup_gate_v2.py',
      'formal_setup_observer_v2.py','formal_standard_plan.py','formal_standard_series.py','match.py','rapfi_wire_sync.py'}
def rows(path):return [json.loads(x) for x in path.read_bytes().splitlines()]

def read_coordinate(w):
    """Second parser: a coordinate is received when its LF is actually read, not when emitted."""
    lo=w['start_ns'];hi=w['finish_ns'];last=lo;tail=bytearray();total=0;found=[]
    need(type(lo)is int and type(hi)is int and lo<=hi and len(w['rx'])<=8192,'invalid bounded wire window')
    for epoch,src in w['rx']:
        need(type(epoch)is int and last<=epoch<=hi and isinstance(src,str) and len(src)<=10924,'invalid raw chunk')
        chunk=base64.b64decode(src,validate=True);total+=len(chunk);last=epoch
        need(len(chunk)<=8192 and total<=2<<20,'raw byte cap')
        # Iterate by pieces, not byte-by-byte. The timestamp belongs to the LF chunk.
        parts=chunk.split(b'\n');tail.extend(parts[0])
        for part in parts[1:]:
            v=bytes(tail).strip()
            if len(v)<=5 and b',' in v and all(side.isdigit() for side in v.split(b',')):
                found.append((epoch,v.decode('ascii')))
            tail=bytearray(part)
    need(w['raw_bytes']==total,'wire byte count')
    if w['terminal']=='fault':return None
    need(w['terminal']=='ok' and not tail and hi-lo<=HARD*1_000_000,'incomplete or late wire success')
    need(found==[(w['coordinate_read_ns'],w['coordinate'])],'coordinate not at its single host-read newline')
    t,coord=found[0]
    need(lo<=w['pre']['marker_read_ns']<=t<=w['post']['marker_read_ns']<=hi,'coordinate outside readiness window')
    return tuple(map(int,coord.split(',')))

def setup_stop(z):
    faults=[(q['side'],q['step']) for q in z if q['t']=='setup_step' and q['step'].get('wire',{}).get('terminal')=='fault']
    need(len(faults)<=1,'multiple setup faults')
    if not faults:return None
    side,step=faults[0];w=step['wire'];tx=w['tx'];lo=w['start_ns'];hi=w['finish_ns']
    need(side in ('candidate','rapfi') and w['phase']=='setup' and len(tx)==1 and tx[0]['command']==step['cmd'] and
         type(lo)is int and type(hi)is int and lo<=tx[0]['start']<=hi and
         (tx[0]['finish'] is None or tx[0]['start']<=tx[0]['finish']<=hi),'invalid setup fault chronology')
    read_coordinate(w)  # check bounded raw byte counts and timestamps, but never treat setup output as competitive
    return dict(actor=side,phase=step['phase'],command=step['cmd'],received_bytes=w['raw_bytes'],wall_ns=hi-lo)
def read_game(z,g,slot):
    board={pt:1+i%2 for i,pt in enumerate(OPEN)};competitive=0;winner=None;turn=None;pending=None;peak=0;failed=None;clocks=[]
    n=slot['n'];color=slot['color'];need(g['n']==n and g['candidate_color']==color,'wrong fixture/color')
    intents=0
    for row in z:
        t=row['t']
        if t=='intent':
            ply=len(board)+1;c=1+(ply-1)%2;role='candidate' if c==color else 'rapfi'
            need(winner is None and turn is None and (row['ply'],row['role'],row['nominal_ms'],row['hard_ms'])==(ply,role,NOM,HARD),'wrong intent or clock')
            turn=(ply,c,role);intents+=1
        elif t=='window':
            need(turn and (row['ply'],row['role'])==(turn[0],turn[2]) and pending is None,'orphan window')
            w=row['wire'];coord=read_coordinate(w);d=w['finish_ns']-w['start_ns']
            if coord is None:failed=d
            else:peak=max(peak,d)
            pending=(coord,d)
            clocks.append(dict(ply=turn[0],role=turn[2],wall_ns=d,decision=w['coordinate'],terminal=w['terminal']))
        elif t=='admit':
            need(turn and pending and pending[0] is not None and tuple(row['xy'])==pending[0] and (row['ply'],row['color'])==turn[:2],'not a verified coordinate')
            x,y=pending[0];c=turn[1];need(0<=x<15 and 0<=y<15 and (x,y) not in board,'illegal move')
            board[x,y]=c;competitive+=1;turn=pending=None
            for dx,dy in [(1,0),(0,1),(1,1),(1,-1)]:
                count=1
                for s in (-1,1):
                    a,b=x+dx*s,y+dy*s
                    while board.get((a,b))==c:count+=1;a+=dx*s;b+=dy*s
                if count==5:winner=c
    outcome=('win' if color==winner else 'loss') if winner else 'draw' if len(board)==225 else None
    verdict=g['result'];reason=g['reason']
    need(g['competitive_plies']==competitive and g['winner']==winner and g['peak_turn_ns']==peak and g['failed_turn_ns']==failed and
         g['windows']==clocks and g['unadmitted_ply']==(turn[0] if turn else None),'wire/board aggregates mismatch')
    need(z[-1]==dict(t='finished',result=verdict,reason=reason) and
         (bool(reason) if verdict=='unknown' else reason is None and verdict==outcome and turn is None),'unsupported score')
    # A planned opening is not a played position when neither engine ever received a competitive request.
    setup_only=intents==0
    if setup_only:need(verdict=='unknown' and not clocks and not competitive and winner is None,'score or turn on setup-only attempt')
    return dict(fixture=n,id=slot['fixture_id'],competitive_plies=competitive,base_plies=0 if setup_only else len(OPEN),
                competitive_intents=intents,competitive_windows=len(clocks),setup_only=setup_only,
                setup_fault=setup_stop(z) if setup_only else None,peak_turn_ns=peak if any(x['terminal']=='ok' for x in clocks) else None,
                failed_turn_ns=failed,unadmitted_ply=turn[0] if turn else None,unadmitted_side=turn[2] if turn else None)

def validate(m):
    k=m['contract']
    need((k['purpose'],k['profile'],k['nominal_ms'],k['hard_ms'],k['rule'],k['size'],k['candidate'],k['rapfi'])==
         ('fresh-diagnostic-only-v3',PROFILE,NOM,HARD,'standard',15,CANDIDATE,STOCK),'foreign margin profile')
    need(tuple(map(tuple,k['opening']))==OPEN and k['candidate_colors']==[1,2] and k['resources']['cpus']==[4,5,6] and
         k['may_formally_qualify'] is False and k['may_resume'] is False and k['maximum_games']==2 and set(k['code'])==CODE,'fixture/resource mismatch')
def shape(e,m,r,sid,seal,sources,ledger,entry):
    validate(m);fs=m['fixtures'];gs=r['games'];need((r['scope'],r['profile'],r['nominal_ms'],r['hard_ms'],r['qualification'],r['hardware_max'],r['may_resume'],r['open_attempt'],r['external_final_receipt_checked'])==
        (sid,PROFILE,NOM,HARD,False,False,False,None,True),'unsealed or qualifying margin scope')
    need(len(fs)==2 and 1<=len(gs)<=2 and r['unstarted']==list(range(len(gs)+1,3)),'invalid slot count')
    attempts=[];details=[];bad=False
    for i,f in enumerate(fs,1):
        need(f['n']==f['color']==i and tuple(map(tuple,f['opening']))==OPEN,'foreign fixture')
        if i>len(gs):
            details.append(dict(fixture=i,id=f['fixture_id'],competitive_plies=0,base_plies=0,unadmitted_ply=None))
            attempts.append(entry(i,i,0,'unstarted','not started; no competitive decisions'));continue
        g=gs[i-1];need(not bad,'match after terminal quarantine');z=rows(e/f'game-{i:02}.jsonl')
        need(z[0]==dict(t='started',scope=sid,slot=f),'foreign journal')
        d=read_game(z,g,f);details.append(d);bad=g['result']=='unknown'
        attempts.append(entry(i,i,d['base_plies']+d['competitive_plies'],'unscored' if bad else g['result'],g['reason']))
    need((bad and r['state']=='QUARANTINED_NO_RETRY') or (not bad and len(gs)==2 and r['state']=='PAIRED_DIAGNOSTIC_FINISHED'),'invalid final status')
    c=Counter(a['result'] for a in attempts)
    need((r['wins'],r['draws'],r['losses'],r['scored'])==(c['win'],c['draw'],c['loss'],sum(c[t] for t in ('win','draw','loss'))),'fabricated aggregate')
    rec=ledger(PROFILE,'standard',CANDIDATE,NOM,HARD,3,attempts,sources,sid)
    need(not rec['complete_20s_qualifier'],'short profile cannot qualify')
    rec.update(technical_state=r['state'],externally_verified_receipt_sha256=seal,opening=list(map(list,OPEN)),
               fixture_details=details,hardware_maximum_verified=False,
               resource_note='Same 3-CPU affinity and 2300ms engine clocks. Hard 3000ms includes both readiness fences; not a hardware maximum.')
    return rec

def verify(base,name,reg,ledger,entry):
    need(name==FOLDER and set(reg)=={'scope','pre','seal'},'unregistered margin profile')
    e=base/name/'evidence';sid=reg['scope'];seal=reg['seal']
    for f,h in [('manifest.json',sid),('pre.receipt.json',reg['pre']),('series.receipt.json',seal)]:pinned(e/f,h)
    m=json.loads((e/'manifest.json').read_bytes());validate(m)
    for f,h in m['contract']['code'].items():pinned(Path(__file__).with_name(f),h)
    import margin_standard_pair_v3 as v3
    r=v3.audit(e,sid,seal)
    sources=[name+'/evidence/'+p.name for p in sorted(e.iterdir())]
    captures=e.parent/'streams'
    need(captures.is_dir() and not captures.is_symlink(),'missing stderr capture directory')
    expected={}
    for p in sorted(e.glob('*.jsonl')):
        for q in rows(p):
            if q['t']=='closed':
                side=q['side'];need(side in ('rapfi','candidate'),'foreign stderr capture')
                fn=p.stem+'-'+side+'.stderr';need(fn not in expected,'duplicate stderr capture');expected[fn]=q['stderr_sha256']
    need(captures.is_dir() and not captures.is_symlink() and {p.name for p in captures.iterdir()}==set(expected),'stderr inventory mismatch')
    for f,h in sorted(expected.items()):
        pinned(captures/f,h);sources.append(name+'/streams/'+f)
    return shape(e,m,r,sid,seal,sources,ledger,entry)
