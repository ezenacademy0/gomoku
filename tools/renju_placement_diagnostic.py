#!/usr/bin/env python3
"""Two one-shot center-first, fixed-color Renju placement diagnostics; no advanced opening."""
import argparse,contextlib,json,os,platform,re,sys
from pathlib import Path
from types import SimpleNamespace
import development_ladder as common
import match as ref
import renju_referee as judge
from development_ladder import need,pack,sha,obj,write,save,rawrows,now

ENGINE='pbrain-rapfi-linux-clang-avx512vnni'
BLACK='mix9svqrenju_bs15_black.bin.lz4';WHITE='mix9svqrenju_bs15_white.bin.lz4'
OFFICIAL={ENGINE:'b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801',
 'config.toml':'32b9180c91247541d399ceef62906d5ffeb48e34eb5f261612987633820d5d3c',
 BLACK:'7ab8c974c30da07717ce6a504616a62ac8c981500503f0ced0fadefd3f46c5ec',
 WHITE:'a31f318518d3b5630489054d9eb013fd5353c553999640c2bcfd8d95e6fe4e4e',
 'model210901.bin':'2fa08cb15cf240d9533548c3e011b03d46809f6858362e97ee873d0632aa2015',
 'mix9svqfreestyle_bsmix.bin.lz4':'6bc0d1b0ff8e1d857f7f412923cd458f38f1a435087c91ae71fec3676c23ef62',
 'mix9svqstandard_bs15.bin.lz4':'84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d'}
TURN,SETUP=500,15000
WARM='BOARD\n7,7,1\n1,1,2\n8,7,1\n3,1,2\n9,7,1\n1,3,2\n10,7,1\n3,3,2\nDONE'
PRE='MESSAGE mix9svq nnue: load weight from '
EXPECTED={'MESSAGE Load config from "config.toml"','MESSAGE Evaluator set to mix9svq.',PRE+BLACK,PRE+WHITE,'MESSAGE Transposition table cleared.'}
AOPT=['thread_num 1','pondering 0'];BOPT=['strength 100','thread_num 1','pondering 0']
FOUL={'overline','double_four','double_three'}
def pins():return {p.name:sha(p) for p in map(Path,[__file__,common.__file__,ref.__file__,judge.__file__])}
def policy():
    return dict(id='ordinary-renju-placement-500-v1',rule='renju',board=15,opening='empty, Black must actually choose (7,7)',candidate_colors=[1,2],
      games=2,turn_ms=TURN,setup_ms=SETUP,options_A=AOPT,options_B=BOPT,release='250615',protocol_rule=4,pass_allowed=False,
      draw='full board without earlier terminal',opening_negotiation=False,competition='placement diagnostic only; not RIF/Gomocup championship or 20-second acceptance',
      adjudication='Black exact five first; otherwise a verified Black overline, double-four or true double-three wins for White. White five or overline wins. No score on clock, configuration or protocol failure; stop, never retry.')
def stage(a):
    need(platform.system()=='Linux' and a.cpu in os.sched_getaffinity(0),'CPU unavailable')
    data=a.candidate.read_bytes();need(common.hashlib.sha256(data).hexdigest()==a.candidate_sha and re.fullmatch('[a-f0-9]{64}',a.candidate_sha) and a.candidate_sha!=OFFICIAL[ENGINE],'wrong candidate hash')
    incoming={}
    for name,want in OFFICIAL.items():
        d=(a.rapfi_dir/name).read_bytes();need(common.hashlib.sha256(d).hexdigest()==want,'wrong official release file: '+name);incoming[name]=d
    s=a.state;s.mkdir(mode=0o700);e=s/'evidence';e.mkdir();p=s/'private';p.mkdir()
    for role in ['A','B']:(p/role).mkdir()
    ca=p/'A'/'candidate';ca.write_bytes(data);ca.chmod(0o500)
    for name,data in incoming.items():
        q=p/'B'/name;q.write_bytes(data);q.chmod(0o500 if name==ENGINE else 0o400)
    save(e/'manifest.json',dict(policy=policy(),official=OFFICIAL,candidate_sha256=a.candidate_sha,tools=pins(),cpu=a.cpu,host=platform.platform(),cpu_model=next((l.split(':',1)[1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')),'unknown'),created_utc=now()))
    return sha(e/'manifest.json')
def checked(e,sid):
    m=obj(e/'manifest.json');need(sha(e/'manifest.json')==sid and m['policy']==policy() and m['tools']==pins() and m['official']==OFFICIAL,'scope, rules, judge or official hashes changed');return m

def class_at(board,x,y,c):
    if not board and (c,x,y)!=(1,7,7):raise ValueError('first move must be Black at center (7,7)')
    grid=[[0]*15 for _ in range(15)]
    for (u,v),color in board.items():grid[v][u]=color
    return judge.classify(grid,x,y,c)
@contextlib.contextmanager
def instrument(j,paths,fouls):
    # Existing symmetric, measured protocol and Linux child-death handling;
    # only the two empty starts and the Renju-specific referee are specialized.
    with common.instrument(j,paths):
        old=(ref.OPENINGS,ref.placed_outcome,ref.req)
        ref.OPENINGS=((),)
        def placed(board,x,y,c,rule):
            need(rule=='renju','wrong rule')
            result=class_at(board,x,y,c)
            if result in FOUL:
                need(c==1,'forbidden White move');fouls.append((x,y,result));return True
            if result not in ('legal','win'):raise ValueError('invalid placement: '+result)
            return result=='win'
        def req(brain,cmd,ms):
            answer=old[2](brain,cmd,ms)
            if brain.side=='B' and cmd=='RESTART':
                messages=list(brain.info);write(j,{'t':'neural_setup','side':'B','messages':messages})
                if brain.warning or not EXPECTED <= set(messages):raise ref.MatchError('Rapfi setup: both Renju weights, config, evaluator and cleared hash table must be confirmed')
            return answer
        ref.placed_outcome,ref.req=placed,req
        try:yield
        finally:ref.OPENINGS,ref.placed_outcome,ref.req=old

def replay(g,i):
    need(g['id']==i+1 and g['pair']==1 and g['candidate_color']==1+i and g['opening']==[],'fixture mismatch')
    b={};winner=0;foul=None
    for j,stone in enumerate(g['moves']):
        need(isinstance(stone,list) and len(stone)==3 and all(type(n) is int for n in stone),'bad move')
        x,y,ns=stone;c=1+j%2;need(not winner and 0<=x<15 and 0<=y<15 and (x,y) not in b and 0<ns<=TURN*1000000,'invalid/overtime/post-terminal move')
        result=class_at(b,x,y,c);b[x,y]=c
        if result in FOUL:need(c==1,'invalid foul');winner=2;foul=result
        elif result=='win':winner=c
        else:need(result=='legal','illegal placement')
    need(winner==g['winner'] and g.get('foul')==foul,'record disagrees with independent referee')
    if g['status']=='incomplete':
        need(not winner and len(b)<225 and bool(g.get('error')),'false incomplete record');return None
    if g['status']=='draw':need(not winner and len(b)==225,'false draw');return 'draw'
    need(winner and g['status']==('white_foul_win' if foul else 'won'),'incorrect terminal status')
    return 'win' if winner==g['candidate_color'] else 'loss'

def checkgame(p,i):
    rows=rawrows(p);need(rows and rows[0]=={'t':'fixture','id':i+1,'candidate_color':i+1,'opening':[]},'wrong fixture header')
    if rows[-1].get('t')!='record':return None,'no sealed game record; preserve, never replay'
    g=rows[-1]['game'];score=replay(g,i)
    moves=[v for v in rows if v.get('t')=='move']
    need(len(moves)==len(g['moves']),'move journal count mismatch')
    reqs=[(v,rows[n+1]) for n,v in enumerate(rows[:-1]) if v.get('t')=='request']
    need(all(r['side']==n.get('side') and n['t'] in ('reply','request_failure') and r['limit_ms'] in (SETUP,TURN) for r,n in reqs),'invalid protocol pairing')
    played=[t for t in reqs if t[0]['limit_ms']==TURN]
    need(len(played)>=len(moves) and (score is None or len(played)==len(moves)),'timed request mismatch')
    seq=[];seen=set()
    for j,(v,move,(rq,rp)) in enumerate(zip(g['moves'],moves,played)):
        c=1+j%2;role='A' if c==1+i else 'B'
        cmd='BEGIN' if not seq else 'BOARD\n'+''.join(f'{x},{y},{1 if 1+t%2==c else 2}\n' for t,(x,y) in enumerate(seq))+'DONE' if c not in seen else f'TURN {seq[-1][0]},{seq[-1][1]}'
        need(move==dict(t='move',ply=j+1,color=c,xy=v[:2],ns=v[2]) and rq['side']==role and rq['cmd']==cmd and rp.get('reply')==f'{v[0]},{v[1]}' and rp['ns']==v[2],'timed protocol/journal mismatch')
        seq.append(v[:2]);seen.add(c)
    if played or score is not None:
        for role in ('A','B'):
            setup=[(r,n) for r,n in reqs if r['side']==role and r['limit_ms']==SETUP]
            need([r['cmd'] for r,n in setup]==['START 15',WARM,'RESTART'] and [n.get('reply','').upper() for r,n in setup] in (['OK','6,7','OK'],['OK','11,7','OK']) and all(0<n['ns']<=SETUP*1000000 for _,n in setup),'unverified setup')
            expected=['INFO rule 4','INFO timeout_turn 500','INFO timeout_match 0']+['INFO '+t for t in (AOPT if role=='A' else BOPT)]+([] if role=='A' else ['YXHASHCLEAR'])
            need([v['line'] for v in rows if v.get('t')=='info' and v['side']==role]==expected,'incorrect engine settings')
        neural=[v for v in rows if v.get('t')=='neural_setup']
        need(len(neural)==1 and EXPECTED<=set(neural[0]['messages']),'both neural loads not verified')
    if score is None:return None,g['error']
    if sorted((v['side'],v['code']) for v in rows if v.get('t')=='exit')!=[('A',0),('B',0)]:return None,'unclean or missing engine exit'
    return score,None

def run(a):
    s=a.state.resolve();e=s/'evidence';m=checked(e,a.scope)
    paths={'A':s/'private/A/candidate','B':s/'private/B'/ENGINE}
    need(sha(paths['A'])==m['candidate_sha256'] and all(sha(s/'private/B'/n)==d for n,d in OFFICIAL.items()),'staged engine/assets changed')
    need(platform.platform()==m['host'] and m['cpu'] in os.sched_getaffinity(0),'host changed')
    need(not list(e.glob('game-*.jsonl')) and not (e/'receipt.json').exists(),'existing evidence; cannot replay')
    save(e/'started.json',{'scope_sha256':a.scope,'utc':now()});os.sched_setaffinity(0,{m['cpu']});need(os.sched_getaffinity(0)=={m['cpu']},'affinity failed')
    args=SimpleNamespace(rule='renju',turn_ms=TURN,start_ms=SETUP,candidate_cwd=str(paths['A'].parent),opponent_cwd=str(paths['B'].parent),candidate_info=AOPT,opponent_info=BOPT,candidate_hashclear=False,opponent_hashclear=True)
    issue=None
    for i in range(2):
        p=e/f'game-{i+1:02}.jsonl';f=[]
        with p.open('xb') as j:
            write(j,dict(t='fixture',id=i+1,candidate_color=i+1,opening=[]))
            with instrument(j,paths,f):g=ref.play(args,i,[str(paths['A'])],[str(paths['B'])],j)
            if f and g['status']=='won':
                need(len(f)==1 and g['winner']==1 and g['moves'][-1][:2]==list(f[0][:2]),'unverified claimed foul')
                g.update(status='white_foul_win',winner=2,foul=f[0][2])
            g=json.loads(pack(g));replay(g,i);write(j,{'t':'record','game':g})
        _,issue=checkgame(p,i)
        if issue:break
    save(e/'receipt.json',dict(scope_sha256=a.scope,utc=now(),outcome='STOPPED' if issue else 'COMPLETE',files={p.name:sha(p) for p in [e/'started.json']+sorted(e.glob('game-*.jsonl'))}))
    return 2 if issue else 0
def audit(e,sid):
    checked(e,sid);scores=[];issue=None;files=sorted(e.glob('game-*.jsonl'));status='UNSTARTED'
    for i,p in enumerate(files):
        need(not issue and i<2 and p.name==f'game-{i+1:02}.jsonl','unexpected/post-failure fixture')
        result,issue=checkgame(p,i)
        if result:scores.append(result)
    b=e/'started.json';r=e/'receipt.json'
    if b.exists():need(obj(b)['scope_sha256']==sid,'wrong start')
    else:need(not files and not r.exists(),'missing start')
    if r.exists():
        rec=obj(r);status=rec['outcome']
        need(rec['scope_sha256']==sid and rec['files']=={p.name:sha(p) for p in [b]+files} and ((status=='STOPPED' and issue) or (status=='COMPLETE' and len(scores)==2 and not issue)),'wrong receipt')
    elif b.exists():status='UNSEALED';issue=issue or 'no final receipt; do not replay'
    return dict(scope_sha256=sid,status=status,counts={k:scores.count(k) for k in ('win','loss','draw')},scored=len(scores),reason=issue,not_started=list(range(len(files)+1,3)),advanced_opening=False,acceptance=False)
def main():
    ap=argparse.ArgumentParser(description=__doc__);sp=ap.add_subparsers(dest='act',required=True)
    p=sp.add_parser('stage');p.add_argument('--candidate',type=Path,required=True);p.add_argument('--candidate-sha',required=True);p.add_argument('--rapfi-dir',type=Path,required=True);p.add_argument('--state',type=Path,required=True);p.add_argument('--cpu',type=int,required=True)
    p=sp.add_parser('run');p.add_argument('--state',type=Path,required=True);p.add_argument('--scope',required=True)
    p=sp.add_parser('audit');p.add_argument('--evidence',type=Path,required=True);p.add_argument('--scope',required=True)
    a=ap.parse_args()
    if a.act=='stage':print(stage(a));return 0
    if a.act=='run':
        ret=run(a);print(json.dumps(audit(a.state/'evidence',a.scope),indent=2));return ret
    print(json.dumps(audit(a.evidence,a.scope),indent=2));return 0
if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,OSError,KeyError,TypeError,IndexError) as e:print('refused:',e,file=sys.stderr);sys.exit(2)
