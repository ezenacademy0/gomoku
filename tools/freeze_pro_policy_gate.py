"""Predeclared exhaustive direct-VCF gate; Python-only, no candidate process. Zero-based x,y."""
import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from audit_standard_vcf import (WINDOWS,FULL,DIRECTIONS,cell,members,from_xy,xy,ray_win,
                                ray_wins,verify)
from pro_opening import ProReferee
H=5
PREREG='b308c2c75ec9417274a83ae685e5a8d136636a7d656e0e5ba321e7c2460a73d2'
SOURCE='811c02dc78fa20e37c5d08327aec034706c88c294f2466b8c5a0158151f3b122'
EXPECTED_GAMES=['9dc460d21c8522dbdeb022d310117ba1e6f18a3cc7dce43e54a93686dcbb6b0d','5038c1be20f29e1cba9198195dd66a288f827c69e70b3792044bb75e622648ad','219ec326a8b95f669c7410f6cffbfd6e4df2ce88076b810a5277a8d00702876a','7e52b7a0e27f62bc255759bd7db96abea0ba0318d62a4be8c71e5944e79ed275']
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
@lru_cache(maxsize=8192)
def endings(a,d):
 out=0
 for w,g in WINDOWS:
  if not (d&w or a&g):
   z=w&~a
   if z.bit_count()==1:out|=z
 return out
@lru_cache(maxsize=8192)
def pairs(a,d):
 out={}
 for w,g in WINDOWS:
  if d&w or a&g:continue
  z=w&~a
  if z.bit_count()==2:
   m=z&-z;n=z^m
   out[m]=out.get(m,0)|n;out[n]=out.get(n,0)|m
 return tuple(sorted(out.items(),key=lambda t:(-t[1].bit_count(),t[0])))
@lru_cache(maxsize=65536)
def bounded(a,d,left):
 w=endings(a,d)
 if w:return ((w&-w,(0,)),)
 if left<2:return ()
 danger=endings(d,a)
 for m,z in pairs(a,d):
  if danger&~m:continue
  ends=tuple(members(z))
  if len(ends)>1:return ((m,ends),)
  if left>2:
   cont=bounded(a|m,d|z,left-1)
   if cont:return ((m,ends),)+cont
 return ()
def shortest(a,d,h=H):
 for k in range(1,h+1):
  l=bounded(a,d,k)
  if l:return l
 return ()
def own_at(a,d,m):
 if ray_win(a|m,m):return ((m,(0,)),)
 b=a|m
 if endings(d,b):return ()
 z=endings(b,d)
 if not z:return ()
 ends=tuple(members(z))
 if len(ends)>1:return ((m,ends),)
 l=shortest(b,d|z,H-1)
 return ((m,ends),)+l if l else ()
def idx(b):return b.bit_length()-1
def encode(l):return [[idx(m),[] if z==(0,) else [idx(q)for q in z]]for m,z in l]
def horizon(l):return len(l)+(1 if len(l[-1][1])>1 else 0) if l else None
def axis(a,m):
 x,y=xy(m);best=1
 for dx,dy in DIRECTIONS:
  length=1
  for k in (-1,1):
   n=1
   while a&cell(x+dx*k*n,y+dy*k*n):length+=1;n+=1
  best=max(best,min(4,length))
 return best
def scalar(a,d,m,w,dw):
 x,y=xy(m);z=endings(a|m,d);dz=endings(d|m,a)
 return (int(bool(m&w)),int(bool(m&dw)),min(2,(z&~w).bit_count()),min(2,(dz&~dw).bit_count()),
         max(axis(a,m),axis(d,m)),-max(abs(7-x),abs(7-y)),-idx(m))
def verify_historical(folder):
 man=json.loads((folder/'manifest.json').read_text());receipt=json.loads((folder/'receipt.json').read_text())
 assert man['candidate']==SOURCE and receipt['slots']==['complete']*4 and receipt['state']=='complete'
 games=[]
 for i,(variant,c) in enumerate([('pro',1),('pro',2),('long-pro',1),('long-pro',2)],1):
  f=folder/f'game-{i:02d}.jsonl';assert sha(f)==receipt['files'][f.name]==EXPECTED_GAMES[i-1]
  events=[json.loads(l)for l in f.read_text().splitlines()]
  start,=[r for r in events if r['t']=='start'];finish,=[r for r in events if r['t']=='finish']
  assert start['slot']==man['slots'][i-1] and start['slot']['variant']==variant and start['slot']['side']==c and start['slot']['number']==i
  assert finish['status']=='complete' and finish['id']==start['slot']['id']
  ref=ProReferee(variant);hist=[]
  for ply,t in enumerate((e for e in events if e['t']=='admitted'),1):
   q=t['xy'];side=1+(ply-1)%2
   assert t['ply']==ply and t['color']==side and (t['actor']=='candidate')==(side==c)
   ref.play(*q,side);hist.append(q)
  assert ref.done and ref.winner==finish['winner']
  games.append((i,variant,c,hist))
 return games
def all_moves(a,d,actual):
 bank=[];indices={};actions=[];by={};w=endings(a,d);dw=endings(d,a)
 best_index=None;best_tuple=None
 for m in members(FULL&~(a|d)):
  # A game-ending candidate move has no subsequent legal opponent turn.
  our=own_at(a,d,m);their=() if ray_win(a|m,m) else shortest(d,a|m)
  assert not (our and their)
  def register(l,at,df):
   if not l:return None
   assert horizon(l)<=H
   verify(at,df,l)
   if l not in indices:indices[l]=len(bank);bank.append(encode(l))
   return indices[l]
  ours=register(our,a,d);theirs=register(their,d,a|m)
  g='W'if our else 'L'if their else 'U'
  row=[idx(m),g,ours,theirs];actions.append(row);by[idx(m)]=g
  s=scalar(a,d,m,w,dw)
  if best_tuple is None or s>best_tuple:best_tuple=s;best_index=idx(m)
 return {'actions':actions,'certificates':bank,'counts':{g:list(by.values()).count(g)for g in ('W','L','U')},
         'scalar':{'cell':best_index,'grade':by[best_index],'features':best_tuple},
         'own_immediate_cells':list(map(idx,members(w))),'opponent_immediate_cells':list(map(idx,members(dw)))}
def run(folder):
 assert sha(ROOT/'analysis/pro_policy_blind_prereg.md')==PREREG
 results=[]
 for i,variant,c,hist in verify_historical(folder):
  sel=None;scan=[];stones={1:0,2:0}
  for ply,q in enumerate(hist,1):
   side=1+(ply-1)%2;m=from_xy(q);a=stones[side];d=stones[3-side]
   if side==c and ply>=8:
    losing=()if ray_win(a|m,m)else shortest(d,a|m)
    if losing:
     verify(d,a|m,losing);all_data=all_moves(a,d,m)
     if all_data['counts']['L']<len(all_data['actions']):
      root_tags=[]
      if all_data['own_immediate_cells']:root_tags.append('own_immediate_available')
      if len(all_data['opponent_immediate_cells'])==1:root_tags.append('single_mandatory_parry_unless_counterwin')
      if len(all_data['opponent_immediate_cells'])>1:root_tags.append('multiple_current_opponent_wins')
      root_tags.append('actual_gives_1turn' if horizon(losing)==1 else 'actual_gives_2turn' if horizon(losing)==2 else 'actual_gives_3to5turn')
      sel={'ply':ply,'history':hist[:ply-1],'actual_cell':idx(m),'actual_loss_turns':horizon(losing),
           'control_tags':root_tags,**all_data}
      scan.append([ply,'selected']);break
     scan.append([ply,'all_legal_moves_lose_in_family'])
    else:scan.append([ply,'recorded_move_has_no_opponent_direct_certificate'])
   stones[side]|=m
  results.append({'slot':i,'variant':variant,'candidate_color':c,'game_plies':len(hist),'scanned':scan,'selected':sel})
 return {'version':1,'prereg_sha256':PREREG,'source_candidate_sha256':SOURCE,'game_sha256':EXPECTED_GAMES,'attacker_turn_bound':H,
         'encoding':'cell=15*y+x. actions=[cell, grade(W own forced win / L opponent direct win / U unknown), own witness or null, opponent witness or null]. Each witness=[attack,[immediate win ends]], [] means a terminal exact five.',
         'games':results}
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('record_dir',type=Path);p=a.parse_args()
 print(json.dumps(run(p.record_dir),separators=(',',':')))
