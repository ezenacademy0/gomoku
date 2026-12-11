#!/usr/bin/env python3
"""Two distinct one-shot ordinary Standard / shared three-CPU profiles. Explicit stages; never import old scopes."""
import argparse,contextlib,hashlib,json,os,re,secrets,select,signal,subprocess,sys,time
from pathlib import Path
sys.dont_write_bytecode=True
import formal_setup_gate_v2 as gate
import formal_standard_series as old
from rapfi_wire_sync import now,NS
C,R=gate.ROLES
D='standard-deep-2500ms-pair-shared3';F='standard-deep-20000ms-10-shared3'
REG={D:(2500,(((7,7),(8,7),(7,9),(9,8)),)),F:(20000,old.formal.OPEN)}
EMPTY=gate.EMPTY
MOVE=re.compile(r'(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])')
def need(b,m):
    if not b:raise ValueError(m)
def fixtures(p,nonce):
    need(p in REG and re.fullmatch('[a-f0-9]{64}',nonce),'unregistered profile or nonce')
    return [dict(n=2*i+c,color=c,opening=list(map(list,op)),fixture_id=old.formal.key([p,nonce,i,c,op]))
            for i,op in enumerate(REG[p][1]) for c in (1,2)]
def contract(p):
    need(p in REG,'unsupported profile');ms,op=REG[p]
    return dict(purpose='fresh-match-scope-only-v2',profile=p,nominal_ms=ms,hard_ms=ms,board='ordinary-standard-exact-five-15',
      setup_logic=gate.contract()['code'],match_logic=old.sha(Path(__file__)),interpreter_floor='Python 3.10 Linux',
      release='official-250615',source=old.formal.STABLE['commit'],archive=old.formal.STABLE['archive'],candidate=old.CAND,rapfi=old.OPP,assets=old.ASSETS,
      resources=old.resources(gate.CP,gate.AS,gate.M),threads='both request 3 on shared affinity 3; active utilization and local-hardware maximum unverified',
      fixtures=2*len(op),minimum_wins=9 if p==F else None,local_20s_target_eligible=p==F,highest_hardware_certified=False,
      resampling=False,imported_scores=0,auto_resume=False,
      opening_allocation='fixed color-reversal; no assertion of theoretical equality')
def stage(p,s,ca,d,arc):
    k=contract(p);need(old.sha(arc)==k['archive'] and old.sha(ca)==old.CAND,'archive/candidate mismatch')
    h=old.host();old.hostcheck(h,k['resources']);s.mkdir(mode=0o700);e=s/'evidence';e.mkdir()
    for name in ('candidate','rapfi','streams'):(s/name).mkdir()
    old.freeze(ca,s/C/'engine',old.CAND,0o500)
    for n,v in {old.EXE:old.OPP,**old.ASSETS}.items():old.freeze(d/n,s/R/n,v,0o500 if n==old.EXE else 0o400)
    nonce=secrets.token_hex(32);m=dict(contract=k,nonce=nonce,fixtures=fixtures(p,nonce),host=h,created=old.utc())
    old.once(e/'manifest.json',m);return old.sha(e/'manifest.json')
def checked(e,sid):
    f=e/'manifest.json';need(f.is_file() and not f.is_symlink() and re.fullmatch('[a-f0-9]{64}',sid) and old.sha(f)==sid,'foreign scope')
    m=old.obj(f);p=m['contract']['profile'];need(m['contract']==contract(p) and m['fixtures']==fixtures(p,m['nonce']),'scope contract/fixtures drift');return m
def private(s,m):
    h=old.host();need(h==m['host'],'host changed');old.hostcheck(h,m['contract']['resources'])
    for role,assets in ((C,{'engine':old.CAND}),(R,{old.EXE:old.OPP,**old.ASSETS})):
        rt=s/role;need(not rt.is_symlink() and {p.name for p in rt.iterdir()}==set(assets),'unexpected bundle')
        for n,v in assets.items():
            f=rt/n;need(f.is_file() and not f.is_symlink() and old.sha(f)==v,'changed executable/assets')
def schedule(role,ms):
    for phase,cmd,ex in gate.listcmds(role):
        yield phase,(f'INFO timeout_turn {ms}' if cmd=='INFO timeout_turn 20000' else cmd),ex
class LeasedWire:
    def __init__(self,br,role,raw,emit):
        self.br=br;self.role=role;self.raw=raw;self.emit=emit
        os.set_blocking(br.p.stdin.fileno(),False)
    def send(self,text,end):
        v=memoryview((text+'\n').encode('ascii'));fd=self.br.p.stdin.fileno()
        while v:
            t=(end-now())/1e9;need(t>0 and select.select([],[fd],[],t)[1],'command write timeout')
            try:n=os.write(fd,v)
            except BlockingIOError:continue
            need(n>0,'closed command pipe');v=v[n:]
    def recv(self,end):
        b=self.br.buf;fd=self.br.p.stdout.fileno()
        while now()<end:
            pos=b.find(b'\n')
            if pos>=0:
                x=bytes(b[:pos]);del b[:pos+1];return x.decode('utf8','strict').strip()
            if not select.select([fd],[],[],max(0,(end-now())/1e9))[0]:return None
            x=os.read(fd,4096);self.raw.write(x);os.fsync(self.raw.fileno());need(x and len(b)+len(x)<65536,'closed/oversized response');b.extend(x)
        return None
    def setup(self,ms):
        side=self.role;seen=[];rack=[];salt=secrets.token_bytes(32);end=now()+30_000*NS
        for phase,cmd,expected in schedule(side,ms):
            if cmd=='#':
                row=gate.witnessed(self.br.p,salt);self.emit(dict(t='s_os',side=side,phase=phase,row=row));gate.osver(row)
                if side==R and phase!='before':rack.append(row)
                continue
            self.emit(dict(t='s_cmd',side=side,phase=phase,cmd=cmd));self.send(cmd,end)
            if expected is None:continue
            for _ in range(160):
                x=self.recv(end)
                self.emit(dict(t='s_rx',side=side,phase=phase,v=gate.sanitize(x) if x is not None else None));need(x is not None,'setup reply timeout')
                seen.append(x)
                if gate.expected(expected,x):break
                need(gate.safe_detail(x),'unexpected setup response')
            else:raise ValueError('too many setup events')
        gate.check_diag(side,seen)
        if side==R:gate.topology(rack)
        self.emit(dict(t='s_ready',side=side))
    def filtered(self,end):
        while now()<end:
            x=self.recv(end)
            if x is None:return None
            if re.fullmatch(gate.HASH,x):return x
            if x.startswith(('MESSAGE ','DEBUG ','SUGGEST ')):
                self.emit(dict(t='analysis_detail',side=self.role,v=gate.sanitize(x)))
                need(gate.safe_detail(x) if not x.startswith('SUGGEST ') else not any(s in x.lower() for s in ('failed','fallback','error')),'engine diagnostic failure')
                continue
            if x:return x
        return None
    def fence(self,end):
        if self.role==C:
            self.send('ABOUT',end);a=self.filtered(end);need(a==old.AP,'wrong candidate queue acknowledgment');return dict(about_sent=1,about_seen=1,identity=a,marker=None)
        sent=seen=0
        while now()<end:
            self.send('ABOUT',end);sent+=1
            a=self.filtered(min(end,now()+5*NS))
            if a is None:continue
            need(a==old.BP,'wrong Rapfi queue acknowledgment');seen+=1;break
        need(seen,'Rapfi ABOUT fence timeout');self.send('YXSHOWHASHUSAGE',end)
        while now()<end:
            a=self.filtered(end)
            if a==old.BP:
                seen+=1;need(seen<=sent,'unmatched ABOUT');continue
            need(a and re.fullmatch(gate.HASH,a),'wrong Rapfi hashusage fence');return dict(about_sent=sent,about_seen=seen,identity=old.BP,marker=a)
        raise ValueError('Rapfi queue fence deadline')
    def turn(self,cmd,ms,ply):
        # FSYNC intent before starting the timer; the complete pre/post transport is on a single clock.
        self.emit(dict(t='move_intent',side=self.role,ply=ply,cmd=cmd,nominal_ms=ms,hard_ms=ms))
        st=now();end=st+ms*NS;issued=False;ans=None;pre=None;post=None;at=None
        try:
            pre=self.fence(end);self.send(cmd,end);issued=True;ans=self.filtered(end);at=now()
            need(ans and MOVE.fullmatch(ans),'invalid/late decision')
            post=self.fence(end);fin=now();need(st<at<=fin<=end,'turn hard deadline')
        except (ValueError,OSError,UnicodeError) as ex:
            self.emit(dict(t='move_fault',side=self.role,ply=ply,lo=st,at=at,hi=now(),issued=issued,pre=pre,post=post,
                unadmitted=ans if ans and MOVE.fullmatch(ans) else gate.sanitize(ans) if ans is not None else None));raise
        self.emit(dict(t='move_reply',side=self.role,ply=ply,lo=st,at=at,hi=fin,pre=pre,post=post,reply=ans,issue_count=1))
        return tuple(map(int,ans.split(','))),fin-st
def close(br,wire,emit,side,err,raw):
    fault=None
    if br.p.poll() is None:
        try:wire.send('END',now()+2_000*NS);br.p.wait(timeout=2)
        except (ValueError,OSError,subprocess.TimeoutExpired):
            fault='engine did not terminate cleanly'
            try:os.killpg(br.p.pid,signal.SIGKILL)
            except ProcessLookupError:pass
    else:fault='premature engine exit'
    br.p.wait();br.sel.close();os.set_blocking(br.p.stdout.fileno(),False)
    try:tail=os.read(br.p.stdout.fileno(),65536)
    except BlockingIOError:tail=None
    if tail:raw.write(tail);os.fsync(raw.fileno())
    if tail!=b'' or br.buf:fault=fault or 'residual engine output'
    br.p.stdout.close();br.p.stdin.close()
    er=old.sha(err);out=old.sha(Path(raw.name));emit(dict(t='closed',side=side,exit=br.p.returncode,stderr=er,stdout=out,clean=(not fault and not br.p.returncode and er==EMPTY)))
    return fault or ('unclean exit/stderr' if br.p.returncode or er!=EMPTY else None)
def session(s,m,sid,slot,path):
    private(s,m);ms=m['contract']['hard_ms'];wires={};fault=[];result=None
    with path.open('xb') as j:
        emit=lambda r:old.put(j,r);emit(dict(t='start',scope=sid,slot=slot))
        try:
            with contextlib.ExitStack() as stack:
                for side in gate.ROLES:
                    stem=path.stem+'-'+side;se=stack.enter_context((s/'streams'/(stem+'.stderr')).open('xb',buffering=0))
                    raw=stack.enter_context((s/'streams'/(stem+'.stdout')).open('xb',buffering=0))
                    br=old.startproc(s/side/('engine' if side==C else old.EXE),side,m['contract'],se);w=LeasedWire(br,side,raw,emit);wires[side]=w
                    stack.callback(lambda br=br,w=w,side=side,se=se,raw=raw: fault.append(close(br,w,emit,side,Path(se.name),raw)))
                    w.setup(ms)
                if slot is None:result='preflight'
                else:
                    hist=[tuple(t) for t in slot['opening']];b={t:1+i%2 for i,t in enumerate(hist)};used=set()
                    while len(hist)<225:
                        color=1+len(hist)%2;side=C if color==slot['color'] else R;ply=len(hist)+1;cmd=old.decision_cmd(hist,side,used)
                        pt,dt=wires[side].turn(cmd,ms,ply);need(pt not in b,'occupied position');b[pt]=color;hist.append(pt);used.add(side)
                        emit(dict(t='admit',ply=ply,color=color,xy=list(pt),ns=dt))
                        if old.match.wins(b,*pt,'standard'):result='win' if side==C else 'loss';break
                    if result is None:result='draw'
        except Exception as ex:fault.insert(0,str(ex) if type(ex) is ValueError else type(ex).__name__)
        error=next((f for f in fault if f),None)
        emit(dict(t='end',result='technical_or_unknown' if error else result,reason=error))
def fence_ok(f,side):
    need(type(f) is dict and type(f.get('about_sent')) is int and type(f.get('about_seen')) is int and
         1<=f['about_seen']<=f['about_sent'] and f.get('identity')==(old.AP if side==C else old.BP),'bad FIFO proof')
    need((f.get('marker') is None and f['about_sent']==f['about_seen']==1) if side==C else re.fullmatch(gate.HASH,f.get('marker') or ''),'bad FIFO marker')
def replay(path,m,sid,slot):
    z=old.rows(path);ms=m['contract']['hard_ms'];need(z[0]==dict(t='start',scope=sid,slot=slot) and z[-1]['t']=='end','unsealed attempt')
    terminal=z[-1];bad=terminal['result']=='technical_or_unknown';need(bool(terminal['reason'])==bad,'terminal disposition')
    permitted={(side,p,cmd) for side in gate.ROLES for p,cmd,e in schedule(side,ms) if cmd!='#'}
    need(all((q['side'],q['phase'],q['cmd']) in permitted for q in z if q['t']=='s_cmd'),'foreign setup action')
    closed=[q for q in z if q['t']=='closed'];ids=[q['side'] for q in closed]
    need(len(ids)==len(set(ids)) and all(f in gate.ROLES for f in ids),'duplicate/foreign process exit')
    if not bad:need(sorted(ids)==sorted(gate.ROLES) and all(q['clean'] is True and q['exit']==0 and q['stderr']==EMPTY for q in closed),'missing clean exits')
    # Preserve actual wire rows; canonical semantic replay below excludes only no-action analysis and closing rows.
    z=[q for q in z[1:-1] if q['t'] not in ('closed','analysis_detail')]
    idx=0;ready=[]
    for side in gate.ROLES:
        seen=[];rack=[];short=False
        for ph,cmd,ex in schedule(side,ms):
            if idx>=len(z):short=True;break
            a=z[idx];idx+=1
            if cmd=='#':
                need((a.get('t'),a.get('side'),a.get('phase'))==('s_os',side,ph),'bad OS chronology')
                try:gate.osver(a['row'])
                except ValueError:
                    need(bad and idx==len(z),'unverified OS setup');short=True;break
                if side==R and ph!='before':rack.append(a['row'])
                continue
            need(a==dict(t='s_cmd',side=side,phase=ph,cmd=cmd),'wrong setup chronology')
            if ex is None:continue
            while idx<len(z):
                a=z[idx];idx+=1;need((a['t'],a['side'],a['phase'])==('s_rx',side,ph),'wrong setup reply chronology')
                val=a['v']
                if val and 'sha256' in val:need(re.fullmatch('[0-9a-f]{64}',val['sha256']),'malformed detail');continue
                x=val.get('raw') if val else None
                if x is not None:seen.append(x)
                if x is not None and gate.expected(ex,x):break
                if x is None or not gate.safe_detail(x):need(bad and idx==len(z),'incorrect setup reply');short=True;break
            else:short=True
            if short:break
        if short or idx>=len(z):
            need(bad,'incomplete setup');break
        gate.check_diag(side,seen)
        if side==R:gate.topology(rack)
        need(z[idx]==dict(t='s_ready',side=side),'missing actor gate');idx+=1;ready.append(side)
    hist=[tuple(pt) for pt in slot['opening']] if slot else [];base_n=len(hist);b={pt:1+i%2 for i,pt in enumerate(hist)};used=set();term=0;prev=0;peak=0;attempt=None;fault_ns=None
    while idx<len(z):
        need(slot and ready==list(gate.ROLES) and not term,'postterminal or unverified game');ply=len(hist)+1;c=1+len(hist)%2;side=C if c==slot['color'] else R
        need(z[idx]==dict(t='move_intent',side=side,ply=ply,cmd=old.decision_cmd(hist,side,used),nominal_ms=ms,hard_ms=ms),'wrong move/clock')
        idx+=1;attempt=ply
        if idx==len(z):need(bad,'missing reply');break
        q=z[idx];idx+=1;need((q['side'],q['ply'])==(side,ply),'wrong reply side/ply')
        if q['t']=='move_fault':
            need(bad and idx==len(z) and q['hi']>=q['lo'],'unscored malformed fault');fault_ns=q['hi']-q['lo'];break
        need(q['t']=='move_reply' and q['issue_count']==1 and prev<=q['lo']<q['at']<=q['hi']<=q['lo']+ms*NS and MOVE.fullmatch(q['reply']),'bad reply or clock')
        fence_ok(q['pre'],side);fence_ok(q['post'],side);xy=tuple(map(int,q['reply'].split(',')));ns=q['hi']-q['lo'];prev=q['hi'];peak=max(peak,ns)
        if idx==len(z):need(bad,'missing move admission');break
        need(z[idx]==dict(t='admit',ply=ply,color=c,xy=list(xy),ns=ns) and xy not in b,'illegal/incorrect adjudication');idx+=1
        b[xy]=c;hist.append(xy);used.add(side);attempt=None
        if old.exact(b,xy,c):term=c
    if not bad:
        need(ready==list(gate.ROLES),'positive unverified setup')
        expect='preflight' if slot is None else ('win' if term==slot['color'] else 'loss') if term else 'draw' if len(b)==225 else None
        need(expect and expect==terminal['result'],'board result mismatch')
    return dict(result=terminal['result'],competitive_plies=len(hist)-base_n,board_plies=len(hist),winner=term or None,unadmitted_ply=attempt,
                peak_turn_ns=peak,failed_turn_ns=fault_ns,reason=terminal['reason'])
def disposition(profile,results):
    need(profile in REG and len(results)<=len(REG[profile][1])*2,'excess results')
    w=results.count('win');d=results.count('draw');l=results.count('loss');bad=results.count('technical_or_unknown')
    need(w+d+l+bad==len(results) and bad<=1,'unknown result')
    if bad:state='QUARANTINED_NO_RETRY'
    elif profile==F and d+l>=2:state='LOCAL_SHARED3_NINE_OF_TEN_IMPOSSIBLE'
    elif len(results)==2*len(REG[profile][1]):state='DIAGNOSTIC_FINISHED' if profile==D else 'LOCAL_SHARED3_NINE_OF_TEN_OBSERVED' if w>=9 else 'LOCAL_SHARED3_NINE_OF_TEN_IMPOSSIBLE'
    else:state='NEXT'
    return dict(state=state,wins=w,draws=d,losses=l,scored=w+d+l)
def inventory(e):
    allowed={'manifest.json','pre.started.json','pre.jsonl','pre.receipt.json','games.started.json','series.receipt.json'}
    need(all(p.is_file() and not p.is_symlink() and (p.name in allowed or re.fullmatch(r'game-(?:0[1-9]|10)\.jsonl',p.name)) for p in e.iterdir()),'foreign/invalid evidence')
def precheck(e,m,sid):
    f=e/'pre.jsonl';a=e/'pre.started.json';r=e/'pre.receipt.json';need(old.obj(a)==dict(scope=sid,phase='preflight'),'foreign preflight')
    g=replay(f,m,sid,None);status='READY_FOR_OWN_SCOPE_ONLY' if g['result']=='preflight' else 'QUARANTINED_NO_RETRY'
    need(old.obj(r)==dict(scope=sid,profile=m['contract']['profile'],status=status,files={p.name:old.sha(p) for p in (a,f)}),'preflight receipt not bound');return status
def pre(s,sid):
    e=s/'evidence';inventory(e);m=checked(e,sid);private(s,m);need({f.name for f in e.iterdir()}=={'manifest.json'},'not a fresh scope')
    a=e/'pre.started.json';old.once(a,dict(scope=sid,phase='preflight'));f=e/'pre.jsonl';session(s,m,sid,None,f)
    g=replay(f,m,sid,None);status='READY_FOR_OWN_SCOPE_ONLY' if g['result']=='preflight' else 'QUARANTINED_NO_RETRY';r=e/'pre.receipt.json'
    old.once(r,dict(scope=sid,profile=m['contract']['profile'],status=status,files={p.name:old.sha(p) for p in (a,f)}))
    return dict(scope=sid,preflight=precheck(e,m,sid),preflight_receipt=old.sha(r),games_started=0)
def play(s,sid,token):
    e=s/'evidence';inventory(e);m=checked(e,sid);private(s,m);p=m['contract']['profile']
    need({q.name for q in e.iterdir()}=={'manifest.json','pre.started.json','pre.jsonl','pre.receipt.json'} and re.fullmatch('[a-f0-9]{64}',token) and old.sha(e/'pre.receipt.json')==token and precheck(e,m,sid)=='READY_FOR_OWN_SCOPE_ONLY','foreign/old/failed/used preflight; no retry')
    a=e/'games.started.json';old.once(a,dict(scope=sid,profile=p,preflight_receipt=token));files=[a];res=[]
    for slot in m['fixtures']:
        f=e/f"game-{slot['n']:02}.jsonl";session(s,m,sid,slot,f);game=replay(f,m,sid,slot)
        files.append(f);res.append(game['result'])
        if disposition(p,res)['state']!='NEXT':break
    r=e/'series.receipt.json';old.once(r,dict(scope=sid,profile=p,preflight_receipt=token,outcome=disposition(p,res),files={f.name:old.sha(f) for f in files}))
    return dict(receipt=old.sha(r),**audit(e,sid,old.sha(r)))
def audit(e,sid,seal=None):
    inventory(e);m=checked(e,sid);p=m['contract']['profile'];preseal=e/'pre.receipt.json';start=e/'games.started.json';r=e/'series.receipt.json'
    report=dict(scope=sid,profile=p,nominal_ms=m['contract']['nominal_ms'],formal_observation=False,local_20s_target_observed=False,local_hardware_max_verified=False,may_resume=False)
    gs=sorted(e.glob('game-*.jsonl'))
    if not preseal.exists():
        need(not seal and not start.exists() and not r.exists() and not gs and (not (e/'pre.jsonl').exists() or (e/'pre.started.json').exists()),'orphaned ledger/games without setup')
        return {**report,'state':'UNSEALED_NO_RESUME' if (e/'pre.started.json').exists() else 'NOT_STARTED'}
    pre_status=precheck(e,m,sid)
    if not start.exists():
        need(not seal and not r.exists() and not gs,'games without own start');return {**report,'state':pre_status}
    token=old.sha(preseal);need(pre_status=='READY_FOR_OWN_SCOPE_ONLY' and old.obj(start)==dict(scope=sid,profile=p,preflight_receipt=token),'preflight mismatch')
    scored=[];reports=[];files=[start];open_attempt=None
    for i,f in enumerate(gs):
        need(i<len(m['fixtures']) and disposition(p,scored)['state']=='NEXT' and f.name==f'game-{i+1:02}.jsonl','extra/out-of-order fixtures')
        slot=m['fixtures'][i]
        try:x=replay(f,m,sid,slot)
        except (ValueError,KeyError,IndexError,TypeError):
            need(not r.exists() and i==len(gs)-1,'invalid sealed result');open_attempt=i+1;break
        scored.append(x['result']);reports.append(dict(n=i+1,candidate_color=slot['color'],**x));files.append(f)
    outcome=disposition(p,scored);sealed=r.exists()
    if sealed:
        need(outcome['state']!='NEXT' and old.obj(r)==dict(scope=sid,profile=p,preflight_receipt=token,outcome=outcome,files={f.name:old.sha(f) for f in files}),'receipt mismatch')
        if seal:need(old.sha(r)==seal,'external receipt mismatch')
    else:need(not seal,'missing external receipt')
    return {**report,**outcome,'state':outcome['state'] if sealed else 'UNSEALED_NO_RESUME','local_20s_target_observed':bool(sealed and seal and p==F and outcome['state']=='LOCAL_SHARED3_NINE_OF_TEN_OBSERVED'),
            'externally_sealed':bool(sealed and seal),'games':reports,'unstarted':list(range(len(gs)+1,len(m['fixtures'])+1)),'open_attempt':open_attempt}
def main():
    ap=argparse.ArgumentParser(description=__doc__);sp=ap.add_subparsers(dest='a',required=True)
    for kind in ('plan','stage'):
        t=sp.add_parser(kind);t.add_argument('--profile',choices=(D,F),required=True)
        if kind=='stage':
            for q in ('state','candidate','distribution','archive'):t.add_argument('--'+q,type=Path,required=True)
    for a in ('preflight','games','audit'):
        t=sp.add_parser(a);t.add_argument('--evidence' if a=='audit' else '--state',type=Path,required=True);t.add_argument('--scope',required=True)
        if a=='games':t.add_argument('--preflight-receipt',required=True)
        if a=='audit':t.add_argument('--receipt')
    x=ap.parse_args()
    try:
        if x.a=='plan':v=contract(x.profile)
        elif x.a=='stage':v=dict(scope=stage(x.profile,x.state,x.candidate,x.distribution,x.archive),games_started=0)
        elif x.a=='preflight':v=pre(x.state,x.scope)
        elif x.a=='games':v=play(x.state,x.scope,x.preflight_receipt)
        else:v=audit(x.evidence,x.scope,x.receipt)
        print(json.dumps(v,indent=2));return 2 if v.get('state',v.get('preflight')) in ('QUARANTINED_NO_RETRY','UNSEALED_NO_RESUME') else 0
    except (ValueError,OSError,IndexError,KeyError,TypeError) as ex:print('UNVERIFIED:',ex if isinstance(ex,ValueError) else type(ex).__name__,file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
