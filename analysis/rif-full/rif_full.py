"""Diagnostic only: fresh mixed-policy Classic RIF opening followed by ordinary Renju."""
import argparse,contextlib,hashlib,json,os,re,secrets,sys,time
from pathlib import Path
BASE=Path.cwd()
for d in ('tools','analysis/rif-external'):sys.path.insert(0,str(BASE/d))
import assisted_rif as r
from pro_game_v2 import Actor,utc
from match import Brain
from rapfi_wire_sync import Wire,now,NS,need
from renju_referee import classify
CAND='3993a25bde01bf9092e8f8b4f64ca0528d20ec6121de6e97c3d40c8c47c237c4'
STOCK='name="Rapfi", version="0.43.01'
NAMES=('candidate','rapfi');CPU=3; FOUL=('double_three','double_four','overline')
SRC=sorted(set(r.TOOLS+['analysis/rif-external/assisted_rif.py','tools/match.py','tools/rapfi_wire_sync.py','tools/pro_game_v2.py','tools/pro_match.py','tools/pro_opening.py','tools/development_ladder.py']))
OPTIONS=['rule 4','strength 100','thread_num 1','pondering 0','timeout_match 0','timeout_turn 420']
def dump(z):return json.dumps(z,sort_keys=True,separators=(',',':'))
def digest(x):return hashlib.sha256(x).hexdigest()
def hfile(p):return digest(p.read_bytes())
def save(p,z):
    with p.open('x') as f:f.write(dump(z)+'\n');f.flush();os.fsync(f.fileno())
def get(p):return json.loads(p.read_bytes())
def norm(z):return json.loads(dump(z))
def spec():
    return dict(profile='mixed-classic-rif-full-500-v1',opening_policies=[r.A,r.B],seats=['A','B'],candidate_open_binary=r.CAND,candidate_play_binary=CAND,stock_files=r.OFFICIAL,
        cpu=CPU,board=15,no_downloads=True,base='Renju 4; fouls lose for Black; Black exact-five takes priority; White 5+; no pass; full board draw',
        opening='five live decisions from empty; candidate actor vs named external depth-3 policy; never assign colors in advance',
        opening_action_ms=500,opening_max_root_depth=3,opening_nominal_search_ms=200,candidate_open_eval_cap=340000,
        placement_hard_ms=500,placement_nominal_max_ms=420,reserve_ms=45,setup_ms=15000,placement_options=OPTIONS,
        fresh='independent fresh processes for placement, no opening position seen until charged first turn; whole BOARD first turn for each; TURN thereafter',
        tool_sha256={**{f:hfile(BASE/f) for f in SRC},'analysis/rif-full/rif_full.py':hfile(Path(__file__))},
        abort='global first incomplete/invalid/interrupt stop, no replay/reseating; no score except independently verified terminal and clean exits',
        qualifies=False)
def schedule(seed):return [dict(i=i+1,candidate_seat=s,id=digest(f'{seed}:classic-rif-v1:{i}:{s}'.encode())) for i,s in enumerate('AB')]
def stage(e):
    e.mkdir(mode=0o700);seed=secrets.token_hex(20);save(e/'manifest.json',dict(spec=spec(),seed=seed,slots=schedule(seed),utc=utc()));return hfile(e/'manifest.json')
def checked(e,id):
    m=get(e/'manifest.json');need(hfile(e/'manifest.json')==id and m['spec']==spec() and m['slots']==schedule(m['seed']),'manifest/source changed');return m
@contextlib.contextmanager
def process(role,path,args,emit,cpu):
    b=Brain([str(path),*args],str(path.parent))
    try:
        affinity=sorted(os.sched_getaffinity(b.p.pid));emit(dict(t='spawn',role=role,affinity=affinity))
        need(affinity==[cpu],'incorrect process affinity');yield b
    finally:
        b.close();emit(dict(t='exit',role=role,rc=b.p.returncode));need(b.p.returncode==0,'unclean '+role+' exit')
class OpeningWire:
    """Same choices and original policy request/reply blocks; fence async moves in their original clock."""
    def __init__(self,b,emit):
        self.emit=emit;self.blocks=[];self.w=Wire(b,lambda x:emit(dict(t='opening-fence',data=x)))
    def ask(self,cmds,kind,end):
        self.emit(dict(t='opening-send',cmd=cmds,expect=kind));self.w.send('\n'.join(cmds),end)
        lines=[]
        while True:
            v=self.w.line(end);need(v is not None,'opening protocol deadline')
            need(not re.search(r'\b(ERROR|UNKNOWN|failed|fallback|disabled)\b',v,re.I),'stock opening error: '+v)
            if r.accept(v,kind):break
            need(v.startswith(('MESSAGE ','INFO ')),'unexpected opening line: '+v);lines.append(v)
        if kind=='about':need(v.startswith(STOCK),'unrecognized stock ABOUT')
        b=dict(cmd=cmds,lines=lines,answer=v,expect=kind);self.blocks.append(b);self.emit(dict(t='opening-block',data=b))
        if kind=='xy':self.w.ready(end)
        return lines,v
def negotiate(seat,paths,emit,cpu):
    s=r.Opening('rif')
    with process('candidate-opening',paths['opening'],[seat],emit,cpu) as pb,process('rapfi-opening',paths['rapfi'],[],emit,cpu) as sb:
        io=OpeningWire(sb,emit);p=Wire(pb)
        r.generic_setup(io,now()+15000*NS)
        for step in range(5):
            lo=now();end=lo+500*NS;stage=s.stage;a=s.actor;req=r.c.profile_input(s)
            emit(dict(t='phase-begin',stage=stage,actor=a,request=req,clock=lo))
            if a==seat:
                p.send(req,end);ans=json.loads(p.line(end));r.c.dispatch(s,a,ans)
            else:
                ans=r.external(s,io,end);r.apply(s,a,ans)
            hi=now();need(0<hi-lo<=500*NS,'RIF action timed out')
            emit(dict(t='phase-result',stage=stage,actor=a,answer=ans,clock=hi,ns=hi-lo))
    need(s.stage=='complete' and len(s.board)==6,'partial RIF handoff')
    emit(dict(t='handoff',history=s.board,black=s.black,white=s.white,events=s.events))
    return s
class Placer(Actor):
    def setup(self):
        end=now()+15_000*NS
        self.send('START 15',end);need(self.get(end)=='OK','start')
        self.ready(end);self.send('\n'.join(['INFO '+v for v in OPTIONS]+[r.WARM]),end)
        ans=self.get(end);need(ans in ('6,7','11,7'),'generic warmup');self.ready(end)
        self.send(('YXHASHCLEAR\n' if self.side=='rapfi' else '')+'RESTART',end)
        need(self.get(end)=='OK','reset');self.ready(end)
        self.emit(dict(t='placement-setup',actor=self.side,options=OPTIONS,warm=ans))
def place(grid,x,y,c):
    val=classify(grid,x,y,c)
    need(val in ('legal','win',*FOUL) and not (c==2 and val in FOUL),'illegal occupied, malformed, or out-of-board answer')
    grid[y][x]=c
    winner=(c if val=='win' else 2 if val in FOUL else 0 if all(all(row) for row in grid) else None)
    return val,winner
def cmd(h,c,first):
    if not first:return 'TURN '+str(h[-1][0])+','+str(h[-1][1])
    return r.native.packboard(tuple((x,y) for x,y,k in h),c,'BOARD')
def run_game(slot,paths,emit,cpu=CPU):
    seat=slot['candidate_seat'];s=negotiate(seat,paths,emit,cpu);h=list(s.board);grid=[[0]*15 for _ in range(15)]
    for x,y,c in h:need(place(grid,x,y,c)==('legal',None),'illegal terminal opening')
    black='candidate' if s.black==seat else 'rapfi'
    players={};neural=set();seen=set()
    def log(z):
        if z.get('t')=='wire' and z.get('actor')=='rapfi' and z.get('phase')=='setup' and z.get('kind')=='info':neural.add(z['text'])
        emit(z)
    with contextlib.ExitStack() as stack:
        for side in NAMES:
            b=stack.enter_context(process(side+'-placement',paths[side],[],emit,cpu))
            a=players[side]=Placer(b,side,log);a.setup()
        need(r.EXPECTED<=neural,'did not verify both Renju networks, config, and TT reset')
        while len(h)<225:
            c=1+len(h)%2;actor=black if c==1 else next(k for k in NAMES if k!=black)
            xy=players[actor].decide(len(h)+1,cmd(h,c,actor not in seen),'','');seen.add(actor)
            result,winner=place(grid,*xy,c);h.append((*xy,c))
            emit(dict(t='admitted',actor=actor,ply=len(h),side=c,xy=xy,result=result))
            if winner is not None:break
    need(winner is not None,'missing terminal');return dict(winner=winner,reason=result if winner else 'full',plies=len(h),candidate_color=1 if black=='candidate' else 2)

def winray(h,x,y,c):
    stones={(a,b) for a,b,k in h if k==c}
    for dx,dy in [(1,0),(0,1),(1,1),(1,-1)]:
        count=1
        for d in [1,-1]:
            a,b=x+d*dx,y+d*dy
            while (a,b) in stones:count+=1;a+=d*dx;b+=d*dy
        if count==5 or (c==2 and count>5):return True
    return False
def audit_complete(rows,slot,cpu=CPU):
    by=lambda t:[z for z in rows if z['t']==t]
    need(by('spawn')==[dict(t='spawn',role=role,affinity=[cpu]) for role in ['candidate-opening','rapfi-opening','candidate-placement','rapfi-placement']],'wrong engine lifecycle or CPU')
    need(by('exit')==[dict(t='exit',role=role,rc=0) for role in ['rapfi-opening','candidate-opening','rapfi-placement','candidate-placement']],'bad exits')
    ordered=lambda p,q: rows.index(p)<rows.index(q)
    beg=by('phase-begin');fin=by('phase-result')
    need(len(beg)==len(fin)==5 and all(ordered(a,b) for a,b in zip(beg,fin)) and all(ordered(fin[i],beg[i+1]) for i in range(4)),'misordered opening clocks')
    first=rows.index(beg[0])
    def blocks(span):return [z['data'] for z in span if z['t']=='opening-block']
    warm=blocks(rows[:first]);io=r.Replay(warm);r.generic_setup(io,None);need(next(io.left,None) is None,'extra before first decision')
    covered=len(warm)
    need([q['cmd'] for q in by('opening-send')]==[q['data']['cmd'] for q in by('opening-block')],'missing/extra opening command')
    need(all(z['data']['answer'].startswith(STOCK) for z in by('opening-block') if z['data']['expect']=='about'),'stock opener identity')
    fences=[z['data'] for z in by('opening-fence') if z['data']['kind']=='ready']
    need(len(fences)==sum(z['data']['expect']=='xy' for z in by('opening-block')) and all(1<=v['seen']<=v['sent'] for v in fences),'unfenced opening search')
    s=r.Opening('rif');seat=slot['candidate_seat'];beg=by('phase-begin');fin=by('phase-result')
    need(len(beg)==len(fin)==5,'incomplete opening');last=-1
    for a,b in zip(beg,fin):
        who=s.actor
        need(a['actor']==b['actor']==who and a['stage']==b['stage']==s.stage and a['request']==r.c.profile_input(s),'opening actor/history')
        need(last<=a['clock']<b['clock'] and 0<b['clock']-a['clock']==b['ns']<=500*NS,'bad opening clock');last=b['clock']
        span=rows[rows.index(a)+1:rows.index(b)];localblocks=blocks(span);covered+=len(localblocks)
        need([q['cmd'] for q in span if q['t']=='opening-send']==[q['cmd'] for q in localblocks],'opening-specific request outside clock')
        io=r.Replay(localblocks);ans=b['answer']
        if who==seat:
            h=tuple(r.c.cell((x,y)) for x,y,_ in s.board)
            work={'triplet':(314808,274560),'swap3':(12108,10560),'place4':(12108,10560),'propose':(1981,1760),'choose':(440,440)}[s.stage]
            need((ans['static_evals'],ans['sixth_leaves'])==work,'wrong opening work counters')
            need(norm(r.oracle.expected(s.stage,h,tuple(map(r.c.cell,s.proposals))))==ans['branches'],'wrong opening policy scores')
            r.c.dispatch(s,who,ans)
        else:
            ans2=r.external(s,io,None);need(norm(ans2)==ans,'opening search evidence mismatch');r.apply(s,who,ans2)
        need(next(io.left,None) is None,'unconsumed per-phase stock data')
    need(covered==len(by('opening-block')) and s.stage=='complete','off-clock opening-specific computation')
    hand=by('handoff');need(len(hand)==1 and norm(hand[0])==norm(dict(t='handoff',history=s.board,black=s.black,white=s.white,events=s.events)),'wrong selected position or swap')
    spawn=by('spawn');exits=by('exit')
    need(ordered(fin[-1],exits[0]) and ordered(exits[1],hand[0]) and ordered(hand[0],spawn[2]),'opening process was not discarded before placement')
    need([z['actor'] for z in by('placement-setup')]==list(NAMES) and all(q['options']==OPTIONS and q['warm'] in ('6,7','11,7') for q in by('placement-setup')),'wrong reset/options')
    nset={z['text'] for z in by('wire') if (z['phase'],z['actor'],z['kind'])==('setup','rapfi','info')}
    need(r.EXPECTED<=nset,'missing Renju setup')
    h=list(s.board);grid=[[0]*15 for _ in range(15)];seen=set();winner=None;result=None
    for x,y,c in h:
        need(classify(grid,x,y,c)=='legal','bad negotiated history');grid[y][x]=c
    black='candidate' if seat==s.black else 'rapfi'
    moves=by('admitted');beg=by('turn-begin');issues=by('issue');replies=by('move-reply');fin=by('turn-end')
    need(len(moves)==len(beg)==len(issues)==len(replies)==len(fin) and not by('turn-error'),'incomplete or duplicate turns')
    for m,a,i,b,f in zip(moves,beg,issues,replies,fin):
        ply=len(h)+1;c=1+len(h)%2;actor=black if c==1 else next(k for k in NAMES if k!=black)
        need(winner is None and all(z['actor']==actor and z['ply']==ply for z in (m,a,i,b,f)) and m['side']==c,'wrong side/ply/post-terminal')
        # Decode the actual first mailbox input independently, not from cmd().
        if actor not in seen:
            fields=a['command'].splitlines()
            need(fields[0]=='BOARD' and fields[-1]=='DONE','missing handoff/relative BOARD')
            stones=[list(map(int,line.split(','))) for line in fields[1:-1]]
            need(stones==[[x,y,1 if k==c else 2] for x,y,k in h],'selected/relative position lost')
        else:need(a['command']=='TURN %d,%d'%h[-1][:2],'wrong incremental move')
        seen.add(actor);need(a['prepare']==a['restore']=='','leaked opening mask')
        x,y=m['xy'];need(type(x)is int and type(y)is int and 0<=x<15 and 0<=y<15 and b['answer']==f'{x},{y}','wrong output')
        need(last<=a['clock']<=i['clock']<=b['clock']<=f['clock'] and 0<f['ns']==f['clock']-a['clock']<=500*NS and 1<=i['ms']<=420,'out-of-order/overtime transaction');last=f['clock']
        ws=[z for z in by('wire') if z['phase']=='turn' and z['ply']==ply and z['kind']=='ready']
        need(len(ws)==2 and all(z['actor']==actor and 1<=z['seen']<=z['sent'] and (bool(re.fullmatch(r'MESSAGE Transposition table full: [0-9]{1,3}\.[0-9]%',z.get('hashusage',''))) if actor=='rapfi' else z.get('reply')=='name="Gomoku baseline", version="0.1"') for z in ws),'unfenced turn')
        tags=[q['t'] if q['t']!='wire' else 'ready' for q in rows if q.get('ply')==ply and (q['t']!='wire' or q.get('kind')=='ready')]
        need(tags==['turn-begin','ready','issue','move-reply','ready','turn-end','admitted'],'misplaced fence')
        result=classify(grid,x,y,c);need(result==m['result'] and result in ('legal','win',*FOUL),'incorrect Renju classification');grid[y][x]=c;h.append((x,y,c))
        won=winray(h,x,y,c);need(won==(result=='win'),'independent terminal ray disagrees')
        winner=c if won else 2 if result in FOUL else 0 if len(h)==225 else None
    need(winner is not None,'game not finished')
    return dict(winner=winner,reason=result if winner else 'full',plies=len(h),candidate_color=1 if black=='candidate' else 2)
def readrows(p):return [json.loads(l) for l in p.read_bytes().splitlines(keepends=True) if l.endswith(b'\n')]
def one_report(p,slot,s):
    z=readrows(p);need(z and z[0]==dict(t='start',scope=s,slot=slot),'wrong fixture')
    if not p.read_bytes().endswith(b'\n') or z[-1]['t']!='finish':return dict(status='unsealed',outcome=None)
    f=z[-1]
    if f['status']=='incomplete':
        need(f['outcome'] is None and f['reason'],'invalid failure');return f
    need(f['status']=='complete','invalid terminal');v=audit_complete(z,slot);need(v==f['outcome'],'wrong outcome');return f
def assetcheck(paths):
    need(hfile(paths['opening'])==r.CAND and hfile(paths['candidate'])==CAND and paths['rapfi'].name==r.ENGINE,'unrecognized engines')
    need(all(hfile(paths['rapfi'].parent/n)==v for n,v in r.OFFICIAL.items()),'wrong release/config/weights')
def once(e,scope,paths):
    m=checked(e,scope);assetcheck(paths)
    need(not list(e.glob('game*')) and not (e/'receipt.json').exists(),'pre-existing games/receipt');save(e/'started.json',dict(scope=scope,utc=utc()))
    os.sched_setaffinity(0,{CPU});need(os.sched_getaffinity(0)=={CPU},'CPU not available')
    files=[];status=[]
    for slot in m['slots']:
        p=e/f"game-{slot['i']}.jsonl";files.append(p)
        with p.open('x') as f:
            def emit(x):f.write(dump(x)+'\n');f.flush()
            emit(dict(t='start',scope=scope,slot=slot))
            try:assetcheck(paths);v=run_game(slot,paths,emit);emit(dict(t='finish',status='complete',outcome=v))
            except Exception as ex:emit(dict(t='finish',status='incomplete',outcome=None,reason=str(ex)))
        try:state=one_report(p,slot,scope)['status']
        except Exception:state='invalid'
        status.append(state)
        if state!='complete':break
    save(e/'receipt.json',dict(scope=scope,states=status+['unstarted']*(2-len(status)),files={p.name:hfile(p) for p in [e/'started.json',*files]}))
    return audit(e,scope)
def audit(e,scope):
    m=checked(e,scope);out=[];files=[]
    for slot in m['slots']:
        p=e/f"game-{slot['i']}.jsonl"
        if not p.exists():out.append(dict(status='unstarted',outcome=None));continue
        need(not out or out[-1]['status']=='complete','slot issued after failure/skip');files.append(p)
        try:out.append(one_report(p,slot,scope))
        except Exception as ex:out.append(dict(status='invalid',outcome=None,reason=str(ex)))
    need(sorted(e.glob('game*'))==files,'unknown evidence file')
    state='staged'
    if (e/'started.json').exists():need(get(e/'started.json')['scope']==scope,'unbound run');state='unsealed'
    else:need(not files and not(e/'receipt.json').exists(),'unexpected fixture')
    if (e/'receipt.json').exists():
        need(get(e/'receipt.json')==dict(scope=scope,states=[z['status'] for z in out],files={p.name:hfile(p) for p in [e/'started.json',*files]}),'receipt mismatch')
        state='complete' if all(v['status']=='complete' for v in out) else 'stopped'
    return dict(state=state,slots=out,scope=scope,qualifies=False)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('stage','run','audit'));p.add_argument('evidence',type=Path);p.add_argument('--scope');p.add_argument('--candidate',type=Path);p.add_argument('--opener',type=Path);p.add_argument('--rapfi-dir',type=Path);a=p.parse_args()
    if a.action=='stage':print(stage(a.evidence))
    elif a.action=='audit':print(json.dumps(audit(a.evidence,a.scope),indent=2))
    else:
        out=once(a.evidence,a.scope,dict(candidate=a.candidate.resolve(),opening=a.opener.resolve(),rapfi=(a.rapfi_dir/r.ENGINE).resolve()));print(json.dumps(out,indent=2));sys.exit(out['state']!='complete')
