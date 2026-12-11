"""Run from the repository root: python3 tools/audit_fresh_quiet.py
Historical 500ms exact-five review (no engine). All cells are 0-based x,y.
"""
import json,sys,hashlib
from functools import lru_cache
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tools'))
import audit_standard_vcf as v
v.solve=lru_cache(32768)(v.solve)
v.direct=lru_cache(16384)(v.direct)
v.ray_wins=lru_cache(16384)(v.ray_wins)
sha=lambda x:hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
points=lambda x:[v.xy(k) for k in v.members(x)]
H=7
def canonical():
 path=Path('benchmarks/standard-deep-v3-500ms.jsonl')
 raw=path.read_bytes()
 if hashlib.sha256(raw).hexdigest()!='27a3e23e928a1446fb7613e12581bf439122529383558361c5a0f3afdb654943':
  raise ValueError('frozen published pilot file changed')
 rows=[json.loads(line) for line in raw.splitlines()]
 hdr=rows[0]
 if hdr.get('candidate_sha256')!='3d14ce1f76173a170e16fed0acc31d66e7d854334bd21de6bbb888e04f3b3f47' or hdr.get('rule')!='standard' or hdr.get('size')!=15 or hdr.get('turn_ms')!=500:raise ValueError('scope mismatch')
 games=[x for x in rows[1:] if x.get('status')=='won']
 if [x['id'] for x in games]!=[1,2]:raise ValueError('unexpected completed games')
 keys='candidate_color diagnostics id moves opening pair status type winner'.split()
 result=[{k:x[k] for k in keys} for x in games]
 ids=[hashlib.sha256((json.dumps(g,sort_keys=True,separators=(',',':'))+'\n').encode()).hexdigest() for g in result]
 if ids!=['7cf846d1ca6685ad5c19d1a4cb2c62696708058e667ae8f000706992257bf96e','7d0bfd368d4fd6ee22a3398b5d3c3a938d3dc3a835bf6e68286c90c82f60446c']:raise ValueError('canonical games do not match')
 return result
def audit(g):
 raw=(json.dumps(g,sort_keys=True,separators=(',',':'))+'\n').encode();gid=g['id'];color=g['candidate_color']
 if (gid not in (1,2) or color!=gid or g['status']!='won' or g['winner']==color or g['opening']): raise ValueError('unexpected pilot record')
 ms=[v.cell(x,y) for x,y,t in g['moves']];a=d=0;states={};own_vcf=[];after_direct=[];sweeps=[]
 for i,m in enumerate(ms):
  side=1+i%2
  if m==0 or m&(a|d) or v.ray_win((a if color==side else d)|m,m)!=(i==len(ms)-1):raise ValueError('invalid terminal history')
  if side==color:
   states[i+1]=a,d,m
   line=v.shortest(a,d,H)
   if line: v.verify(a,d,line);own_vcf.append([i+1,v.encode(line)])
   line=v.shortest(d,a|m,H)
   if line: v.verify(d,a|m,line);after_direct.append(dict(ply=i+1,move=v.xy(m),ms=round(g['moves'][i][2]/1e6,2),witness=v.encode(line)))
   a|=m
  else: d|=m
 # Quiet attacker moves are *only proposed* in this restricted retrospective recipe.
 # Checked cover passes only if every legal candidate move is itself proved to lose.
 # No array indexes are treated as moves, and branch transpositions share cached results.
 plans=({45:(7,4),47:(7,5),49:(8,5)} if gid==1 else {8:(8,5),10:(5,3),12:(8,6),14:(8,8),16:(8,8)})
 # At G2 W14, the two otherwise quiet reply squares (4,9),(3,10) are counter-fours
 # even after B[8,8]; choose forced square before consulting the next quiet proposal.
 @lru_cache(60000)
 def after(a,d,m,p,until):
  am=a|m
  if v.ray_win(am,m):return None
  line=v.solve(d,am,H)
  if line:
   v.verify(d,am,line);return ('direct',sha(v.encode(line)))
  if p>=until:return None
  f=v.direct(am,d)
  if f.bit_count()>1:return None
  r=f if f else (v.cell(*plans[p]) if p in plans else 0)
  if not r or r&(am|d):return None
  if v.ray_win(d|r,r):return ('terminal',v.xy(r))
  cover=[]
  for k in v.members(v.FULL&~(am|d|r)):
   nxt=after(am,d|r,k,p+2,until)
   if nxt is None:return None
   cover.append([v.xy(k),nxt])
  if not cover:return None
  return ('all_replies',v.xy(r),len(cover),sha(cover))
 # Prefer a checked universal result with explicit cover only at relevant positions.
 target=([51,53,55] if gid==1 else [14,16,18])
 for p in target:
  a,d,m=states[p];rows=[];ss=[];dd=0;compound=[];lim=(55 if gid==1 else 18)
  for k in v.members(v.FULL&~(a|d)):
   pr=after(a,d,k,p,lim)
   if pr is None:ss.append(v.xy(k))
   elif pr[0]=='direct':dd+=1
   else:compound.append([v.xy(k),pr])
   rows.append([v.xy(k),pr])
  sweeps.append(dict(ply=p,played=v.xy(m),responses=len(rows),direct=dd,compound=compound,unknown=ss,matrix_sha=sha(rows)))
 samples=[]
 for p,coords in (([(47,[(5,4),(7,5),(8,5)]),(49,[(7,2)])] if gid==1 else [(8,[(5,8),(8,5),(6,6)]),(10,[(4,5),(7,5),(9,5)]),(12,[(5,2),(5,4),(5,7)]),(18,[(6,6),(8,7),(3,8)])])):
  a,d,m=states[p]
  for x,y in coords:
   k=v.cell(x,y)
   if k&(a|d):continue
   pr=after(a,d,k,p,55 if gid==1 else 18)
   samples.append(dict(ply=p,cell=[x,y],selected=k==m,elapsed_ms_if_selected=round(g['moves'][p-1][2]/1e6,2) if k==m else None,
     root_proof=pr,first_restricted_quiet=list(plans[p]) if p in plans else None,result='verified loss' if pr else 'unknown'))
 return dict(id=gid,candidate_color=color,final_ply=len(ms),raw_sha=hashlib.sha256(raw).hexdigest(),positions=len(states),
             offensive_vcf=own_vcf,actual_opponent_direct=after_direct,reply_sweeps=sweeps,earlier_selected_positions=samples)
if __name__=='__main__':
 print(json.dumps(dict(attacker_turn_bound=H,scope='Only opponent setup choices restricted. Verified ray/counterwin after every direct positive; all legal replies covered before a universal positive. Unknown does not mean viable, and earlier positive need not be first possible error.',games=[audit(x) for x in canonical()]),indent=2))
