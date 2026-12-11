"""Pure Python independent policy/replay oracle; no executable or match is run."""
import json,sys
from pathlib import Path
from functools import lru_cache
from negotiated_rif import Opening,need,dispatch,profile_input,point,cell,MS,CAP,sha
sys.path.insert(0,str(Path.cwd()/'tools'))
from renju_openings import fifth_orbit_key

WIN=[tuple((y+i*dy)*15+(x+i*dx) for i in range(5)) for y in range(15) for x in range(15) for dx,dy in ((1,0),(0,1),(1,1),(1,-1)) if 0<=x+4*dx<15 and 0<=y+4*dy<15]
VALUES=(0,1,8,42,240,4000,4000)
def potential(b,w):return (VALUES[b] if not w else 0)-(VALUES[w] if not b else 0)
def choices(seq):
 # Distribute every unblocked window's possible contribution across its empty
 # cells; unlike the C++ incremental-state algorithm, this rebuilds from history.
 b=set(seq[::2]);w=set(seq[1::2]);c=1+len(seq)%2
 need(len(b|w)==len(seq),'repeated position')
 delta=[0]*225;total=0
 for window in WIN:
  nb=sum(x in b for x in window);nw=sum(x in w for x in window)
  value=potential(nb,nw);total+=value
  inc=potential(nb+(c==1),nw+(c==2))-value
  for p in window:delta[p]+=inc
 return sorted([(p,total+delta[p],-1) for p in range(225) if p not in b and p not in w],key=lambda t:(t[1] if c==2 else -t[1],t[0]))
@lru_cache(None)
def six(seq):return choices(seq)[0]
@lru_cache(None)
def proposals(seq):
 kept=[];classes=set()
 for p,_,_ in choices(seq):
  k=fifth_orbit_key([point(x) for x in seq[::2]],[point(x) for x in seq[1::2]],point(p))
  if k in classes:continue
  classes.add(k);reply,val,_=six(seq+(p,));kept.append((p,val,reply))
  if len(kept)==8:break
 return sorted(kept,key=lambda r:(-r[1],r[0]))
@lru_cache(None)
def fours(seq):
 return sorted([(q,proposals(seq+(q,))[1][1],-1) for q,_,_ in choices(seq)[:6]],key=lambda r:(r[1],r[0]))
def sym(p,t):
 x,y=point(p);u,v=x-7,y-7
 if t>=4:u=-u
 for _ in range(t%4):u,v=v,-u
 return cell((u+7,v+7))
def classes():
 centers=[x for x in range(225) if max(abs(point(x)[0]-7),abs(point(x)[1]-7))==1]
 central=[x for x in range(225) if max(abs(point(x)[0]-7),abs(point(x)[1]-7))<=2 and x!=112]
 return sorted({min((sym(w,t),sym(b,t)) for t in range(8)) for w in centers for b in central if w!=b})
def expected(stage,h,opts):
 if stage=='triplet':return [(w*225+b,fours((112,w,b))[0][1],-1) for w,b in classes()]
 if stage in ('swap3','place4'):return fours(h)
 if stage=='propose':return proposals(h)
 return sorted([(p,six(h+(p,))[1],six(h+(p,))[0]) for p in opts],key=lambda q:(q[1],q[0]))
def replay(z):
 s=Opening('rif');events=[]
 need(z['status']=='complete' and z['exit_codes']=={'A':0,'B':0} and len(z['phases'])==5,'partial or failed actor')
 need(z['budget_ms_per_decision']==MS and z['max_static_evals']==CAP and z['source_sha256']==sha(Path(__file__).with_name('rif_actor.cpp')),'wrong policy limits/source')
 counts={'triplet':(314808,274560),'swap3':(12108,10560),'place4':(12108,10560),'propose':(1981,1760),'choose':(440,440)}
 for row in z['phases']:
  need(row['request']==profile_input(s) and row['actor']==s.actor and row['stage']==s.stage,'actor consumed non-observed information or ignored history')
  out=row['output'];need(0<row['elapsed_ns']<=MS*1000000 and (out['static_evals'],out['sixth_leaves'])==counts[s.stage],'partial work, wrong frontier or overtime')
  h=tuple(cell((x,y)) for x,y,_ in s.board);opts=tuple(map(cell,s.proposals));alts=expected(s.stage,h,opts)
  need([list(a) for a in alts]==out['branches'],'decision scores or searched options not reproducible')
  dispatch(s,s.actor,out)
 norm=lambda v:json.loads(json.dumps(v))
 need(s.stage=='complete' and norm(s.board)==z['board'] and norm(s.events)==z['events'] and (s.black,s.white,s.black)==(z['black'],z['white'],z['next_to_move']),'recorded board, role or events differ')
 vals=[r[1] for r in z['phases'][0]['output']['branches']]
 return dict(checked_actions=5,checked_opening_classes=len(vals),triplet_black_range=[min(vals),max(vals)],post_sixth_black_actor=s.black,win_or_match=False)
if __name__=='__main__':print(json.dumps(replay(json.loads(Path(sys.argv[1]).read_text())),indent=2))
