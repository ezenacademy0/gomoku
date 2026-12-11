"""Engine-free verification of the two Renju placement game logs and published loss certificates."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
from renju_referee import classify,AXES
if not __debug__: raise RuntimeError("verification requires assertions; run without -O")
D=225
def grid(h):
 g=[[0]*15 for _ in range(15)]
 for i,(x,y) in enumerate(h):g[y][x]=1+i%2
 return g
def put(g,m,c):
 b=[row[:] for row in g];b[m[1]][m[0]]=c;return b
def blanks(g):return [(x,y)for y in range(15)for x in range(15)if not g[y][x]]
def geometric(g,m,c):
 x,y=m
 for dx,dy in AXES:
  k=1
  for sign in [-1,1]:
   u=x+dx*sign;v=y+dy*sign
   while 0<=u<15 and 0<=v<15 and g[v][u]==c:k+=1;u+=dx*sign;v+=dy*sign
  if k==5 or c==2 and k>5:return True
 return False
def wins(g,c):return [m for m in blanks(g) if geometric(g,m,c) and classify(g,*m,c)=='win']
def proposition(g,c,line):
 # A legal win not played on the unique threatened square cannot vanish. Verify
 # every legal completion and every possible immediate defender counter on each ply.
 steps=[]
 for i,m in enumerate(line):
  state=classify(g,*m,c)
  if state=='win':
   steps.append({'play':m,'reason':'immediate_win'});return steps if i==len(line)-1 else None
  if state!='legal':return None
  g=put(g,m,c);counter=wins(g,3-c)
  if counter:return None
  ends=wins(g,c)
  if not ends:return None
  if len(ends)>=2:
   steps.append({'play':m,'reason':'two_or_more_ends','wins':ends})
   return steps if i==len(line)-1 else None
  e=ends[0];z=classify(g,*e,3-c)
  if z=='win':return None
  if z!='legal':
   steps.append({'play':m,'reason':'forbidden_block','block':e,'foul':z})
   return steps if i==len(line)-1 else None
  steps.append({'play':m,'reason':'forced_block','block':e})
  g=put(g,e,3-c)
 return None
def inputs(folder):
 r=json.loads((folder/'receipt.json').read_text())
 games=[]
 for p in sorted(folder.glob('game-*.jsonl')):
  assert hashlib.sha256(p.read_bytes()).hexdigest()==r['files'][p.name]
  lines=[json.loads(s)for s in p.read_text().splitlines()];records=[v['game'] for v in lines if v['t']=='record'];assert len(records)==1;rec=records[0]
  actual=[v for v in lines if v['t']=='move'];coordinates=[tuple(v['xy'])for v in actual]
  assert [tuple(m[:2]) for m in rec['moves']]==coordinates and not rec['opening'] and rec['status']=='won'
  g=grid([]);ending=[]
  for i,m in enumerate(coordinates):
   c=1+i%2;assert actual[i]['color']==c and actual[i]['ply']==i+1
   result=classify(g,*m,c);assert result in ('legal','win')
   if result=='win':ending.append(i+1)
   g=put(g,m,c)
  assert ending==[len(actual)] and rec['winner']==1+(len(actual)-1)%2
  games.append((rec['id'],rec['candidate_color'],coordinates))
 assert len(games)==2
 return games
def xy(i):
 if type(i)!=int or not 0<=i<225:raise ValueError('bad cell')
 return (i%15,i//15)
def boardkey(h):return (frozenset(h[::2]),frozenset(h[1::2]))
def verify_book(folder,book):
 games=inputs(folder)
 for file,h in book['input_hashes'].items():assert hashlib.sha256((folder/file).read_bytes()).hexdigest()==h
 H={};ref={};memo={};visiting=set();claims=Counter()
 for name,n in book['nodes'].items():
  data=games[n['game']-1];h=data[2][:n['prefix']]+list(map(xy,n['extra']))
  assert len(set(h))==len(h) and h[0]==(7,7) and 1+len(h)%2==data[1]
  g=grid([])
  for i,m in enumerate(h):
   assert classify(g,*m,1+i%2)=='legal';g=put(g,m,1+i%2)
  H[name]=h;ref[name]=(data[1],g)
 def solve(name):
  if name in memo:return memo[name]
  if name in visiting:raise ValueError('cycle')
  visiting.add(name);c,g=ref[name];n=book['nodes'][name]
  legal={p for p in blanks(g)if classify(g,*p,c) in ('legal','win')};assert len(legal)==n['legal']
  covered=set()
  for v in n['direct']:
   seq=list(map(xy,v['attacks']))
   for m in map(xy,v['moves']):
    assert m in legal-covered and classify(g,*m,c)=='legal'
    proof=proposition(put(g,m,c),3-c,seq);assert proof,(name,m,seq)
    claims.update([proof[-1]['reason']]);covered.add(m)
  for i,j,target in n['links']:
   m,r=xy(i),xy(j);assert m in legal-covered and classify(g,*m,c)=='legal'
   assert classify(put(g,m,c),*r,3-c)=='legal' and boardkey(H[name]+[m,r])==boardkey(H[target])
   assert len(H[target])==len(H[name])+2 and solve(target)['exhaustive']
   covered.add(m)
  memo[name]={'legal':len(legal),'proved_losing':len(covered),'exhaustive':covered==legal,
              'unknown':sorted(legal-covered)};visiting.remove(name);return memo[name]
 for name in H:solve(name)
 for fact in book['actual_line_counterexamples']:
  c,g=ref[fact['audit_root']];line=fact['alternative_to_refute_played_response']
  m,r,w=map(xy,[line['candidate_move'],line['opponent_recorded_response'],line['candidate_wins_immediately']])
  assert classify(g,*m,c)=='legal';g=put(g,m,c);assert classify(g,*r,3-c)=='legal'
  assert classify(put(g,r,3-c),*w,c)=='win'
 immediate=[]
 for gid,c,moves in games:
  checks=[];g=grid([])
  for i,m in enumerate(moves):
   side=1+i%2
   if side==c:
    a=wins(g,c);d=wins(g,3-c)
    if a or d:checks.append({'ply':i+1,'own_wins':a,'opponent_wins':d,
                             'legal_block_points':[p for p in d if classify(g,*p,c) in ('win','legal')],
                             'played':m})
   g=put(g,m,side)
  immediate.append({'game':gid,'candidate_color':c,'plies':len(moves),'decision_checks':checks})
 return {'verified_nodes':len(memo),'direct_terminal_types':dict(claims),
         'roots':{g:memo[n]for g,n in book['roots'].items()},'nodes':memo,'recorded_immediate_checks':immediate}
if __name__=='__main__':
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('records',type=Path);a.add_argument('dag',type=Path)
 v=a.parse_args();print(json.dumps(verify_book(v.records,json.loads(v.dag.read_text())),indent=2))
