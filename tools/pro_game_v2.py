"""Pro/Long Pro diagnostic v2. Stage then run once only under separate authorization."""
import argparse,datetime,hashlib,json,os,pathlib,re,secrets,sys
from match import Brain
from pro_match import PIN,RAPFI_EXE_HASH,WARM,mask,verify_bundle
from pro_opening import ProReferee
from rapfi_wire_sync import NS,Wire,WireError,need,now
P=pathlib.Path
PLAN=[(v,c) for v in ('pro','long-pro') for c in (1,2)]
PROFILE=dict(kind='pro-full-diagnostic-v2',hard_ms=500,nominal_cap_ms=420,reserve_ms=45,setup_ms=15000,
             board=15,base='standard exact-five',rules={'pro':3,'long-pro':4},cpu=3,threads=1,ponder=0,strength=100,
             slots=PLAN,stop_on_any_failure=True,qualification=False)
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'))
def h(data):return hashlib.sha256(data).hexdigest()
def sha(p):return h(p.read_bytes())
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def put(f,x):f.write(pack(x)+'\n');f.flush()
def save(p,x):
    with p.open('x') as f:put(f,x)
def code():
    return {n:sha(P(__file__).with_name(n)) for n in ('pro_game_v2.py','rapfi_wire_sync.py','pro_match.py','pro_opening.py','match.py')}
def slots(seed):
    return [dict(number=i+1,variant=v,side=c,id=h(f'pro-v2:{seed}:{v}:{c}'.encode())) for i,(v,c) in enumerate(PLAN)]
def stage(e,candidate):
    need(bool(re.fullmatch('[a-f0-9]{64}',candidate)) and candidate!=RAPFI_EXE_HASH,'bad candidate SHA')
    seed=secrets.token_hex(24);e.mkdir()
    save(e/'manifest.json',dict(policy=PROFILE,seed=seed,slots=slots(seed),candidate=candidate,opponent=RAPFI_EXE_HASH,assets=PIN,code=code(),utc=utc()))
    return sha(e/'manifest.json')
def checked(e,s):
    m=json.loads((e/'manifest.json').read_text())
    need(sha(e/'manifest.json')==s and pack(m['policy'])==pack(PROFILE) and m['opponent']==RAPFI_EXE_HASH and m['assets']==PIN and
         m['slots']==slots(m['seed']) and m['code']==code(),'wrong scope, schedule or code')
    return m
class Actor(Wire):
    def __init__(self,b,side,emit):
        self.side=side;self.phase='setup';self.ply=0;self.emit=emit
        super().__init__(b,lambda z:emit(dict(t='wire',actor=side,phase=self.phase,ply=self.ply,**z)))
    def ready(self,end):
        if self.side=='rapfi':return super().ready(end)
        # The project candidate's command loop is synchronous. Never retransmit.
        self.send('ABOUT',end);reply=self.get(end)
        need(reply=='name="Gomoku baseline", version="0.1"','wrong/missing candidate idle acknowledgement')
        self.log(dict(kind='ready',sent=1,seen=1,reply=reply))
    def setup(self,v):
        end=now()+PROFILE['setup_ms']*NS
        self.send('START 15',end);need(self.get(end)=='OK','START failed')
        options=['rule 1','strength 100','thread_num 1','pondering 0','timeout_match 0','timeout_turn 420']
        self.ready(end)
        self.send('\n'.join(['INFO '+z for z in options]+[WARM]),end);ans=self.get(end)
        need(ans in ('6,7','11,7'),'neutral setup/warm failed');self.ready(end)
        self.send(('YXHASHCLEAR\n' if self.side=='rapfi' else '')+'RESTART',end);need(self.get(end)=='OK','reset failed')
        self.ready(end)
        mode='PRO' if v=='pro' else 'LONGPRO'
        if self.side=='candidate':
            self.send('INFO opening '+mode.lower()+'\nYXOPENINGINFO',end)
            need(self.get(end)=='OPENING '+mode,'opening capability unavailable')
        self.emit(dict(t='setup',actor=self.side,mode=mode if self.side=='candidate' else None,warm=ans,options=options))
    def decide(self,ply,cmd,pre,post):
        need(not self.broken,'discarded process cannot be used')
        begin=now();end=begin+PROFILE['hard_ms']*NS;self.ply=ply;self.phase='turn';issued=False
        try:
            self.emit(dict(t='turn-begin',actor=self.side,ply=ply,clock=begin,command=cmd,prepare=pre,restore=post))
            self.ready(end)
            ms=min(PROFILE['nominal_cap_ms'],(end-now())//NS-PROFILE['reserve_ms']);need(ms>=1,'no remaining search budget')
            self.emit(dict(t='issue',ply=ply,actor=self.side,clock=now(),ms=ms));issued=True
            self.send(f'INFO timeout_turn {ms}\n'+(pre+'\n' if pre else '')+cmd,end)
            ans=self.get(end);need(ans is not None,'move reply exceeded the whole-turn deadline');need(re.fullmatch(r'(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])',ans),'invalid move reply '+repr(ans))
            self.emit(dict(t='move-reply',ply=ply,actor=self.side,answer=ans,clock=now()))
            self.ready(end)
            if post:
                self.send(post+'\nABOUT',end);need(self.identity_line(self.get(end)),'mask restoration not acknowledged')
                self.emit(dict(t='restore-ack',ply=ply,actor=self.side,clock=now()))
            finish=now();need(finish<=end,'hard turn deadline')
            self.emit(dict(t='turn-end',ply=ply,actor=self.side,ns=finish-begin,clock=finish))
            return tuple(map(int,ans.split(',')))
        except Exception as ex:
            self.broken=True;self.emit(dict(t='turn-error',ply=ply,actor=self.side,issued=issued,reason=str(ex),ns=now()-begin));raise

def request(hist,c,v,actor,initial):
    if not hist:cmd='BEGIN'
    elif initial:cmd='BOARD\n'+'\n'.join(f'{x},{y},{1 if k==c else 2}' for x,y,k in hist)+'\nDONE'
    else:cmd=f'TURN {hist[-1][0]},{hist[-1][1]}'
    restricted=len(hist)==2 and actor=='rapfi'
    return cmd,('INFO caution_factor 5\n'+mask(v) if restricted else ''),('YXBLOCKRESET\nINFO caution_factor 3' if restricted else '')
def adjudicate(v,history):
    r=ProReferee(v)
    for x,y,c in history:r.play(x,y,c)
    return r.winner
def game(slot,actors,emit):
    v,candidate=slot['variant'],slot['side'];r=ProReferee(v);seen=set()
    while not r.done:
        c=r.turn;ply=len(r.history)+1;side='candidate' if c==candidate else 'rapfi'
        args=request(r.history,c,v,side,side not in seen);seen.add(side)
        x,y=actors[side].decide(ply,*args);r.play(x,y,c);emit(dict(t='admitted',ply=ply,actor=side,color=c,xy=[x,y]))
    return dict(winner=r.winner,plies=len(r.history),outcome='draw' if not r.winner else 'candidate_win' if r.winner==candidate else 'candidate_loss')
def activity(f,slot,scope,paths,m,check_bundle):
    emit=lambda z:put(f,z)
    emit(dict(t='start',scope=scope,slot=slot,utc=utc(),clock=now()));brains={};out=None;reason=None;neural=[];exits={}
    def logged(z):
        if z.get('actor')=='rapfi' and z.get('phase')=='setup' and z.get('kind')=='info':neural.append(z['text'])
        emit(z)
    try:
        need(sha(paths['candidate'])==m['candidate'] and sha(paths['rapfi'])==m['opponent'] and check_bundle(paths['rapfi'])==m['assets'],'engine or assets changed before slot')
        actors={}
        for side,p in paths.items():
            b=brains[side]=Brain([str(p)],str(p.parent))
            cpu=sorted(os.sched_getaffinity(b.p.pid));emit(dict(t='spawn',actor=side,affinity=cpu,binary=sha(p)));need(cpu==[3],'wrong affinity')
            a=actors[side]=Actor(b,side,logged);a.setup(slot['variant'])
        need('MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4' in neural,'standard NNUE not confirmed')
        out=game(slot,actors,emit)
    except Exception as ex:reason=str(ex)
    finally:
        for side,b in brains.items():
            try:b.close();exits[side]=b.p.returncode
            except Exception as ex:reason=str(ex);exits[side]=None
            emit(dict(t='exit',actor=side,rc=exits[side]))
    if exits!={'candidate':0,'rapfi':0}:reason=reason or 'unclean exit'
    emit(dict(t='finish',id=slot['id'],status='incomplete' if reason or not out else 'complete',
        winner=None if reason or not out else out['winner'],outcome=None if reason or not out else out['outcome'],reason=reason,utc=utc(),clock=now()))
def independent(v,hist): # Independent line sweep grouped by geometric axes, no ProReferee.
    b={};winner=None
    for i,(x,y,c) in enumerate(hist):
        need(winner is None and type(x)is int and type(y)is int and c==1+i%2 and 0<=x<15 and 0<=y<15 and (x,y) not in b,'illegal or post-terminal history')
        dist=max(abs(x-7),abs(y-7));need((i!=0 or dist==0) and (i!=2 or dist>=(3 if v=='pro' else 4)),'opening violation')
        b[x,y]=c
        for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
            a,b0=x,y
            while b.get((a-dx,b0-dy))==c:a-=dx;b0-=dy
            length=0
            while b.get((a,b0))==c:length+=1;a+=dx;b0+=dy
            if length==5:winner=c
        if winner is None and len(b)==225:winner=0
    return winner
def audit_slot(p,slot,scope,m):
    raw=p.read_bytes();z=[json.loads(x) for x in raw.splitlines(keepends=True) if x.endswith(b'\n')]
    need(z and z[0]['t']=='start' and z[0]['scope']==scope and z[0]['slot']==slot,'invalid fixture start');v=slot['variant'];first=set()
    a=[r for r in z if r['t']=='admitted'];hist=[];by=[r for r in z if r['t']=='turn-begin']
    for i,r in enumerate(a):
        c=1+i%2;s='candidate' if c==slot['side'] else 'rapfi';ply=i+1
        need(r['ply']==ply and r['actor']==s and r['color']==c,'wrong admitted actor')
        b=by[i];cmd,pre,post=request(hist,c,v,s,s not in first);first.add(s)
        need((b['ply'],b['actor'],b['command'],b['prepare'],b['restore'])==(ply,s,cmd,pre,post),'wrong command')
        group=[q for q in z if q.get('ply')==ply]
        need(all(q.get('actor')==s for q in group),'cross-actor journal')
        ts=[q['t'] if q['t']!='wire' else q.get('kind') for q in group if q['t']!='wire' or q.get('kind')=='ready']
        expected=['turn-begin','ready','issue','move-reply','ready']+(['restore-ack'] if post else [])+['turn-end','admitted']
        need(ts==expected,'missing readiness, duplicate command or incomplete transaction')
        for q in group:
            if q.get('kind')=='ready':
                need(type(q.get('seen')) is int and type(q.get('sent')) is int and 1<=q['seen']<=q['sent'] and
                     (bool(re.fullmatch(r'MESSAGE Transposition table full: [0-9]{1,3}\.[0-9]%',q.get('hashusage',''))) if s=='rapfi' else
                      q['seen']==q['sent']==1 and q.get('reply')=='name="Gomoku baseline", version="0.1"'),'invalid readiness acknowledgement')
        clocks=[q['clock'] for q in group if 'clock' in q];need(clocks==sorted(clocks),'out-of-order turn events')
        issue=next(q for q in group if q['t']=='issue');reply=next(q for q in group if q['t']=='move-reply');finish=next(q for q in group if q['t']=='turn-end')
        need(b['clock']<=issue['clock']<=reply['clock']<=finish['clock'] and finish['clock']-b['clock']==finish['ns'] and
             0<finish['ns']<=500*NS and 1<=issue['ms']<=420 and reply['answer']==','.join(map(str,r['xy'])),'clock or response mismatch')
        hist.append((*r['xy'],c))
    win=independent(v,hist)
    if not raw.endswith(b'\n') or z[-1]['t']!='finish':return dict(status='unsealed',plies=len(a),outcome=None)
    end=z[-1];need(end['id']==slot['id'],'wrong final fixture ID')
    if end['status']=='incomplete':
        need(end['winner'] is None and end['outcome'] is None and bool(end['reason']),'incorrect failure score')
        return dict(status='incomplete',plies=len(a),outcome=None,reason=end['reason'])
    expected='draw' if win==0 else 'candidate_win' if win==slot['side'] else 'candidate_loss'
    roots=[q for q in z if q['t']=='turn-begin'];ends=[q for q in z if q['t']=='turn-end']
    need(len(ends)==len(roots)==len(a) and all(ends[i]['clock']<=roots[i+1]['clock'] for i in range(len(ends)-1)),'overlapping turns')
    need(all(len([q for q in z if q['t']==tag])==len(a) for tag in ['issue','move-reply']) and not any(q['t']=='turn-error' for q in z),'orphaned/duplicate commands')
    need(win is not None and end['status']=='complete' and win==end['winner'] and end['outcome']==expected and len(by)==len(a),'false terminal')
    sp=[x for x in z if x['t']=='spawn'];need([(x['actor'],x['affinity'],x['binary']) for x in sp]==[('candidate',[3],m['candidate']),('rapfi',[3],m['opponent'])],'wrong engine')
    need([(x['actor'],x['rc']) for x in z if x['t']=='exit']==[('candidate',0),('rapfi',0)],'bad exits')
    need([x['actor'] for x in z if x['t']=='setup']==['candidate','rapfi'] and any(x.get('actor')=='rapfi' and x.get('phase')=='setup' and x.get('text')=='MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4' for x in z),'setup not verified')
    want=['rule 1','strength 100','thread_num 1','pondering 0','timeout_match 0','timeout_turn 420']
    need(all(q['options']==want and q['warm'] in ['6,7','11,7'] and q['mode']==(('PRO' if v=='pro' else 'LONGPRO') if q['actor']=='candidate' else None) for q in z if q['t']=='setup'),'options or opening not verified')
    return dict(status='complete',plies=len(a),winner=win,outcome=expected)
def fp(e,i):return e/f'game-{i+1:02}.jsonl'
def audit(e,scope):
    m=checked(e,scope);reports=[];files=[]
    for i,slot in enumerate(m['slots']):
        p=fp(e,i)
        if not p.exists():break
        need(not reports or reports[-1]['status']=='complete','post-failure game')
        try:r=audit_slot(p,slot,scope,m)
        except (ValueError,KeyError,IndexError,TypeError) as ex:r=dict(status='invalid',reason=str(ex),outcome=None)
        reports.append(dict(slot=slot,**r));files.append(p)
    need(sorted(e.glob('game-*.jsonl'))==files,'duplicate or skipped slots')
    started=e/'started.json';receipt=e/'receipt.json';state='staged'
    if started.exists():need(json.loads(started.read_text())['scope']==scope,'missing scope');state='unsealed'
    else:need(not files and not receipt.exists(),'attempt without start')
    if receipt.exists():
        rec=json.loads(receipt.read_text());state='complete' if len(reports)==4 and all(x['status']=='complete' for x in reports) else 'stopped'
        need(rec==dict(scope=scope,state=state,files={p.name:sha(p) for p in [started]+files},slots=[x['status'] for x in reports]+['unstarted']*(4-len(reports))),'bad receipt')
    return dict(scope=scope,state=state,slots=reports+[dict(slot=slot,status='unstarted',outcome=None) for slot in m['slots'][len(reports):]],acceptance=False)
def once(e,s,m,paths,check_bundle=verify_bundle):
    start=e/'started.json';need(not list(e.glob('game-*.jsonl')) and not(e/'receipt.json').exists(),'existing evidence')
    save(start,dict(scope=s,utc=utc()));stats=[];files=[start]
    for i,slot in enumerate(m['slots']):
        p=fp(e,i);files.append(p)
        with p.open('x') as f:activity(f,slot,s,paths,m,check_bundle)
        try:status=audit_slot(p,slot,s,m)['status']
        except (ValueError,KeyError,IndexError,TypeError):status='invalid'
        stats.append(status)
        if status!='complete':break
    state='complete' if stats==['complete']*4 else 'stopped'
    save(e/'receipt.json',dict(scope=s,state=state,files={p.name:sha(p) for p in files},slots=stats+['unstarted']*(4-len(stats))))
    return state=='complete'
def main():
    ap=argparse.ArgumentParser(description=__doc__);g=ap.add_subparsers(dest='action',required=True)
    for name in ('stage','audit','run'):
        q=g.add_parser(name);q.add_argument('--evidence',type=P,required=True)
        if name=='stage':q.add_argument('--candidate-sha',required=True)
        else:q.add_argument('--scope',required=True)
        if name=='run':q.add_argument('--candidate',type=P,required=True);q.add_argument('--rapfi',type=P,required=True)
    a=ap.parse_args()
    if a.action=='stage':print(stage(a.evidence,a.candidate_sha));return 0
    if a.action=='run':
        m=checked(a.evidence,a.scope);candidate=a.candidate.resolve();rapfi=a.rapfi.resolve();need(sha(candidate)==m['candidate'] and verify_bundle(rapfi)==PIN,'wrong engine')
        need(3 in os.sched_getaffinity(0),'CPU3 not available');os.sched_setaffinity(0,{3});ok=once(a.evidence,a.scope,m,{'candidate':candidate,'rapfi':rapfi})
    else:ok=True
    print(json.dumps(audit(a.evidence,a.scope),indent=2));return 0 if ok else 2
if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,OSError,KeyError,IndexError,TypeError) as exc:print('refused:',exc,file=sys.stderr);sys.exit(2)
