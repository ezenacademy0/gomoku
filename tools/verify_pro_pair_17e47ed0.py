"""Offline evidence-only reread for the 17e47ed0 run. No engine, network or judge imports."""
import hashlib,json,pathlib,sys
P=pathlib.Path
S='17e47ed0f8d2bc0fd7999096b3226b312a66646f2b3457abd640925f6a3df753'
C='811c02dc78fa20e37c5d08327aec034706c88c294f2466b8c5a0158151f3b122'
R='b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801'
H=lambda b:hashlib.sha256(b).hexdigest()
def check(cond,reason):
    if not cond:raise ValueError(reason)
def exact(board,point,c):
    x,y=point
    for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
        for offset in range(5):
            xx=x-offset*dx;yy=y-offset*dy
            pts=[(xx+j*dx,yy+j*dy) for j in range(5)]
            if (all(board.get(p)==c for p in pts) and board.get((xx-dx,yy-dy))!=c and
                    board.get((xx+5*dx,yy+5*dy))!=c):return pts
    return []
def main(e):
    obj=lambda f:json.loads((e/f).read_text())
    check(H((e/'manifest.json').read_bytes())==S,'manifest hash')
    m=obj('manifest.json');receipt=obj('receipt.json')
    check(m['candidate']==C and m['opponent']==R and m['policy']['nominal_cap_ms']==420 and m['policy']['hard_ms']==500,'profile')
    check(obj('started.json')['scope']==S and receipt['scope']==S,'scope mismatch')
    check(set(x.name for x in e.glob('game-*.jsonl'))==set(receipt['files'])-{'started.json'},'unbound files')
    for n,d in receipt['files'].items():check(H((e/n).read_bytes())==d,'journal digest '+n)
    out=[];previous=0
    for i,(variant,candidate) in enumerate((('pro',1),('pro',2),('long-pro',1),('long-pro',2))):
        slot=m['slots'][i];state=receipt['slots'][i];p=e/f'game-{i+1:02}.jsonl'
        if not p.exists():check(state=='unstarted','unrecorded game');out.append(dict(variant=variant,side=candidate,status=state));continue
        z=[json.loads(q) for q in p.read_text().splitlines()]
        check(z[0]['scope']==S and z[0]['slot']==slot and z[0]['clock']>=previous and z[-1]['t']=='finish' and z[-1]['id']==slot['id'],'fixture interval')
        previous=z[-1]['clock'];board={};hist=[];openings=[];ms=[];line=[];term=None
        for a in (v for v in z if v['t']=='admitted'):
            n=len(hist);ply=n+1;c=1+n%2;who='candidate' if c==candidate else 'rapfi';xy=tuple(a['xy']);x,y=xy
            check(term is None and a['ply']==ply and a['color']==c and a['actor']==who and xy not in board and all(type(u)is int and 0<=u<15 for u in xy),'placement')
            part=[v for v in z if v.get('ply')==ply];only=lambda t:[v for v in part if v['t']==t]
            begin,issue,reply,end=[only(t)[0] for t in ('turn-begin','issue','move-reply','turn-end')]
            check(all(len(only(t))==1 for t in ('turn-begin','issue','move-reply','turn-end')) and all(v['actor']==who for v in part),'transaction ownership')
            cmd='BEGIN' if n==0 else f'BOARD\n{hist[0][0]},{hist[0][1]},2\nDONE' if n==1 else f'TURN {hist[-1][0]},{hist[-1][1]}'
            check(begin['command']==cmd and reply['answer']==f'{x},{y}' and 1<=issue['ms']<=420 and 0<end['ns']==end['clock']-begin['clock']<=500000000,'actual decision and clock')
            ready=[v for v in part if v.get('kind')=='ready'];check(len(ready)==2 and all(0<v['seen']<=v['sent'] for v in ready),'idle fences')
            radius=2 if variant=='pro' else 3;masked=n==2 and who=='rapfi'
            prep='INFO caution_factor 5\nYXBLOCK\n'+'\n'.join(f'{i},{j}' for i in range(7-radius,8+radius) for j in range(7-radius,8+radius))+'\nDONE' if masked else ''
            check(begin['prepare']==prep and begin['restore']==('YXBLOCKRESET\nINFO caution_factor 3' if masked else '') and len(only('restore-ack'))==int(masked),'mask and restore')
            check((n!=0 or xy==(7,7)) and (n!=2 or max(abs(x-7),abs(y-7))>radius),'opening')
            board[xy]=c;hist.append(xy);ms.append(end['ns'])
            if n<3:openings.append([who,x,y])
            line=exact(board,xy,c)
            if line:term=c
            elif len(board)==225:term=0
        if state=='complete':
            check(term is not None and z[-1]['status']=='complete' and z[-1]['winner']==term and z[-1]['outcome']==('draw' if term==0 else 'candidate_win' if term==candidate else 'candidate_loss'),'scored outcome')
            check([(x['actor'],x['rc']) for x in z if x['t']=='exit']==[('candidate',0),('rapfi',0)],'unclean exit')
        else:check(z[-1]['winner'] is None and z[-1]['outcome'] is None,'scored incomplete game')
        out.append(dict(variant=variant,side=candidate,plies=len(hist),winner=term,status=state,outcome=z[-1]['outcome'],opening=openings,winning_line=line,max_ms=round(max(ms,default=0)/1e6,3)))
    return dict(scope=S,state=receipt['state'],games=out)
if __name__=='__main__':print(json.dumps(main(P(sys.argv[1])),indent=2))
