#!/usr/bin/env python3
"""One sealed eight-game candidate A/B screen; no Rapfi and no automatic replay."""
import argparse,contextlib,ctypes,datetime,hashlib,json,os,platform,re,signal,subprocess,sys,time
from pathlib import Path
from types import SimpleNamespace
import match as ref

OPEN=(((7,7),(9,8),(6,8),(7,5)),((7,7),(9,7),(6,9),(8,5)),
      ((7,7),(9,9),(8,6),(5,8)),((7,7),(10,8),(7,9),(8,6)))
TURN,SETUP=200,15000
OPTIONS=['thread_num 1','pondering 0']
def need(ok,msg):
    if not ok:raise ValueError(msg)
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def pack(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def obj(p):return json.loads(p.read_bytes())
def rawrows(p):
    data=p.read_bytes();need(not data or data.endswith(b'\n'),'torn evidence: '+p.name)
    return [json.loads(v) for v in data.splitlines()]
def write(f,v):
    f.write(pack(v));f.flush();os.fsync(f.fileno())
def save(p,v):
    with p.open('xb') as f:write(f,v)
def policy():
    return dict(protocol='paired-AB-standard-v1',purpose='development screen only; no Rapfi, Elo or acceptance',size=15,rule='standard',turn_ms=TURN,setup_ms=SETUP,options=OPTIONS,
                pairs=[[list(p) for p in opening] for opening in OPEN],A_colors=[1,2]*4,threshold='8 scored AND points_A>=6 AND pairs_won_A>=3',on_any_failure='stop, no score for incomplete games, no replay',warmup='symmetric START, tactical BOARD, RESTART; fresh processes each game')
def codepins():
    return {'ladder_sha256':sha(Path(__file__)),'match_sha256':sha(Path(ref.__file__))}
def stage(a):
    need(platform.system()=='Linux' and a.cpu in os.sched_getaffinity(0),'unavailable required CPU')
    need(a.a_sha!=a.b_sha,'require different version fingerprints')
    blobs={}
    for name,path,want in [('A',a.a,a.a_sha),('B',a.b,a.b_sha)]:
        data=path.read_bytes();need(re.fullmatch('[a-f0-9]{64}',want) and hashlib.sha256(data).hexdigest()==want,'wrong '+name+' binary hash');blobs[name]=data
    s=a.state;s.mkdir(mode=0o700,exist_ok=False);e=s/'evidence';e.mkdir();(s/'private').mkdir()
    for name,data in blobs.items():
        d=s/'private'/name;d.mkdir();b=d/'engine';b.write_bytes(data);b.chmod(0o500)
    save(e/'manifest.json',dict(policy=policy(),**codepins(),A_sha256=a.a_sha,B_sha256=a.b_sha,cpu=a.cpu,platform=platform.platform(),
                                cpu_model=next((l.split(':',1)[1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')),'unknown'),created_utc=now()))
    print(sha(e/'manifest.json'))

def independent(g,i):
    """Replay against independent enumeration of exact windows, not ref.wins()."""
    need(g['id']==i+1 and g['pair']==i//2+1 and g['candidate_color']==1+i%2 and g['opening']==policy()['pairs'][i//2],'fixture/colors changed')
    board={};winner=0;opening=g['opening']
    for j,v in enumerate(opening+g['moves']):
        if j<len(opening):x,y=v
        else:
            x,y,ns=v;need(type(ns)==int and 0<ns<=TURN*1_000_000,'clock exceeded')
        need(type(x)==int and type(y)==int and 0<=x<15 and 0<=y<15 and (x,y) not in board and not winner,'illegal/post-terminal coordinate')
        side=1+j%2;board[x,y]=side
        for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
            for k in range(5):
                a=x-k*dx;b=y-k*dy
                if board.get((a-dx,b-dy))!=side and board.get((a+5*dx,b+5*dy))!=side and all(board.get((a+t*dx,b+t*dy))==side for t in range(5)):winner=side
    need(type(g['winner'])==int and winner==g['winner'],'wrong on-board winner')
    if g['status']=='incomplete':
        need(not winner and len(board)<225,'terminal prefix cannot be discarded');return None
    if g['status']=='draw':need(len(board)==225 and not winner,'false draw');return .5
    need(g['status']=='won' and winner,'missing exact five')
    return float(winner==g['candidate_color'])

def summarize(scores,completed=False):
    pairs=[sum(scores[j:j+2]) for j in range(0,len(scores)-1,2)]
    full=completed and len(scores)==8
    return dict(scored=len(scores),wins_A=scores.count(1.),draws=scores.count(.5),losses_A=scores.count(0.),
                points_A=sum(scores),completed_pair_points_A=pairs,pairs_won_A=sum(p>1 for p in pairs),
                gate=('PASS' if sum(scores)>=6 and sum(p>1 for p in pairs)>=3 else 'NOT_MET') if full else 'NO_DECISION')

def pdeath(expected):
    libc=ctypes.CDLL(None,use_errno=True)
    if libc.prctl(1,signal.SIGKILL,0,0,0)!=0 or os.getppid()!=expected:os._exit(125)

@contextlib.contextmanager
def instrument(j,paths):
    old=[ref.Brain,ref.req,ref.subprocess,ref.OPENINGS,ref.jsonline]
    class Proxy:
        def __getattr__(self,k):return getattr(subprocess,k)
        def Popen(self,*a,**kw):
            parent=os.getpid();kw.update(env={'PATH':os.defpath,'LANG':'C','LC_ALL':'C','OMP_NUM_THREADS':'1'},preexec_fn=lambda:pdeath(parent))
            return subprocess.Popen(*a,**kw)
    class Brain(old[0]):
        def __init__(self,argv,cwd):
            self.side='A' if argv==[str(paths['A'])] else 'B';super().__init__(argv,cwd)
        def send(self,cmd):
            if cmd.startswith('INFO ') or cmd=='YXHASHCLEAR':write(j,{'t':'info','side':self.side,'line':cmd})
            super().send(cmd)
        def close(self):
            try:super().close()
            finally:write(j,{'t':'exit','side':self.side,'code':self.p.poll()})
    def req(brain,cmd,ms):
        write(j,{'t':'request','side':brain.side,'cmd':cmd,'limit_ms':ms})
        started=time.monotonic_ns()
        try:r,ns=old[1](brain,cmd,ms)
        except Exception as ex:
            write(j,{'t':'request_failure','side':brain.side,'error':str(ex),'observed_ns':time.monotonic_ns()-started});raise
        write(j,{'t':'reply','side':brain.side,'reply':r,'ns':ns});return r,ns
    ref.Brain,ref.req,ref.subprocess,ref.OPENINGS=Brain,req,Proxy(),OPEN
    ref.jsonline=lambda f,v:write(f,{'t':'move',**v})
    try:yield
    finally:ref.Brain,ref.req,ref.subprocess,ref.OPENINGS,ref.jsonline=old

def checked(e,sid):
    m=obj(e/'manifest.json');need(sha(e/'manifest.json')==sid and m['policy']==policy(),'wrong scope or schedule')
    need(all(m.get(k)==v for k,v in codepins().items()),'wrong ladder or referee revision')
    need(m['A_sha256']!=m['B_sha256'] and all(re.fullmatch('[a-f0-9]{64}',m[x+'_sha256']) for x in ('A','B')),'invalid binary identities')
    return m
def gamefiles(e):return sorted(e.glob('game-*.jsonl'))
def run(a):
    s=a.state.resolve();e=s/'evidence';m=checked(e,a.scope)
    paths={r:s/'private'/r/'engine' for r in ('A','B')}
    for r,p in paths.items():need(sha(p)==m[r+'_sha256'],'staged binary changed')
    need(platform.platform()==m['platform'] and m['cpu'] in os.sched_getaffinity(0),'host or CPU mismatch')
    need(not gamefiles(e) and not (e/'receipt.json').exists(),'scope has existing evidence; no replay')
    save(e/'started.json',{'scope_sha256':a.scope,'utc':now()}) # exclusive: concurrent/second launch fails
    os.sched_setaffinity(0,{m['cpu']});need(os.sched_getaffinity(0)=={m['cpu']},'could not pin CPU')
    args=SimpleNamespace(rule='standard',turn_ms=TURN,start_ms=SETUP,candidate_cwd=str(paths['A'].parent),opponent_cwd=str(paths['B'].parent),
                         candidate_info=OPTIONS,opponent_info=OPTIONS,candidate_hashclear=False,opponent_hashclear=False)
    failed=False
    for i in range(8):
        with (e/f'game-{i+1:02}.jsonl').open('xb') as j:
            write(j,{'t':'fixture','id':i+1,'A_color':1+i%2,'opening':OPEN[i//2]})
            with instrument(j,paths):
                g=ref.play(args,i,[str(paths['A'])],[str(paths['B'])],j)
            g=json.loads(pack(g));independent(g,i);write(j,{'t':'record','game':g});failed=g['status']=='incomplete'
        # Verification failures also stop; an absent receipt cannot pass.
        _,issue=checkgame(gamefiles(e)[-1],i);failed=failed or bool(issue)
        if failed:break
    save(e/'receipt.json',{'scope_sha256':a.scope,'utc':now(),'outcome':'STOPPED' if failed else 'COMPLETE','files':{p.name:sha(p) for p in [e/'started.json']+gamefiles(e)}})
    print(json.dumps(audit(e,a.scope),sort_keys=True));return 2 if failed else 0

def checkgame(p,i):
    rows=rawrows(p)
    need(rows and rows[0]=={'t':'fixture','id':i+1,'A_color':1+i%2,'opening':policy()['pairs'][i//2]},'wrong fixture header')
    if rows[-1].get('t')!='record':return None,'unsealed fixture; retained, do not replay'
    g=rows[-1]['game'];score=independent(g,i)
    moves=[r for r in rows if r.get('t')=='move']
    seq=[list(x) for x in OPEN[i//2]];need(len(moves)==len(g['moves']),'journal/record count mismatch')
    for j,(r,q) in enumerate(zip(moves,g['moves'])):
        need(r=={'t':'move','ply':len(seq)+1,'color':1+len(seq)%2,'xy':q[:2],'ns':q[2]},'journal/record move mismatch');seq.append(q[:2])
    # Validate the successful *timed* logical requests as well: actor, clock, reconstructed
    # Gomocup BOARD/TURN command, exact response, and actual measured elapsed time.
    requests=[(r,rows[n+1]) for n,r in enumerate(rows[:-1]) if r.get('t')=='request']
    need(all(next_.get('t') in ('reply','request_failure') and next_['side']==r['side'] for r,next_ in requests),'missing protocol response')
    timed=[(r,n) for r,n in requests if r['limit_ms']==TURN]
    need(len(timed)>=len(moves) and (score is None or len(timed)==len(moves)),'unexpected timed requests')
    seen=set();board=list(OPEN[i//2])
    for (req,rep),q in zip(timed,g['moves']):
        c=1+len(board)%2;actor='A' if c==g['candidate_color'] else 'B'
        cmd=('BOARD\n'+''.join(f'{x},{y},{1 if 1+t%2==c else 2}\n' for t,(x,y) in enumerate(board))+'DONE') if c not in seen else f'TURN {board[-1][0]},{board[-1][1]}'
        need(req['side']==actor and req['cmd']==cmd and rep.get('reply')==f'{q[0]},{q[1]}' and rep['ns']==q[2],'timed protocol/journal mismatch')
        seen.add(c);board.append(tuple(q[:2]))
    if score is not None:
        for role in ('A','B'):
            setup=[(r,n) for r,n in requests if r['side']==role and r['limit_ms']==SETUP]
            warm='BOARD\n7,7,1\n1,1,2\n8,7,1\n3,1,2\n9,7,1\n1,3,2\n10,7,1\n3,3,2\nDONE'
            need([r['cmd'] for r,_ in setup]==['START 15',warm,'RESTART'] and
                 [n.get('reply','').upper() for _,n in setup] in (['OK','6,7','OK'],['OK','11,7','OK']) and
                 all(0<n['ns']<=SETUP*1_000_000 for _,n in setup),'unverified warmup')
            need([r['line'] for r in rows if r.get('t')=='info' and r['side']==role]==['INFO rule 1',f'INFO timeout_turn {TURN}','INFO timeout_match 0']+['INFO '+x for x in OPTIONS], 'engine options differ')
    if score is None:
        need(bool(g.get('error')),'missing failure reason');return None,g['error']
    exits=[(r['side'],r['code']) for r in rows if r.get('t')=='exit']
    if sorted(exits)!=[('A',0),('B',0)]:return None,'unclean/missing engine exit'
    return score,None
def audit(e,sid):
    m=checked(e,sid);fs=gamefiles(e);scores=[];why=None;status='UNSTARTED'
    for i,p in enumerate(fs):
        need(not why and i<8 and p.name==f'game-{i+1:02}.jsonl','duplicate/skipped/post-failure fixture')
        score,why=checkgame(p,i)
        if score is not None:scores.append(score)
    begun=e/'started.json';rc=e/'receipt.json'
    if begun.exists():need(obj(begun)['scope_sha256']==sid,'wrong start marker')
    else:need(not fs and not rc.exists(),'evidence without start marker')
    if rc.exists():
        receipt=obj(rc);need(receipt['scope_sha256']==sid and receipt['files']=={p.name:sha(p) for p in [begun]+fs},'evidence digest changed')
        status=receipt['outcome'];need((status=='STOPPED' and bool(why)) or (status=='COMPLETE' and len(scores)==8 and not why),'receipt inconsistent')
    elif begun.exists():status='UNSEALED';why=why or 'no final receipt; in progress or interrupted; do not replay'
    return dict(**summarize(scores,status=='COMPLETE'),scope_sha256=sid,status=status,reason=why,
                fixtures_with_evidence=len(fs),not_started=list(range(len(fs)+1,9)),rapfi_acceptance=False)
def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='action',required=True)
    s=sub.add_parser('stage');s.add_argument('--state',type=Path,required=True);s.add_argument('--cpu',type=int,required=True)
    for x in ['a','b']:
        s.add_argument('--'+x,type=Path,required=True);s.add_argument('--'+x+'-sha',required=True)
    r=sub.add_parser('run');r.add_argument('--state',type=Path,required=True);r.add_argument('--scope',required=True)
    q=sub.add_parser('audit');q.add_argument('--evidence',type=Path,required=True);q.add_argument('--scope',required=True)
    a=parser.parse_args()
    if a.action=='stage':stage(a);return 0
    if a.action=='run':return run(a)
    print(json.dumps(audit(a.evidence,a.scope),indent=2));return 0
if __name__=='__main__':
    try:sys.exit(main())
    except (OSError,ValueError,KeyError,IndexError,TypeError) as e:
        print('refused:',e,file=sys.stderr);sys.exit(2)
