"""Testing only: a deliberately scripted local process. Never used by staged run."""
import json,time,sys
from pathlib import Path
paths=json.loads(Path('fake.json').read_text());role=Path(sys.argv[0]).name
stream=iter(sys.stdin)
def say(x):print(x,flush=True)
stock='name="Rapfi", version="0.43.01 (fake transcript)"'
if role=='opening':
    for x in stream:
        x=x.strip()
        if x=='END':break
        say(json.dumps(paths['candidate'].get(x,{'error':'unexpected candidate input'})))
elif role=='rapfi' and not Path('fake-seen').exists():
    Path('fake-seen').touch()
    blocks=iter(paths['blocks']);current=next(blocks,None)
    def tokens(b):return ([] if not b else '\n'.join(b['cmd']).splitlines())
    q=tokens(current)
    for x in stream:
        x=x.strip()
        if x=='END':break
        if q and x==q[0]:
            q.pop(0)
            if not q:
                for v in current['lines']:say(v)
                say(current['answer']);current=next(blocks,None);q=tokens(current)
        elif x=='ABOUT':say(stock)
        elif x=='YXSHOWHASHUSAGE':say('MESSAGE Transposition table full: 0.0%')
        else:say('ERROR unexpected fake opening command '+x)
else:
    h=[];first=True;side=None
    for x in stream:
        x=x.strip()
        if x=='END':break
        elif x.startswith('INFO '):continue
        elif x in ('START 15','RESTART'):
            h=[];side=None;say('OK')
            if role=='rapfi':
                say('MESSAGE Load config from "config.toml"');say('MESSAGE Evaluator set to mix9svq.')
        elif x=='YXHASHCLEAR':say('MESSAGE Transposition table cleared.')
        elif x=='ABOUT':say(stock if role=='rapfi' else 'name="Gomoku baseline", version="0.1"')
        elif x=='YXSHOWHASHUSAGE':say('MESSAGE Transposition table full: 0.0%')
        elif x=='BOARD' or x.startswith('TURN '):
            if x=='BOARD':
                hist=[]
                for v in stream:
                    if v.strip()=='DONE':break
                    hist.append(tuple(map(int,v.split(','))))
                if first:
                    first=False
                    if role=='rapfi':
                        for n in ['black','white']:say('MESSAGE mix9svq nnue: load weight from mix9svqrenju_bs15_'+n+'.bin.lz4')
                    say('6,7');continue
                side=1 if len(hist)%2==0 else 2
                h=[(x,y) for x,y,k in hist]
            else:h.append(tuple(map(int,x[5:].split(','))))
            if paths['fail']=='late':time.sleep(.65)
            cand=([(2,1),(3,1),(4,1),(5,1),(6,1)] if side==1 else [(0,14),(2,14),(4,14),(6,14),(8,14),(10,14)])
            if paths['fail']=='occupied':p=h[0]
            else:p=next(p for p in cand if p not in h)
            h.append(p);say('%d,%d'%p)
        else:say('ERROR unexpected fake placement command '+x)
