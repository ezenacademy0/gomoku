"""Independent Python scoring and official-sequence replay. No candidate runs."""
import json,sys
from functools import lru_cache
from pathlib import Path
import negotiate_variants as h
from replay_rif_policy import choices,six,classes
from renju_openings import fifth_orbit_key
from negotiated_rif import point,need
@lru_cache(None)
def ranked_fifths(board,n):
 kept=[];seen=set()
 for p,_,_ in choices(board):
  key=fifth_orbit_key([point(x) for x in board[::2]],[point(x) for x in board[1::2]],point(p))
  if key in seen:continue
  seen.add(key);w,val,_=six(board+(p,));kept.append((p,w,val))
  if len(kept)==max(16,n):break
 return tuple(sorted(kept,key=lambda k:(-k[2],k[0])))
@lru_cache(None)
def fours(board,l,u):
 return tuple((q,n,ranked_fifths(board+(q,),u)[n-1][2]) for q,_,_ in choices(board)[:6] for n in range(l,u+1) if n<=len(ranked_fifths(board+(q,),u)))
def rows(s):
 h4=tuple(h.cell((x,y)) for x,y,c in s.board);n=s.count or 0;soo=s.rule=='soosyrv8'
 if s.stage=='triplet':
  out=[]
  for w,b in classes():
   code=225*w+b;q=fours((112,w,b),1,8 if soo else 12)
   if soo:out.append((code,0,min(abs(t[2]) for t in q)))
   else:
    for num in range(1,13):out.append((code,num,min(t[2] for t in q if t[1]==num)))
  return out
 if s.stage in ('swap3','place4'):return fours(h4,1 if soo else n,8 if soo else n)
 if s.stage in ('swap4','propose'):return ranked_fifths(h4,n)
 return sorted([(p,six(h4+(p,))[0],six(h4+(p,))[1]) for p in map(h.cell,s.proposals)],key=lambda t:(t[2],t[0]))
def test_expected(hs,stage,ans):
 # Derive decisions numerically rather than mirroring only the legal stage.
 rr=rows(hs)
 if ans['rows']!=[list(q) for q in rr]:raise ValueError('numerical frontier differs from independent oracle')
 n=hs.count or 0;soo=hs.rule=='soosyrv8'
 if stage=='triplet':work,leaves=589368,549120
 elif stage in ('swap3','place4'):work,leaves=22668,21120
 elif stage in ('swap4','propose'):leaves=220*max(16,n);work=221+leaves
 else:work=leaves=220*n
 need((ans['evals'],ans['leaves'])==(work,leaves),'work/horizon changed')
 if stage=='swap4':
  v=sorted((r[2] for r in rr),reverse=True)[n-1]
  need(ans['action']==[int(-v>v)],'swap4 picks wrong owner')
def replay(z):
 out=[];need([g['rule'] for g in z]==list(h.RULES),'missing one profile')
 for g in z:
  s=h.Opening(g['rule']);need(g['status']=='complete' and g['exit_codes']=={'A':0,'B':0} and g['cpu']==2 and g['budget_ms']==500 and g['work_cap']==h.LIMIT,'incomplete/overridden scope')
  need(g['source']==h.classic.sha(Path(__file__).with_name('variant_actor.cpp')) and g['pinned_geometry']==h.classic.sha(Path('analysis/rif-policy/rif_actor.cpp')),'unrecognized sources')
  for step in g['phases']:
   stage=s.stage;need(step['request']==h.quest(s) and step['actor']==s.actor and step['stage']==stage and 0<step['ns']<=500_000_000,'history/owner/deadline mismatch')
   test_expected(s,stage,step['result']);h.commit(s,s.actor,step['result'])
  norm=lambda x:json.loads(json.dumps(x))
  need(s.stage=='complete' and norm(s.board)==g['board'] and norm(s.events)==g['events'] and (s.count,s.black,s.white,s.black)==(g['declared'],g['black'],g['white'],g['next_to_move']),'bad negotiated board or role')
  out.append(dict(rule=s.rule,actual_N=s.count,stages=[x[0] for x in s.events],black_to_move=s.black,max_ms=max(x['ns'] for x in g['phases'])/1e6))
 return out
if __name__=='__main__':print(json.dumps(replay(json.loads(Path(sys.argv[1]).read_bytes())),indent=2))
