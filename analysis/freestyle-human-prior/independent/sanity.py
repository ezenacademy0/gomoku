import json,math
from audit import canon_board,canon_seq,T,ALL_WINS
from evaluate import expected
from pathlib import Path
d=Path(__file__).resolve().parent
def five_if(owned,cell):
    x,y=cell
    for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
        n=1
        for s in (-1,1):
            j=1
            while (x+s*j*dx,y+s*j*dy) in owned:n+=1;j+=1
        if n>=5:return True
    return False
def test_rows():
    for r in json.loads((d/'scoring-input.json').read_bytes()):
        m=[tuple(x) for x in r['moves']]; assert 8<=len(m)<=24 and len(set(m))==len(m) and tuple(r['label']) not in m
        taken=set(m); b=set(m[::2]); w=set(m[1::2])
        assert not any(five_if(b,(x,y)) or five_if(w,(x,y)) for x in range(15) for y in range(15) if (x,y) not in taken)
def test_controls():
    assert len(ALL_WINS)==572
    for x in (0,7,14):
        assert five_if({(x,y) for y in (1,2,3,4,5)},(x,6))
        assert not five_if({(x,y) for y in (1,2,4)},(x,3))
    assert five_if({(3,3),(4,4),(5,5),(7,7)},(6,6))
    seq=[19,20,33,42,57,66,81,82]; colors=canon_board(seq)
    for row in T:assert canon_board([row[i] for i in seq])==colors and canon_seq([row[i] for i in seq])==canon_seq(seq)
    alt=seq.copy();alt[0],alt[2]=alt[2],alt[0]
    assert canon_board(alt)==colors and canon_seq(seq)!=canon_seq(alt)
    assert expected([4,1,1,None,1],0)==(1,1,1)
    mr,t1,t3=expected([4,1,1,None,1],1)
    assert math.isclose(mr,(1/2+1/3+1/4)/3) and t1==0 and math.isclose(t3,2/3)
    assert expected([1.,1.-.5e-8,0],1)==(.75,.5,1.)
if __name__=='__main__':
    test_controls();test_rows();print('PASS: independent directional scan of every empty square for both colors in all holdout rows; rotation/transposition/overline/negative and tie controls')
