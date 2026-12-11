"""Write-once full-opening (Pro B/W, then Long Pro B/W) 500ms diagnostic; never qualification."""
import argparse,contextlib,datetime,hashlib,json,os,pathlib,secrets,sys,time
import pro_match as pm

P=pathlib.Path
CAND='29a5e9a2ad8f91899d86cf6851d26b8e017f0b23ae5e1f060e046483268e4e9d'
ENGINE='pbrain-rapfi-linux-clang-avx512vnni'
BASE={'pro_match.py':'a5857abd6d1d0223cbe91a8607bc9de9c6409e9a98d6564c3b1fcd63f42baf50','pro_opening.py':'efdd5d4471ca026bee41d6efb457ac776afdd2abca1bdaf19d2aca3cfca68ccc','match.py':'cccf28844dba3662548293a81aaa0b2d53fccc1333587b98b955b01d74af73a9'}
PLAN=[(v,c) for v in ('pro','long-pro') for c in (1,2)]
POLICY=dict(size=15,base_rule=1,turn_ms=500,setup_ms=15000,cpu=3,threads=1,pondering=0,strength=100,
    schedule=PLAN,opening='B1 actual center, free actual W2, B3 minimum Chebyshev distance 3/4, then exact five',
    failure='global stop, retain partial, no restart/resampling; every unstarted slot reported',qualification=False)
def need(cond,reason):
    if not cond:raise ValueError(reason)
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'))
def h(b):return hashlib.sha256(b).hexdigest()
def sha(p):return pm.sha(p)
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def obj(p):return json.loads(p.read_text())
def write(f,x):f.write(pack(x)+'\n');f.flush()
def save(p,x):
    with p.open('x') as f:write(f,x)
def pins():
    got={n:sha(P(__file__).with_name(n)) for n in BASE};need(got==BASE,'base runner version mismatch')
    return {**got,P(__file__).name:sha(P(__file__))}
def fixture_id(seed,v,c):return h(f"{seed}/{v}/{c}/pro-full-v1".encode())
def stage(e):
    seed=secrets.token_hex(16);e.mkdir()
    m=dict(profile=POLICY,seed=seed,created_utc=utc(),candidate=CAND,rapfi=pm.RAPFI_EXE_HASH,assets=pm.PIN,
        code_sha256=pins(),fixtures=[dict(number=i+1,variant=v,color=c,id=fixture_id(seed,v,c)) for i,(v,c) in enumerate(PLAN)])
    save(e/'manifest.json',m);return sha(e/'manifest.json')
def checked(e,scope):
    m=obj(e/'manifest.json')
    need(sha(e/'manifest.json')==scope and pack(m['profile'])==pack(POLICY) and m['code_sha256']==pins()
        and m['candidate']==CAND and m['rapfi']==pm.RAPFI_EXE_HASH and m['assets']==pm.PIN,'untrusted scope or changed profile')
    need([(x['variant'],x['color'],x['id'],x['number']) for x in m['fixtures']]==
        [(v,c,fixture_id(m['seed'],v,c),i+1) for i,(v,c) in enumerate(PLAN)],'wrong plan')
    return m
def capture(f,slot,scope,candidate,rapfi):
    lo=time.monotonic_ns();write(f,{'t':'interval_start','scope':scope,**slot,'utc':utc(),'ns':lo})
    base,req=pm.Brain,pm.req
    class Actor(base):
        def __init__(self,cmd,cwd):
            self.actor='candidate' if P(cmd[0])==candidate else 'rapfi';super().__init__(cmd,cwd)
            affinity=sorted(os.sched_getaffinity(self.p.pid));write(f,dict(t='spawn',actor=self.actor,affinity=affinity))
            if affinity!=[3]:self.close();raise ValueError('child did not inherit CPU3')
        def send(self,txt):
            if txt.startswith('INFO ') and '\n' not in txt:write(f,dict(t='option',actor=self.actor,value=txt))
            if txt=='YXHASHCLEAR':write(f,dict(t='clear',actor=self.actor))
            return super().send(txt)
        def close(self):
            super().close();write(f,dict(t='exit',actor=self.actor,rc=self.p.returncode))
    def observed(b,cmd,ms):
        a=time.monotonic_ns();key=h(cmd.encode('ascii'))
        try:answer,n=req(b,cmd,ms)
        except Exception as ex:
            write(f,dict(t='request_error',actor=b.actor,ms=ms,digest=key,lo=a,hi=time.monotonic_ns(),reason=str(ex)));raise
        write(f,dict(t='io',actor=b.actor,ms=ms,digest=key,reply=answer,ns=n,lo=a,hi=time.monotonic_ns()));return answer,n
    pm.Brain,pm.req=Actor,observed
    try:
        with contextlib.redirect_stdout(f):
            rc=pm.main(['--candidate',str(candidate),'--rapfi',str(rapfi),'--variant',slot['variant'],'--candidate-color',
                'black' if slot['color']==1 else 'white','--turn-ms','500','--setup-ms','15000','--threads','1'])
    except Exception as ex:
        write(f,dict(t='runner_error',reason=str(ex)));rc=2
    finally:pm.Brain,pm.req=base,req
    write(f,dict(t='interval_end',id=slot['id'],utc=utc(),ns=time.monotonic_ns(),rc=rc))
def gamefile(e,i):return e/f'game-{i+1:02d}.jsonl'
def rows(p):
    raw=p.read_bytes();parts=raw.splitlines(keepends=True)
    return [json.loads(s) for s in parts if s.endswith(b'\n')],bool(parts and not parts[-1].endswith(b'\n'))
def audit_game(p,m,i,scope):
    slot=m['fixtures'][i];v,c=PLAN[i];rs,torn=rows(p)
    if not rs:return dict(status='unsealed',reason='missing start',plies=0)
    head=rs[0];need(head.get('t')=='interval_start' and all(head.get(k)==z for k,z in slot.items()) and head['scope']==scope,'wrong fixture')
    board={};hist=[];term=None;opening=[];last=head['ns'];times=[]
    gets=lambda k:[x for x in rs if x.get('t',x.get('type'))==k]
    timed=[q for q in rs if q.get('t') in ('io','request_error') and q['ms']==500]
    for q in [q for q in rs if q.get('t') in ('io','request_error')]:
        need(last<=q['lo']<=q['hi'],'overlapping or reversed protocol intervals');last=q['hi']
        if q['t']=='io':need(0<q['ns']<=q['hi']-q['lo'] and q['ns']<=q['ms']*1000000,'invalid measured time')
    for j,z in enumerate(gets('move')):
        need(j<len(timed) and term is None,'unbound or post-terminal move');q=timed[j];color=1+j%2
        actor='candidate' if color==c else 'rapfi';x,y=z['xy']
        need(type(x)is int and type(y)is int and 0<=x<15 and 0<=y<15 and (x,y) not in board and
            z['actor']==actor and z['color']==color and z['ply']==j+1 and q['t']=='io' and q['actor']==actor and
            q['ns']==z['ns'] and q['reply']==f'{x},{y}','move does not match actual timed response')
        cmd='BEGIN' if j==0 else 'BOARD\n'+'\n'.join(f'{a},{b},{1 if s==color else 2}' for a,b,s in hist)+'\nDONE'
        constraint='center' if j==0 else None
        if j==0:need((x,y)==(7,7),'not center')
        if j==2:
            radius=2 if v=='pro' else 3;need(max(abs(x-7),abs(y-7))>radius,'forbidden B3')
            constraint='candidate-pro-restriction' if actor=='candidate' else 'rapfi-full-board-minus-central-square'
            if actor=='rapfi':
                cmd='INFO caution_factor 5\nYXBLOCK\n'+'\n'.join(f'{a},{b}' for a in range(7-radius,8+radius) for b in range(7-radius,8+radius))+'\nDONE\n'+cmd
        need(q['digest']==h(cmd.encode()) and z['constraint']==constraint,'wrong opening or BOARD command')
        board[x,y]=color;hist.append((x,y,color));times.append(z['ns'])
        if j<3:opening.append(dict(ply=j+1,actor=actor,xy=[x,y]))
        # Independent exact-five replay by sweeping full rows, columns and diagonals (not ProReferee).
        for dx,dy in [(1,0),(0,1),(1,1),(1,-1)]:
            a,b=x,y
            while (a-dx,b-dy) in board:a-=dx;b-=dy
            run=0;contains=False
            while (a,b) in board:
                if board[a,b]==color:
                    run+=1;contains |= (a,b)==(x,y)
                else:
                    if contains and run==5:term=color
                    run=0;contains=False
                a+=dx;b+=dy
            if contains and run==5:term=color
        if term is None and len(board)==225:term=0
    result=gets('result');end=gets('interval_end')
    out=dict(variant=v,candidate_color=c,plies=len(hist),opening=opening,terminal_color=term,max_move_ns=max(times,default=0),
        interval_start_utc=head['utc'],lo=head['ns'],hi=end[0]['ns'] if end else None,interval_end_utc=end[0]['utc'] if end else None)
    if torn or not end:return dict(out,status='unsealed',reason='preserve interrupted interval')
    need(len(end)==1 and end[0] is rs[-1] and end[0]['id']==slot['id'] and last<=end[0]['ns'],'bad interval seal')
    if end[0]['rc']!=0 or not result or result[0].get('status')=='incomplete':
        return dict(out,status='incomplete',reason=(result or gets('runner_error') or [{'reason':'protocol or close failure'}])[0].get('reason','protocol or close failure'))
    need(len(result)==1 and len(timed)==len(hist) and term is not None,'false completion')
    need(result[0].get('winner')==term and result[0]['plies']==len(hist) and result[0]['status']==('draw' if term==0 else 'won')
        and result[0]['winner_actor']==(None if term==0 else 'candidate' if term==c else 'rapfi'),'terminal mismatch')
    mf=gets('manifest');s=gets('start')
    need(len(mf)==len(s)==1 and mf[0]['binary_sha256']=={'candidate':m['candidate'],'rapfi':m['rapfi']} and mf[0]['stock_files_sha256']==m['assets']
        and mf[0]['cpu_affinity']==[3] and mf[0]['turn_ms']==500 and mf[0]['thread_request']==1 and mf[0]['strength']==100 and mf[0]['variant']==v
        and s[0]['size']==15 and s[0]['base']=='exact-five' and s[0]['colors']=={str(c):'candidate',str(3-c):'rapfi'},'profile mismatch')
    need(sorted((z['actor'],z['affinity']) for z in gets('spawn'))==[('candidate',[3]),('rapfi',[3])] and
        sorted((z['actor'],z['rc']) for z in gets('exit'))==[('candidate',0),('rapfi',0)],'bad process exit or affinity')
    options=['INFO '+s for s in ['rule 1','timeout_turn 500','timeout_match 0','pondering 0','strength 100','thread_num 1']]
    mode='longpro' if v=='long-pro' else 'pro'
    for actor in ['candidate','rapfi']:
        need([z['value'] for z in gets('option') if z['actor']==actor]==options+(['INFO opening '+mode] if actor=='candidate' else []),'pin settings not sent')
    setup=gets('setup');need([z['actor'] for z in setup]==['candidate','rapfi'] and
        any('load weight from mix9svqstandard_bs15.bin.lz4' in msg for msg in setup[1]['messages']),'missing NNUE load')
    ios=gets('io')
    need([q['actor'] for q in gets('clear')]==['rapfi'],'Rapfi hash clear not sent')
    for actor in ['candidate','rapfi']:
        setup_io=[q for q in ios if q['actor']==actor and q['ms']==15000 and q['digest']!=h(b'YXBLOCKRESET\nINFO caution_factor 3\nABOUT')]
        seq=['START 15',pm.WARM,'RESTART']+(['YXOPENINGINFO'] if actor=='candidate' else [])
        need([q['digest'] for q in setup_io]==[h(k.encode()) for k in seq] and setup_io[0]['reply']=='OK'
            and setup_io[1]['reply'] in ('6,7','11,7') and setup_io[2]['reply']=='OK' and
            setup_io[-1]['hi']<=timed[0]['lo'],'warm-up/reset/options setup not verified')
    need(any(q['actor']=='candidate' and q['digest']==h(b'YXOPENINGINFO') and q['reply']=='OPENING '+mode.upper() for q in ios),'missing candidate capability')
    clean=[q for q in ios if q['digest']==h(b'YXBLOCKRESET\nINFO caution_factor 3\nABOUT') and q['reply'].startswith('name="Rapfi"')]
    expect=int(c==2)
    need(len(clean)==len(gets('mask_restored'))==expect,'wrong mask cleanup count')
    if clean:need(timed[2]['hi']<=clean[0]['lo']<=clean[0]['hi']<=timed[3]['lo'],'cleanup did not precede next move')
    return dict(out,status='complete',outcome='draw' if term==0 else 'candidate_win' if term==c else 'candidate_loss')
def diagnostic(p,m,i,scope):
    try:return audit_game(p,m,i,scope)
    except (ValueError,KeyError,TypeError,IndexError,OSError) as exc:
        return dict(status='invalid',reason=str(exc),variant=PLAN[i][0],candidate_color=PLAN[i][1],outcome=None)
def audit(e,sc):
    m=checked(e,sc);out=[];last=None
    for i in range(4):
        p=gamefile(e,i)
        if not p.exists():break
        need(not out or out[-1]['status']=='complete','attempt after failure');g=diagnostic(p,m,i,sc)
        if last and 'lo' in g:need(last<=g['lo'],'overlapping fixture intervals')
        last=g.get('hi');out.append(g)
    files=[gamefile(e,i) for i in range(len(out))]
    need(sorted(e.glob('game-*.jsonl'))==files,'duplicate or out-of-order files')
    started=e/'started.json';receipt=e/'receipt.json'
    if started.exists():need(obj(started)['scope']==sc,'wrong start')
    else:need(not out and not receipt.exists(),'invalid unstarted state')
    state='UNSEALED' if started.exists() else 'STAGED'
    if receipt.exists():
        r=obj(receipt);state=r['status'];need(r['scope']==sc and r['files']=={q.name:sha(q) for q in [started]+files}
            and state==('COMPLETE' if len(out)==4 and all(x['status']=='complete' for x in out) else 'STOPPED'),'invalid receipt')
    return dict(scope=sc,status=state,games=out,not_started=[i+1 for i in range(len(out),4)],acceptance=False)
def run(e,sc,cand,r):
    m=checked(e,sc);need(sha(cand)==CAND and r.name==ENGINE and pm.verify_bundle(r)==pm.PIN,'engine or bundle changed')
    need(3 in os.sched_getaffinity(0) and not list(e.glob('game-*.jsonl')) and not (e/'receipt.json').exists(),'wrong CPU or existing attempts')
    save(e/'started.json',dict(scope=sc,utc=utc()));os.sched_setaffinity(0,{3});files=[e/'started.json'];status='COMPLETE'
    for i,slot in enumerate(m['fixtures']):
        p=gamefile(e,i);files.append(p)
        with p.open('x') as f:capture(f,slot,sc,cand,r)
        if diagnostic(p,m,i,sc)['status']!='complete':status='STOPPED';break
    save(e/'receipt.json',dict(scope=sc,status=status,utc=utc(),files={q.name:sha(q) for q in files}));return status=='COMPLETE'
def main():
    ap=argparse.ArgumentParser(description=__doc__);sp=ap.add_subparsers(dest='action',required=True)
    for a in ('stage','audit','run'):
        q=sp.add_parser(a);q.add_argument('--evidence',type=P,required=True)
        if a!='stage':q.add_argument('--scope',required=True)
        if a=='run':q.add_argument('--candidate',type=P,required=True);q.add_argument('--rapfi',type=P,required=True)
    a=ap.parse_args();e=a.evidence
    if a.action=='stage':print(stage(e));return 0
    if a.action=='run':
        ok=run(e,a.scope,a.candidate.resolve(),a.rapfi.resolve());print(json.dumps(audit(e,a.scope),indent=2));return 0 if ok else 2
    print(json.dumps(audit(e,a.scope),indent=2));return 0
if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,OSError,KeyError,IndexError,TypeError) as exc:print('refused:',exc,file=sys.stderr);sys.exit(2)
