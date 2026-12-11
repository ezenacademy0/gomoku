"""Differential Renju certificates: host referee enumerates EVERY legal defense."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from renju_referee import classify,AXES
from renju_openings import Opening

def fixture(name,side,black,white,seq,verdict,first,block_foul=None,depth=0,ordinary=True,ms=20,shift_y=5):
    # Reachable counts; unrelated parity stones are fixed scattered fillers.
    reframe=lambda p:(p[0],(p[1]+shift_y)%15)
    # Move the central motifs away from the mandatory occupied center. Any
    # wrapped stones in these local diagrams are unrelated parity spacers.
    black=list(map(reframe,black));white=list(map(reframe,white));seq=list(map(reframe,seq))
    if (7,7) not in black:
        assert (7,7) not in white
        black.append((7,7))
    for q in [(0,0),(12,1),(1,12),(14,14),(10,3),(2,9),(12,11),(1,5),(9,12),(4,1),(11,6),(3,13)]:
        diff=len(black)-len(white)-(side-1)
        if not diff:break
        if q not in black+white:(white if diff>0 else black).append(q)
    assert len(black)-len(white)==side-1 and len(set(black+white))==len(black+white)
    return dict(name=name,side=side,black=black,white=white,seq=seq,verdict=verdict,
                first=first,block_foul=block_foul,depth=depth,ordinary=ordinary,ms=ms)

over=[(x,7) for x in (3,4,5,6,8)]
cross4=[(5,7),(6,7),(8,7),(5,5),(6,6),(8,8)]
cross3=[(6,7),(8,7),(6,6),(8,8)]
whitebase=[(7,4),(7,5),(7,6)]
earlier=[(4,7),(5,7),(6,7),(7,5),(7,8)]
s=[(7,7),(7,6)]
b=[(3,7),(1,1),(12,2),(1,12),(12,13)]
CASES=[
 fixture('black-earlier-two-attack-chain',1,earlier,b,s,True,'must_block',depth=3),
 fixture('white-earlier-two-attack-chain',2,b,earlier,s,True,'must_block',depth=3),
 fixture('incomplete-chain-not-a-win',1,earlier,b,s[:1],False,'must_block'),
 fixture('trailing-stone-after-proved-fork',1,earlier,b,s+[(0,7)],False,'must_block'),
 fixture('white-forces-black-overline-block',2,over+[(7,2)],whitebase+[(2,7)],[(7,3)],True,'illegal_block','overline'),
 fixture('white-forces-black-double-four-block',2,cross4+[(7,2)],whitebase,[(7,3)],True,'illegal_block','double_four'),
 fixture('white-forces-black-double-three-block',2,cross3+[(7,2)],whitebase,[(7,3)],True,'illegal_block','double_three'),
 fixture('fake-three-restores-black-block',2,cross3+[(7,2)],whitebase+[(5,7)],[(7,3)],False,'must_block','legal'),
 fixture('recursive-fake-three-restores-black-block',2,
         [(6,7),(8,7),(7,6),(7,8),(9,6),(9,8),(8,6),(10,8),(2,2)],
         [(4,7),(4,4),(5,5),(6,6)],[(3,3)],False,'must_block','legal',shift_y=1),
 fixture('same-near-edge-extension-legal-block-still-forbidden',2,
         [(6,7),(8,7),(7,6),(7,8),(9,6),(9,8),(8,6),(10,8),(2,2)],
         [(4,7),(4,4),(5,5),(6,6)],[(3,3)],True,'illegal_block','double_three'),
 fixture('black-block-exact-five-overrides-overline-and-wins',2,over+[(7,2),(4,4),(5,5),(6,6),(8,8)],whitebase+[(2,7)],[(7,3)],False,'counterwin','win'),
 fixture('defender-white-can-win-elsewhere',1,[(5,7),(6,7),(8,7)],[(2,2),(3,2),(4,2),(6,2)],[(7,7)],False,'counterwin'),
 fixture('black-attacking-double-four-is-illegal',1,cross4,[],[(7,7)],False,'illegal_attack','double_four'),
 fixture('black-attacking-double-three-is-illegal',1,cross3,[],[(7,7)],False,'illegal_attack','double_three'),
 fixture('black-attacking-overline-is-illegal',1,over,[],[(7,7)],False,'illegal_attack','overline'),
 fixture('white-overline-is-immediate-win',2,[],over,[(7,7)],True,'immediate'),
 fixture('black-attacking-five-overrides-overline',1,over+[(7,y) for y in (4,5,6,8)],[],[(7,7)],True,'immediate'),
 fixture('unresolved-opening-decision',1,earlier,b,s,False,'unknown',depth=3,ordinary=False),
 fixture('expired-proof-fails-closed',1,earlier,b,s,False,'unknown',depth=3,ms=0),
 fixture('preexisting-terminal-board-rejected',1,[(i,5) for i in range(5)],[],[(9,9)],False,'unknown',depth=3),
 fixture('occupied-attack-rejected',1,earlier,b,[(4,7)],False,'illegal_attack','occupied'),
 fixture('no-immediate-threat',1,earlier,b,[(0,6)],False,'no_four'),
]
# Two independently reproducible legal histories, including all Classic RIF
# opening choices. These are hand-built, not games against an opponent.
histories=[
 ('reachable-black-11th-move',[(7,7),(8,8),(8,7),(5,7),(6,7),(1,1),(9,5),(12,2),(9,8),(1,12)],[(9,7),(9,6)]),
 ('reachable-white-12th-move',[(7,7),(8,7),(6,6),(9,7),(14,2),(10,7),(1,12),(11,5),(13,13),(11,8),(1,2)],[(11,7),(11,6)])]
for name,hist,seq in histories:
    op=Opening('rif');op.triplet('A',hist[:3]);op.swap('B',False);op.fourth('B',hist[3])
    op.offer('A',[hist[4],(0,2)]);op.select('B',hist[4],hist[5])
    assert op.stage=='complete' and [(x,y) for x,y,c in op.board]==hist[:6]
    grid0=[[0]*15 for _ in range(15)]
    for ply,(x,y) in enumerate(hist):
        c=1+ply%2
        assert classify(grid0,x,y,c)=='legal'
        grid0[y][x]=c
    CASES.append(dict(name=name,side=1+len(hist)%2,black=hist[::2],white=hist[1::2],
                      seq=seq,verdict=True,first='must_block',block_foul=None,depth=3,
                      ordinary=True,ms=5))
state=['unknown','illegal_attack','counterwin','no_four','must_block','immediate','two_ends','illegal_block']
def grid(f):
    g=[[0]*15 for _ in range(15)]
    for c,k in [(1,'black'),(2,'white')]:
        for x,y in f[k]:g[y][x]=c
    return g

def spots(g):
    return [(x,y) for y in range(15) for x in range(15) if g[y][x]==0]

def win_geometry(g,p,c):
    x,y=p
    for dx,dy in AXES:
        length=1
        for sign in (-1,1):
            u,v=x+sign*dx,y+sign*dy
            while 0<=u<15 and 0<=v<15 and g[v][u]==c:
                length+=1;u+=sign*dx;v+=sign*dy
        if length==5 or c==2 and length>5:return True
    return False

def win_ends(g,c):
    return [p for p in spots(g) if win_geometry(g,p,c) and classify(g,*p,c)=='win']

def with_move(g,p,c):
    b=[r[:] for r in g];b[p[1]][p[0]]=c;return b

def first(g,c,p):
    status=classify(g,*p,c)
    if status=='win':return 'immediate',None
    if status!='legal':return 'illegal_attack',status
    b=with_move(g,p,c)
    threats=win_ends(b,c)
    if win_ends(b,3-c):return 'counterwin',None
    if len(threats)>1:return 'two_ends',None
    if len(threats)==0:return 'no_four',None
    block=classify(b,*threats[0],3-c)
    return ('must_block' if block=='legal' else 'illegal_block'),block

def exhaust(g,c,seq,stats):
    if not seq:return False
    m=seq[0];v=classify(g,*m,c)
    if v=='win':return len(seq)==1
    if v!='legal':return False
    b=with_move(g,m,c);targets=win_ends(b,c)
    if not targets:return False
    continued=False
    for d in spots(b):
        z=classify(b,*d,3-c)
        if z=='win':return False
        if z!='legal':continue
        stats['legal_replies_enumerated']+=1
        bb=with_move(b,d,3-c)
        # Independent check on the ACTUAL board after each legal defense.
        if any(t!=d and classify(bb,*t,c)=='win' for t in targets):continue
        if len(seq)<2 or not exhaust(bb,c,seq[1:],stats):return False
        continued=True
    # If no branch used line suffix, a supplied suffix is extraneous.
    return continued or len(seq)==1

def input_row(f):
    b,w,p=f['black'],f['white'],f['seq']
    return ' '.join(map(str,[f['side'],int(f['ordinary']),f['ms'],len(b),len(w),len(p),f['depth'],
                            *[i for q in b+w+p for i in q]]))

def main(binary):
    output=subprocess.run([binary],input='\n'.join(map(input_row,CASES))+'\n',text=True,
                          capture_output=True,timeout=5,check=True).stdout.splitlines()
    assert len(output)==len(CASES);rows=[]
    for f,line in zip(CASES,output):
        v,st,bx,by,cx,cy,ok,us,n,*moves=map(int,line.split())
        assert bool(ok)==f['verdict'] and state[st]==f['first'],(f['name'],line, f['first'])
        assert n*2==len(moves)
        stats={'legal_replies_enumerated':0}
        if f['first']!='unknown':
            g=grid(f)
            py,d=first(g,f['side'],f['seq'][0]);assert py==state[st], (f['name'],py,line)
            if f['block_foul']:
                if py=='counterwin':d=classify(with_move(g,f['seq'][0],f['side']),7,12,3-f['side'])
                assert d==f['block_foul'],(f['name'],d)
            if 'recursive-fake' in f['name'] or 'near-edge-extension' in f['name']:
                after=with_move(with_move(g,f['seq'][0],2),(bx,by),1)
                assert classify(after,bx+2,by,1)==('double_three' if 'recursive-fake' in f['name'] else 'legal')
            pywin=exhaust(g,f['side'],f['seq'],stats)
            assert pywin==bool(ok),(f['name'],pywin)
        found=list(zip(moves[::2],moves[1::2]))
        if f['depth'] and f['first']!='unknown':
            assert len(found)>=2 and exhaust(grid(f),f['side'],found,{'legal_replies_enumerated':0}),(f['name'],found)
        else:assert not n
        rows.append({'case':f['name'],'replay':bool(ok),'first':state[st],'finder_line':found,
                     'observed_finder_us':us,**stats})
    print(json.dumps({'cases':len(rows),'rows':rows,'certificate':'positive only, ordinary placement, 15x15 Renju'},indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('binary');main(p.parse_args().binary)
