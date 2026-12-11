"""Production entry comparison: independent fixed-board probes only, never plays matches."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
from test_renju_proof import classify,with_move,win_ends,first,histories,exhaust
BASE_HASH='46f8911edc4804fb0675c7cb26b93d6628e1cc796ee2c81f9a019976f4c2e548'

def request(exe,cmd):
    t=time.monotonic()
    p=subprocess.run([str(exe)],input=cmd+'END\n',capture_output=True,text=True,timeout=3,check=True)
    return p.stdout.splitlines(),p.stderr,round(1000*(time.monotonic()-t),3)

def board(exe,hist,rule=4,ms=100):
    side=1+len(hist)%2
    stones=[f'{x},{y},{1 if i%2+1==side else 2}' for i,(x,y) in enumerate(hist)]
    lines,trace,wall=request(exe,'\n'.join(['START 15',f'INFO rule {rule}',f'INFO timeout_turn {ms}','BOARD',*stones,'DONE','']))
    if len(lines)!=2 or lines[0]!='OK' or not re.fullmatch(r'\d+,\d+',lines[1]):raise AssertionError(lines)
    m=tuple(map(int,lines[1].split(',')))
    return m,tuple(map(int,re.findall(r'RENJU_ORDINARY_PROOF (\d+)',trace))),wall

def grid_hist(hist):
    g=[[0]*15 for _ in range(15)]
    for i,p in enumerate(hist):
        c=1+i%2
        if classify(g,*p,c)!='legal':raise AssertionError(('expected pre-terminal history',i,p))
        g=with_move(g,p,c)
    return g

def observe(exe,hist):
    c=1+len(hist)%2;start=grid_hist(hist);g=start
    queryhist=list(hist);seq=[];tags=[];times=[];finishes=[]
    certified=False
    for _ in range(3):
        m,tag,wall=board(exe,queryhist);seq.append(m);tags.append(tag);times.append(wall)
        state,_=first(g,c,m)
        assert state!='illegal_attack'
        if state=='immediate':certified=True;break
        if state not in ('two_ends','must_block','illegal_block'):break
        g=with_move(g,m,c);queryhist.append(m);ends=win_ends(g,c)
        if state=='must_block':
            assert len(ends)==1 and classify(g,*ends[0],3-c)=='legal'
            g=with_move(g,ends[0],3-c);queryhist.append(ends[0]);continue
        if state=='two_ends':
            # Check the actual engine can finish after any legal block on an end.
            for reply in ends:
                if classify(g,*reply,3-c)!='legal':continue
                final,_,_=board(exe,queryhist+[reply]);other=with_move(g,reply,3-c)
                assert classify(other,*final,c)=='win',(reply,final)
                finishes.append([reply,final])
        certified=True;break
    count={'legal_replies_enumerated':0}
    if certified: assert exhaust(start,c,seq,count)
    return {'moves':seq,'checked_win':certified,'root_wall_ms_including_startup':times[0],
            'trace_per_query':tags,'winning_finishes':finishes,**count}

def main(base,new,traced):
    shas={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in [('base',base),('candidate',new),('traced',traced)]}
    assert shas['base']==BASE_HASH
    out=[]
    for name,hist,_ in histories:
        for transform in (0,1):
            initial=hist if not transform else [(14-y,x)for x,y in hist]
            a=observe(base,initial);b=observe(new,initial)
            trace_move,trace,_=board(traced,initial)
            assert trace and trace[0]>=2 and trace_move==b['moves'][0],(name,trace,trace_move,b)
            out.append({'id':name,'rotation_degrees':90*transform,'base':a,'candidate':b,
                        'traced_first_move_certificate_length':trace[0]})
    controls={}
    h=histories[0][1]
    for key,hist,rule,ms in [('too_little_time',h,4,8),('early_three_stones',h[:3],4,100),
                              ('freestyle',h,0,100),('standard',h,1,100),('caro',h,9,100)]:
        m,tag,_=board(traced,hist,rule,ms)
        assert not tag and m not in hist
        controls[key]='no Renju proof call'
    for key,cmd in [('negotiation','START 15\nINFO rule 4\nSWAP2BOARD\nDONE\n'),
                    ('unimplemented_opening','START 15\nINFO rule 4\nINFO opening TARAGUCHI10\nBEGIN\n')]:
        lines,t,_=request(traced,cmd)
        assert lines[0]=='OK' and lines[-1].startswith('ERROR') and 'RENJU_ORDINARY_PROOF' not in t,lines
        controls[key]=lines[-1]
    return {'nominal_ms':100,'sha256':shas,'four_dependent_diagrams_two_histories':out,'controls':controls,
            'note':'No matches. Baseline may already win; compare board decisions, not presence of trace. Wall time includes fresh process startup, not a strength estimate.'}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for a in ('base','new','trace'):p.add_argument(a,type=Path)
    v=p.parse_args()
    print(json.dumps(main(v.base.resolve(),v.new.resolve(),v.trace.resolve()),indent=2))
