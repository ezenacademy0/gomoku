#!/usr/bin/env python3
"""One new non-qualifying ordinary-Standard pair. 3000ms wall vs equal 2300ms engine clocks. No score import/resume."""
import argparse,base64,contextlib,hashlib,json,os,re,secrets,signal,subprocess,sys,time
from pathlib import Path
sys.dont_write_bytecode=True
import buffered_wire_v3 as b
import deep_standard_match_v2 as prior
from deep_standard_match_v2 import gate,old,C,R,need
NAME='standard-deep-margin3000-nominal2300-shared3'
OPEN=((7,7),(8,8),(6,8),(8,6),(9,9),(5,7));HARD=3000;NOM=2300
def contract():
    t=Path(__file__).resolve().parent
    return dict(purpose='fresh-diagnostic-only-v3',profile=NAME,nominal_ms=NOM,hard_ms=HARD,rule='standard',size=15,opening=list(map(list,OPEN)),candidate_colors=[1,2],
      assets=old.ASSETS,candidate=old.CAND,rapfi=old.OPP,archive=old.formal.STABLE['archive'],source=old.formal.STABLE['commit'],
      resources=old.resources(gate.CP,gate.AS,gate.M),basis='shared 3 CPU, candidate requested deep/profile16, stable strength100 no ponder, no hardware maximum claim',
      code={**gate.contract()['code'],**{n:old.sha(t/n) for n in ('deep_standard_match_v2.py','buffered_wire_v3.py','margin_standard_pair_v3.py')}},
      competitive_repetitions=2,max_rx_bytes=b.MAX_BYTES,maximum_games=2,may_resume=False,may_formally_qualify=False)
def slots(nonce):
    need(re.fullmatch('[a-f0-9]{64}',nonce),'nonce');return [dict(n=c,color=c,opening=list(map(list,OPEN)),fixture_id=old.formal.key([NAME,nonce,OPEN,c])) for c in (1,2)]
def stage(s,ca,d,arc):
    k=contract();need(old.sha(arc)==k['archive'] and old.sha(ca)==old.CAND,'foreign inputs')
    h=old.host();old.hostcheck(h,k['resources']);s.mkdir(mode=0o700);e=s/'evidence';e.mkdir()
    for x in gate.ROLES:(s/x).mkdir()
    (s/'streams').mkdir();old.freeze(ca,s/C/'engine',old.CAND,0o500)
    for n,v in {old.EXE:old.OPP,**old.ASSETS}.items():old.freeze(d/n,s/R/n,v,0o500 if n==old.EXE else 0o400)
    nonce=secrets.token_hex(32);old.once(e/'manifest.json',dict(contract=k,nonce=nonce,fixtures=slots(nonce),host=h,created=old.utc()));return old.sha(e/'manifest.json')
def manifest(e,sid):
    p=e/'manifest.json';need(p.is_file() and not p.is_symlink() and old.sha(p)==sid,'foreign scope')
    m=old.obj(p);need(m['contract']==contract() and m['fixtures']==slots(m['nonce']),'wrong scope method/fixtures');return m
def prog(role):
    for ph,cmd,ex in prior.schedule(role,NOM):yield ph,cmd,ex
def view_setup(w,role):
    seen=[];rack=[];k=0;wire=[e for e in w['steps'] if e['kind']!='os']
    for v in wire:
        # Failed rows may retain the complete prefix; safe dispositions cannot use them.
        need(v['kind']=='command','invalid setup action')
    for ph,cmd,ex in prog(role):
        need(k<len(w['steps']),'missing setup');a=w['steps'][k];k+=1
        if cmd=='#':
            need(a['kind']=='os' and a['phase']==ph,'barrier mismatch');gate.osver(a['row'])
            if role==R and ph!='before':rack.append(a['row'])
            continue
        need(a['kind']=='command' and (a['phase'],a['cmd'])==(ph,cmd) and a['wire']['terminal']=='ok','wrong setup command')
        raw=a['wire'];lines,partial=b.wire_lines(raw);need(not partial,'torn setup response')
        need(len(raw['tx'])==1 and raw['tx'][0]['command']==cmd and raw['tx'][0]['bytes']==len((cmd+'\n').encode('ascii')) and raw['start_ns']<=raw['tx'][0]['start']<=raw['tx'][0]['finish']<=raw['finish_ns'],'wrong setup send')
        values=[x[1] for x in lines]
        if ex is None:need(not values,'unexpected silent-command response')
        else:need(values and gate.expected(ex,values[-1]) and all(gate.safe_detail(x) for x in values[:-1]),'missing exact reply/control')
        seen+=values
    need(k==len(w['steps']),'extra setup');gate.check_diag(role,seen)
    if role==R:gate.topology(rack)
def setup(ch,role,emit):
    rows=[];seen=[];key=secrets.token_bytes(32);end=b.now()+30_000*b.NS
    for ph,cmd,ex in prog(role):
        if cmd=='#':
            o=gate.witnessed(ch.proc,key);row=dict(kind='os',phase=ph,row=o);rows.append(row);emit(dict(t='setup_step',side=role,step=row));gate.osver(o);continue
        w=b.new_window('setup');fault=None
        try:
            need(not ch.pending and not ch.buf,'pending setup data');ch.send(cmd,end,w)
            if ex is not None:
                for _ in range(160):
                    v=ch.line(end,w);need(v,'setup reply deadline');line=v[1]
                    if gate.expected(ex,line):break
                    need(gate.safe_detail(line),'unexpected setup response')
                else:raise ValueError('too many replies')
            need(not ch.pending and not ch.buf,'trailing setup replies')
        except Exception as x:fault=str(x) if type(x) is ValueError else type(x).__name__
        w['finish_ns']=b.now();w['terminal']='fault' if fault else 'ok'
        row=dict(kind='command',phase=ph,cmd=cmd,wire=b.pack(w));rows.append(row);emit(dict(t='setup_step',side=role,step=row));need(not fault,fault or 'setup fault')
    view_setup({'steps':rows},role);emit(dict(t='verified_setup',side=role))
def finish(ch,role,stderr,emit):
    w=b.new_window('end');p=ch.proc;problem=None
    if p.poll() is None:
        try:ch.send('END',b.now()+2000*b.NS,w);p.wait(timeout=2)
        except (OSError,ValueError,subprocess.TimeoutExpired):
            problem='unclean END'
            try:os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError:pass
    else:problem='premature exit'
    p.wait()
    if ch.pending or ch.buf:problem=problem or 'pending parsed/partial output at close'
    while len(w['rx'])<b.MAX_CHUNKS and w['raw_bytes']<b.MAX_BYTES:
        try:raw=os.read(ch.out,min(8192,b.MAX_BYTES-w['raw_bytes']))
        except BlockingIOError:problem=problem or 'pipe not closed';break
        at=b.now();w['rx'].append([at,raw]);w['raw_bytes']+=len(raw)
        if not raw:break
        problem=problem or 'output remaining at close'
    else:problem=problem or 'close bound'
    p.stdin.close();p.stdout.close();w['finish_ns']=b.now();w['terminal']='fault' if problem else 'ok'
    eh=old.sha(stderr);emit(dict(t='closed',side=role,exit=p.returncode,stderr_sha256=eh,wire=b.pack(w),reason=problem))
    return problem or ('exit/stderr failure' if p.returncode or eh!=gate.EMPTY else None)
def run_one(s,m,sid,slot,path):
    prior.private(s,m);wires={};faults=[];result=None
    with path.open('xb') as j:
        emit=lambda v:old.put(j,v);emit(dict(t='started',scope=sid,slot=slot))
        try:
            with contextlib.ExitStack() as ctx:
                for role in gate.ROLES:
                    er=s/'streams'/(path.stem+'-'+role+'.stderr');se=ctx.enter_context(er.open('xb',buffering=0))
                    br=old.startproc(s/role/('engine' if role==C else old.EXE),role,m['contract'],se);br.sel.close()
                    w=b.BufferedWire(br.p,role);wires[role]=w
                    ctx.callback(lambda w=w,role=role,er=er:faults.append(finish(w,role,er,emit)));setup(w,role,emit)
                if slot is None:result='preflight'
                else:
                    hist=list(OPEN);board={xy:1+i%2 for i,xy in enumerate(hist)};used=set()
                    while len(hist)<225:
                        c=1+len(hist)%2;role=C if c==slot['color'] else R;ply=len(hist)+1;cmd=old.decision_cmd(hist,role,used)
                        emit(dict(t='intent',role=role,ply=ply,command=cmd,nominal_ms=NOM,hard_ms=HARD))  # durable before clock
                        window=wires[role].move(cmd,HARD)  # no persistence inside either actor's clock
                        event=b.pack(window);emit(dict(t='window',role=role,ply=ply,wire=event));b.replay_move(event,cmd,HARD,role)
                        need(window['terminal']=='ok',window.get('reason','wire fault'));xy=tuple(map(int,window['coordinate'].split(',')))
                        need(xy not in board,'occupied');board[xy]=c;hist.append(xy);used.add(role)
                        emit(dict(t='admit',ply=ply,color=c,xy=list(xy)))
                        if old.match.wins(board,*xy,'standard'):result='win' if role==C else 'loss';break
                    if result is None:result='draw'
        except Exception as x:faults.insert(0,str(x) if type(x) is ValueError else type(x).__name__)
        err=next((x for x in faults if x),None);emit(dict(t='finished',result='unknown' if err else result,reason=err))
def replay(path,m,sid,slot):
    z=old.rows(path);need(z[0]==dict(t='started',scope=sid,slot=slot) and z[-1]['t']=='finished','missing attempt seal')
    result=z[-1]['result'];bad=result=='unknown';need(bool(z[-1]['reason'])==bad,'wrong terminal disposition')
    inc={C:[],R:[]};ready=[];closed=set();fault=None;prev=0;peak=0
    hist=list(OPEN) if slot else [];board={xy:1+i%2 for i,xy in enumerate(hist)};used=set();terminal=0;turn=None;pending=None;ge=False
    windows=[];permitted={role:{(ph,cmd) for ph,cmd,_ in prog(role) if cmd!='#'} for role in gate.ROLES}
    for row in z[1:-1]:
        t=row['t']
        if t=='setup_step':
            role=row['side'];st=row['step'];need(not ge and not closed and role in gate.ROLES and role not in ready,'invalid setup time')
            need(st['kind']=='os' or (st['kind']=='command' and (st['phase'],st['cmd']) in permitted[role]),'foreign setup action');inc[role].append(st)
        elif t=='verified_setup':
            role=row['side'];need(not ge and not closed and ready==list(gate.ROLES[:len(ready)]) and role==gate.ROLES[len(ready)],'setup order')
            view_setup({'steps':inc[role]},role);ready.append(role)
        elif t=='intent':
            need(slot and ready==list(gate.ROLES) and not closed and not terminal and turn is None,'foreign or late move')
            ge=True;ply=len(hist)+1;c=1+len(hist)%2;who=C if c==slot['color'] else R;cmd=old.decision_cmd(hist,who,used)
            need(row==dict(t='intent',role=who,ply=ply,command=cmd,nominal_ms=NOM,hard_ms=HARD),'clock/board/actor mismatch');turn=(ply,c,who,cmd)
        elif t=='window':
            need(turn and not closed and pending is None and turn[0]==row['ply'] and turn[2]==row['role'],'orphan window')
            w=row['wire'];b.replay_move(w,turn[3],HARD,turn[2]);need(w['start_ns']>=prev,'overlapping games/turns');prev=w['finish_ns'];pending=w;dt=prev-w['start_ns']
            windows.append(dict(ply=turn[0],role=turn[2],wall_ns=dt,decision=w['coordinate'],terminal=w['terminal']))
            if w['terminal']=='ok':peak=max(peak,dt)
            else:fault=dt
        elif t=='admit':
            need(turn and not closed and pending and pending['terminal']=='ok','unverified admission')
            p,c,who,_=turn;xy=tuple(map(int,pending['coordinate'].split(',')));need(xy not in board and row==dict(t='admit',ply=p,color=c,xy=list(xy)),'illegal/foreign admission')
            board[xy]=c;hist.append(xy);used.add(who);terminal=c if old.exact(board,xy,c) else 0;turn=pending=None
        elif t=='closed':
            role=row['side'];need(role in gate.ROLES and role not in closed,'duplicate close');closed.add(role);w=row['wire']
            lines,partial=b.wire_lines(w,errors='replace' if bad else 'strict')
            if not bad:
                need(w['terminal']=='ok' and row['reason'] is None and row['exit']==0 and row['stderr_sha256']==gate.EMPTY and not partial and not lines and
                     [q['command'] for q in w['tx']]==['END'],'unclean close')
        else:raise ValueError('unknown evidence event')
    if not bad:
        need(not turn and ready==list(gate.ROLES) and closed==set(gate.ROLES),'unsealed actors/game')
        expect='preflight' if slot is None else ('win' if terminal==slot['color'] else 'loss') if terminal else 'draw' if len(board)==225 else None
        need(expect and expect==result,'unverified final board')
    return dict(result=result,competitive_plies=len(hist)-(len(OPEN) if slot else 0),winner=terminal or None,
                peak_turn_ns=peak,failed_turn_ns=fault,unadmitted_ply=turn[0] if turn else None,reason=z[-1]['reason'],windows=windows)
def inventory(e):
    allow={'manifest.json','pre.started.json','pre.jsonl','pre.receipt.json','games.started.json','series.receipt.json','game-01.jsonl','game-02.jsonl'}
    need(all(x.is_file() and not x.is_symlink() and x.name in allow for x in e.iterdir()),'unexpected or foreign evidence')
def own_pre(e,m,sid):
    f=e/'pre.jsonl';a=e/'pre.started.json';r=e/'pre.receipt.json';need(old.obj(a)==dict(scope=sid,phase='preflight'),'foreign prior start')
    g=replay(f,m,sid,None);stat='READY_OWN_V3_ONLY' if g['result']=='preflight' else 'QUARANTINED_NO_RETRY'
    need(old.obj(r)==dict(scope=sid,profile=NAME,status=stat,files={q.name:old.sha(q) for q in (a,f)}),'preflight mismatch');return stat
def pre(s,sid):
    e=s/'evidence';inventory(e);m=manifest(e,sid);prior.private(s,m);need({x.name for x in e.iterdir()}=={'manifest.json'},'not new')
    a=e/'pre.started.json';old.once(a,dict(scope=sid,phase='preflight'));f=e/'pre.jsonl';run_one(s,m,sid,None,f)
    g=replay(f,m,sid,None);stat='READY_OWN_V3_ONLY' if g['result']=='preflight' else 'QUARANTINED_NO_RETRY';r=e/'pre.receipt.json'
    old.once(r,dict(scope=sid,profile=NAME,status=stat,files={q.name:old.sha(q) for q in (a,f)}));return dict(status=own_pre(e,m,sid),scope=sid,preflight_receipt=old.sha(r),games_started=0)
def play(s,sid,tok):
    e=s/'evidence';inventory(e);m=manifest(e,sid);prior.private(s,m)
    need({x.name for x in e.iterdir()}=={'manifest.json','pre.started.json','pre.receipt.json','pre.jsonl'} and old.sha(e/'pre.receipt.json')==tok and own_pre(e,m,sid)=='READY_OWN_V3_ONLY','not a positive unused own preflight')
    a=e/'games.started.json';old.once(a,dict(scope=sid,preflight_receipt=tok));files=[a];res=[]
    for slot in m['fixtures']:
        f=e/f"game-{slot['n']:02}.jsonl";run_one(s,m,sid,slot,f);g=replay(f,m,sid,slot);res.append(g['result']);files.append(f)
        if g['result']=='unknown':break
    r=e/'series.receipt.json';old.once(r,dict(scope=sid,status='QUARANTINED_NO_RETRY' if 'unknown' in res else 'PAIRED_DIAGNOSTIC_FINISHED',results=res,
      files={q.name:old.sha(q) for q in files},preflight_receipt=tok));return dict(receipt=old.sha(r),**audit(e,sid,old.sha(r)))
def audit(e,sid,seal=None):
    inventory(e);m=manifest(e,sid);a=e/'games.started.json';preseal=e/'pre.receipt.json';r=e/'series.receipt.json';gs=sorted(e.glob('game-*.jsonl'))
    out=dict(scope=sid,profile=NAME,nominal_ms=NOM,hard_ms=HARD,qualification=False,may_resume=False,hardware_max=False)
    if not preseal.exists():
        need(not a.exists() and not r.exists() and not gs and not seal and (not (e/'pre.jsonl').exists() or (e/'pre.started.json').exists()),'orphaned data')
        return {**out,'state':'UNSEALED_NO_RESUME' if (e/'pre.started.json').exists() else 'NOT_STARTED'}
    stat=own_pre(e,m,sid);tok=old.sha(preseal)
    if not a.exists():need(not r.exists() and not gs and not seal,'orphan competition');return {**out,'state':stat}
    need(stat=='READY_OWN_V3_ONLY' and old.obj(a)==dict(scope=sid,preflight_receipt=tok),'scope gate')
    files=[a];res=[];show=[];torn=None
    for i,p in enumerate(gs):
        need(i<2 and p.name==f'game-{i+1:02}.jsonl' and 'unknown' not in res,'wrong/extra game')
        try:g=replay(p,m,sid,m['fixtures'][i])
        except (ValueError,KeyError,IndexError,TypeError,UnicodeError):
            need(not r.exists() and i==len(gs)-1,'foreign/torn sealed game');torn=i+1;break
        res.append(g['result']);show.append(dict(n=i+1,candidate_color=i+1,**g));files.append(p)
    if r.exists():
        state='QUARANTINED_NO_RETRY' if 'unknown' in res else 'PAIRED_DIAGNOSTIC_FINISHED';need((len(res)==2 or 'unknown' in res) and old.obj(r)==dict(scope=sid,status=state,results=res,files={q.name:old.sha(q) for q in files},preflight_receipt=tok),'final receipt mismatch')
        if seal:need(old.sha(r)==seal,'wrong final seal')
    else:need(not seal,'absent seal');state='UNSEALED_NO_RESUME'
    return {**out,'state':state,'wins':res.count('win'),'draws':res.count('draw'),'losses':res.count('loss'),'scored':sum(x!='unknown' for x in res),
      'external_final_receipt_checked':bool(seal),'unstarted':list(range(len(gs)+1,3)),'open_attempt':torn,'games':show}
def main():
    ap=argparse.ArgumentParser(description=__doc__);sp=ap.add_subparsers(dest='mode',required=True);sp.add_parser('plan')
    q=sp.add_parser('stage')
    for n in ('state','candidate','distribution','archive'):q.add_argument('--'+n,type=Path,required=True)
    for a in ('preflight','games','audit'):
        q=sp.add_parser(a);q.add_argument('--evidence' if a=='audit' else '--state',type=Path,required=True);q.add_argument('--scope',required=True)
        if a=='games':q.add_argument('--preflight-receipt',required=True)
        if a=='audit':q.add_argument('--receipt')
    a=ap.parse_args()
    try:
        if a.mode=='plan':o=contract()
        elif a.mode=='stage':o={'scope':stage(a.state,a.candidate,a.distribution,a.archive),'game_starts':0}
        elif a.mode=='preflight':o=pre(a.state,a.scope)
        elif a.mode=='games':o=play(a.state,a.scope,a.preflight_receipt)
        else:o=audit(a.evidence,a.scope,a.receipt)
        print(json.dumps(o,indent=2));return 2 if o.get('state',o.get('status')) in ('UNSEALED_NO_RESUME','QUARANTINED_NO_RETRY') else 0
    except (ValueError,OSError,KeyError,TypeError,IndexError) as ex:print('UNVERIFIED',ex if type(ex) is ValueError else type(ex).__name__,file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
