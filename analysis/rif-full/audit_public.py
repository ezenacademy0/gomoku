"""Read-only, no engines: independently decode both sealed journals from a checkout."""
import gzip,hashlib,json,sys
from pathlib import Path
import rif_full as r
from renju_referee import classify
need=r.need
SHA='1930ec0e30ba5952e54f915dd44194cf49a0ac02d9f3b89ff6cab13a995121e0'
RECEIPT='08015abf82677832b5ea84b57ca38e9806cad84558a57879bbd59316038885e0'
def pt(k):
    need(type(k)is int and 0<=k<225,'bad opening cell');return k%15,k//15
def orbit(stones):
    def turn(x,y,t):
        if t>=4:x=-x
        for _ in range(t%4):x,y=-y,x
        return x,y
    keys=[]
    for t in range(8):
        a=[(*turn(x,y,t),c) for x,y,c in stones];lx=min(x for x,y,c in a);ly=min(y for x,y,c in a)
        keys.append(sorted((x-lx,y-ly,c) for x,y,c in a))
    return min(keys)
def geometric(rows,seat):
    phases=[q for q in rows if q['t']=='phase-result'];need([q['stage'] for q in phases]==['triplet','swap3','place4','propose','choose'],'bad phases')
    actions=[q['answer']['action'] for q in phases];b1,w2,b3=map(pt,actions[0])
    need(b1==(7,7) and max(abs(x-7) for x in w2)==1 and max(abs(x-7) for x in b3)<=2,'central restrictions')
    need(actions[1] in ([0],[1]),'malformed swap');black,white=('B','A') if actions[1]==[1] else ('A','B')
    need([q['actor'] for q in phases]==['A','B',white,black,white],'misassigned decisions')
    h=[(*p,1+i%2) for i,p in enumerate((b1,w2,b3,pt(actions[2][0])))];opts=list(map(pt,actions[3]));fifth,sixth=map(pt,actions[4])
    need(len(opts)==2 and len({(x,y) for x,y,k in h}|set(opts))==6 and orbit(h+[(*opts[0],1)])!=orbit(h+[(*opts[1],1)]) and fifth in opts and sixth!=fifth,'invalid offers/selection')
    h += [(*fifth,1),(*sixth,2)];grid=[[0]*15 for _ in range(15)]
    for x,y,c in h:
        need(classify(grid,x,y,c)=='legal','opening legality');grid[y][x]=c
    hand=next(q for q in rows if q['t']=='handoff');need(hand['history']==[list(v) for v in h] and (hand['black'],hand['white'])==(black,white),'false handoff')
    bodies={a:[q for q in rows if q['t']==a] for a in ['turn-begin','move-reply','turn-end','admitted']}
    need(len({len(x) for x in bodies.values()})==1,'missing turn');seen=set();win=None
    cand=1 if black==seat else 2
    for a,b,c,d in zip(*bodies.values()):
        n=len(h)+1;side=1+(n-1)%2;actor='candidate' if side==cand else 'rapfi';need(win is None,'post-terminal move')
        pos=a['command'].splitlines()
        if actor not in seen:
            need(pos[0]=='BOARD' and pos[-1]=='DONE' and [list(map(int,l.split(','))) for l in pos[1:-1]]==[[x,y,1 if k==side else 2] for x,y,k in h],'incorrect first BOARD')
        else:need(pos==['TURN %d,%d'%h[-1][:2]],'wrong TURN')
        seen.add(actor);x,y=map(int,b['answer'].split(','));status=classify(grid,x,y,side)
        need(all(v['actor']==actor and v['ply']==n for v in (a,b,c,d)) and d['xy']==[x,y] and d['side']==side and status==d['result'] and status in ('legal','win',*r.FOUL),'journal disagrees with actual replies')
        grid[y][x]=side;h.append((x,y,side));win=side if status=='win' else 2 if status in r.FOUL else 0 if n==225 else None
    need(win is not None,'no terminal')
    return dict(winner=win,reason=status if win else 'full',plies=len(h),candidate_color=cand)
def check(path):
    sha=lambda b: hashlib.sha256(b).hexdigest()
    m=r.checked(path,SHA);receipt=(path/'receipt.json').read_bytes();need(sha(receipt)==RECEIPT,'not the sealed receipt')
    rec=json.loads(receipt);need(rec['scope']==SHA and rec['states']==['complete']*2 and sha((path/'started.json').read_bytes())==rec['files']['started.json'],'bad start/receipt')
    results=[]
    for slot in m['slots']:
        name=f"game-{slot['i']}.jsonl"
        with gzip.open(path/(name+'.gz'),'rb') as f:raw=f.read(512*1024+1)
        need(len(raw)<=512*1024 and sha(raw)==rec['files'][name] and raw.endswith(b'\n'),'wrong or truncated raw journal')
        rows=list(map(json.loads,raw.splitlines()));need(rows[0]==dict(t='start',scope=SHA,slot=slot),'wrong seat scope')
        gold=geometric(rows,slot['candidate_seat'])
        need(gold==r.audit_complete(rows,slot) and rows[-1]==dict(t='finish',status='complete',outcome=gold),'independent geometric, full policy or timing audit failed')
        results.append(dict(provisional_candidate_seat=slot['candidate_seat'],**gold))
    return dict(verified=results,qualifies=False,scope=SHA)
if __name__=='__main__':print(json.dumps(check(Path(sys.argv[1])),indent=2))
