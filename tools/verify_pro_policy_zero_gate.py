"""Independent ray-only negative oracle and all-response certificates for the empty four-slot gate."""
import argparse,hashlib,json
from functools import lru_cache
from pathlib import Path
from audit_standard_vcf import DIRECTIONS,FULL,cell,from_xy,members,ray_wins,verify,xy
from freeze_pro_policy_gate import verify_historical,all_moves,idx,ROOT
DATA='4d3144072577b26a77ee5a9138d3e261fd89d1b9e3038de2ccb2cd7476d6c652'
@lru_cache(maxsize=4096)
def immediate(a,d):return ray_wins(a,d)
RAYS={}
for y in range(15):
 for x in range(15):
  m=cell(x,y);axes=[]
  for dx,dy in DIRECTIONS:
   line=[cell(x+k*dx,y+k*dy) for k in range(-4,5)]
   sides=[(k,q)for k,q in zip(range(-4,5),line)if k and q]
   # Two length-5 exact guards can be as far as +5/-5 from the new point.
   rays=[cell(x+k*dx,y+k*dy)for k in range(-6,7)]
   axes.append((sum(q for _,q in sides),sides,rays))
  RAYS[m]=axes
def new_ends(a,d,m):
 out=0
 for vicinity,sides,line in RAYS[m]:
  if (a&vicinity).bit_count()<3:continue
  # Geometry only: insert m and q, walk both directions from m, and require
  # that the maximal run has EXACT length 5 and includes q's index offset.
  for k,q in sides:
   if q&(a|d):continue
   stones=a|m|q;lo=hi=0
   while lo>-6 and stones&line[lo-1+6]:lo-=1
   while hi<6 and stones&line[hi+1+6]:hi+=1
   if hi-lo+1==5 and lo<=k<=hi:out|=q
 return out
@lru_cache(maxsize=16384)
def exists(a,d,h):
 if immediate(a,d):return True
 if h==1:return False
 danger=immediate(d,a)
 if danger.bit_count()>1:return False
 for m in members(danger or (FULL&~(a|d))):
  z=new_ends(a,d,m)
  if z.bit_count()>1:return True
  if z and h>2 and exists(a|m,d|z,h-1):return True
 return False
def gen(folder,freeze):
 assert hashlib.sha256(freeze.read_bytes()).hexdigest()==DATA
 fixed=json.loads(freeze.read_text());ev=[];total=0;neg=0
 for (slot,var,c,h),g in zip(verify_historical(folder),fixed['games']):
  assert g['selected'] is None
  S={1:0,2:0};scanned=dict(g['scanned']);cases=[];count=0
  for p,q in enumerate(h,1):
   side=1+(p-1)%2;m=from_xy(q);a=S[side];d=S[3-side]
   if side==c and p>=8:
    b=a|m
    # All four archived candidate actual moves in a qualifying review are
    # nonterminal; terminal candidate wins would be immediate nonloss instead.
    assert not (immediate(a,d)&m)
    actual=exists(d,b,5)
    assert actual==(scanned[p]=='all_legal_moves_lose_in_family'),(slot,p,actual)
    if not actual:neg+=1
    else:
     row=all_moves(a,d,m);assert row['counts']['L']==len(row['actions'])
     def unpack(v):
      return tuple((1<<i,tuple(1<<k for k in qs) if qs else (0,))for i,qs in v)
     # Witnesses verified anew by full maximal rays including opponent replies.
     bank=[unpack(v)for v in row['certificates']]
     by=[[]for _ in bank]
     for i,s,own,opp in row['actions']:
      assert own is None and s=='L';verify(d,a|(1<<i),bank[opp]);by[opp].append(i)
     counts=len(row['actions']);total+=counts
     cases.append({'ply':p,'all_legal':counts,'actual_cell':idx(m),'certificate_groups':
                  [[v,ns]for v,ns in zip(row['certificates'],by)if ns]})
    count+=1
   S[side]|=m
  ev.append({'slot':slot,'scanned_candidate_turns':count,'all_losing_cases':cases})
 return {'dataset_sha256':DATA,'selections':0,'zero_opponent_certificate_on_actual':neg,
         'direct_witnesses_over_all_moves':total,'groups':ev,
         'outcome':'No eligible boards. No engine call, no policy activation measurement, and no comparative strength inference.'}
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('folder',type=Path);a.add_argument('frozen',type=Path)
 p=a.parse_args();print(json.dumps(gen(p.folder,p.frozen),separators=(',',':')))
