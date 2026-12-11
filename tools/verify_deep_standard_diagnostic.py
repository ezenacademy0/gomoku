"""Only an explicitly registered, externally sealed short Standard pair can enter the scorecard."""
from collections import Counter
import hashlib,json,re
from pathlib import Path
CP=(4,5,6); MS=2500; NS=1_000_000
PROFILE='standard-deep-2500ms-pair-shared3'
FOLDER='standard-deep-08b0e60f-2500ms'
CANDIDATE='08b0e60ff6d64ad0563c8591865109be678831afdd5c4c0c103636704e4c0259'
STOCK='b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801'
OPEN=[[7,7],[8,7],[7,9],[9,8]]
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def jsonfile(p):return json.loads(p.read_bytes())
def pinned(p,expect):
    need(re.fullmatch(r'[a-f0-9]{64}',expect or '') and p.is_file() and not p.is_symlink() and sha(p)==expect,
         'missing or changed deep diagnostic '+p.name)
def reboard(rows,color):
    """Only admitted competitive moves count. Never count generic setup/warm boards."""
    board={tuple(pt):1+i%2 for i,pt in enumerate(OPEN)};won=None;peak=0;cnt=0
    for row in rows:
        if row.get('t')!='admit':continue
        x,y=row['xy'];ply=len(board)+1;c=1+(ply-1)%2
        need(won is None and all(type(n) is int and 0<=n<15 for n in (x,y)) and (x,y) not in board and row['color']==c and row['ply']==ply,'wrong diagnostic ply/color/coordinate')
        ns=row['ns'];need(type(ns)is int and 0<ns<=MS*NS,'overtime diagnostic admission')
        board[x,y]=c;peak=max(peak,ns);cnt+=1
        for dx,dy in [(1,0),(0,1),(1,1),(1,-1)]:
            length=1
            for sgn in (1,-1):
                a,b=x+dx*sgn,y+dy*sgn
                while board.get((a,b))==c:length+=1;a+=dx*sgn;b+=dy*sgn
            if length==5:won=c
    terminal=('win' if won==color else 'loss') if won else 'draw' if len(board)==225 else None
    return dict(winner=won,terminal=terminal,board_plies=len(board),competitive_plies=cnt,peak_turn_ns=peak)
def raw_streams(e):
    # Do not scrape a coordinate from process output: only admitted moves belong to the board.
    # The independently sealed journals cover raw bytes through their final closed records.
    folder=e.parent/'streams';expected={}
    for log in [e/'pre.jsonl',*sorted(e.glob('game-*.jsonl'))]:
        for q in map(json.loads,log.read_bytes().splitlines()):
            if q['t']!='closed':continue
            side=q['side'];need(side in ('candidate','rapfi'),'unexpected process capture')
            for kind in ('stdout','stderr'):
                key=f'{log.stem}-{side}.{kind}'
                need(key not in expected,'duplicate process capture');expected[key]=q[kind]
    need(not folder.is_symlink() and folder.is_dir() and {p.name for p in folder.iterdir()}==set(expected),'raw stream inventory mismatch')
    for name,digest in expected.items():pinned(folder/name,digest)
    return sorted(expected)
def validate_manifest(m):
    k=m['contract'];fs=m['fixtures'];resources=k['resources']
    need((k['profile'],k['purpose'],k['nominal_ms'],k['hard_ms'],k['board'],k['candidate'],k['rapfi'],k['release'],k['fixtures'],k['minimum_wins'],k['local_20s_target_eligible'])==
         (PROFILE,'fresh-match-scope-only-v2',MS,MS,'ordinary-standard-exact-five-15',CANDIDATE,STOCK,'official-250615',2,None,False),'unexpected deep diagnostic contract')
    need(k['highest_hardware_certified'] is False and k['resampling'] is False and k['imported_scores']==0 and tuple(resources['cpus'])==CP,'resource policy/score import drift')
    need(len(fs)==2 and all(f['n']==i and f['color']==i and f['opening']==OPEN and re.fullmatch('[0-9a-f]{64}',f['fixture_id']) for i,f in enumerate(fs,1))
         and fs[0]['fixture_id']!=fs[1]['fixture_id'],'not the registered two-slot reversal')
def shape(e,m,report,stage,sources,ledger,entry,seal):
    """Presentation from the audited engine-independent report, plus an independent exact-five check."""
    validate_manifest(m);sid=sha(e/'manifest.json')
    need((report['scope'],report['profile'],report['nominal_ms'],report['formal_observation'],report['local_hardware_max_verified'],report['may_resume'])==
         (sid,PROFILE,MS,False,False,False),'foreign, formal or resumable short result')
    games=[];meta=[];fs=m['fixtures'];n=0;bad=False
    if stage=='preflight-stop':
        need(report['state']=='QUARANTINED_NO_RETRY' and 'games' not in report and not (e/'games.started.json').exists() and not list(e.glob('game-*.jsonl')),'setup was scored')
    else:
        need(stage=='series' and report['local_20s_target_observed'] is False and report['externally_sealed'] is True and report['open_attempt'] is None and report['state'] in ('DIAGNOSTIC_FINISHED','QUARANTINED_NO_RETRY'),'unsealed or unrecognized series')
        for n,g in enumerate(report['games'],1):
            need(not bad and n<=2 and g['n']==n and g['candidate_color']==fs[n-1]['color'],'wrong or post-stop slot')
            z=list(map(json.loads,(e/f'game-{n:02}.jsonl').read_bytes().splitlines()))
            need(z[0]==dict(t='start',scope=sid,slot=fs[n-1]) and z[-1]['t']=='end' and z[-1]['result']==g['result'],'raw fixture/report mismatch')
            v=reboard(z,n)
            need(all(v[k]==g[k] for k in ('winner','board_plies','competitive_plies','peak_turn_ns')),'reported board or clock mismatch')
            out=g['result'];bad=out=='technical_or_unknown'
            if bad:need(isinstance(g['reason'],str) and g['reason'] and z[-1].get('reason')==g['reason'],'missing technical reason')
            else:need(out==v['terminal'] and g['reason'] is None,'nonterminal or wrong geometric score')
            games.append(entry(n,n,v['board_plies'],'unscored' if bad else out,g['reason'] if bad else None))
            meta.append(dict(fixture=n,id=fs[n-1]['fixture_id'],competitive_plies=v['competitive_plies'],base_plies=4,peak_turn_ns=v['peak_turn_ns'],failed_turn_ns=g.get('failed_turn_ns'),unadmitted_ply=g['unadmitted_ply'],unadmitted_side=(None if g['unadmitted_ply'] is None else 'candidate' if 1+(g['unadmitted_ply']-1)%2==g['candidate_color'] else 'rapfi')))
        need(n>0 and report['unstarted']==list(range(n+1,3)) and (bool(bad)==(report['state']=='QUARANTINED_NO_RETRY')) and (bad or n==2),'missing or fictitious slots')
        counts=Counter(q['result'] for q in games)
        need((report['wins'],report['draws'],report['losses'],report['scored'])==(counts['win'],counts['draw'],counts['loss'],n-int(bad)),'unverifiable aggregate')
    for i in range(n+1,3):
        games.append(entry(i,i,0,'unstarted','not started; no competitive decisions'))
        meta.append(dict(fixture=i,id=fs[i-1]['fixture_id'],competitive_plies=0,base_plies=0,peak_turn_ns=None,unadmitted_ply=None))
    rec=ledger(PROFILE,'standard',CANDIDATE,MS,MS,3,games,sources,sid)
    need(not rec['complete_20s_qualifier'],'short profile became a qualifier')
    rec.update(technical_state=report['state'],externally_verified_receipt_sha256=seal,receipt_phase=stage,opening=OPEN,
               fixture_details=meta,hardware_maximum_verified=False,resource_note='Both requested 3 search threads in the same three-CPU affinity; not the local hardware maximum.')
    return rec
def verify(base,name,reg,ledger,entry):
    """Registration values are repository-reviewed anchors, never obtained from a receipt at runtime."""
    need(name==FOLDER and set(reg)=={'scope','pre','seal','phase','driver'},'unrecognized deep diagnostic registration')
    e=base/name/'evidence';stage=reg['phase'];p='series.receipt.json' if stage=='series' else 'pre.receipt.json'
    need(stage in ('series','preflight-stop'),'invalid registered phase')
    pinned(e/'manifest.json',reg['scope']);pinned(e/'pre.receipt.json',reg['pre']);pinned(e/p,reg['seal'])
    pinned(Path(__file__).with_name('deep_standard_match_v2.py'),reg['driver'])
    m=jsonfile(e/'manifest.json');validate_manifest(m);need(m['contract']['match_logic']==reg['driver'],'driver identity not in source manifest')
    # Import only once the independent anchors agree. Only audit() is called.
    import deep_standard_match_v2 as driver
    report=driver.audit(e,reg['scope'],reg['seal'] if stage=='series' else None)
    sources=[name+'/evidence/'+f for f in ['manifest.json','pre.receipt.json',*(['series.receipt.json'] if stage=='series' else []),*[p.name for p in sorted(e.glob('game-*.jsonl'))]]]
    sources.extend(name+'/streams/'+f for f in raw_streams(e))
    return shape(e,m,report,stage,sources,ledger,entry,reg['seal'])
