"""Further G2 transpositions, using only the canonical two completed games."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tools'))
import audit_fresh_quiet as f
import audit_standard_vcf as v
def derive():
 g=f.canonical()[1];a=d=0
 for i,(x,y,_) in enumerate(g['moves'][:11]):
  if i%2:a|=v.cell(x,y)
  else:d|=v.cell(x,y)
 result=f.audit(g)
 early=[x for x in result['earlier_selected_positions'] if x['ply']==12]
 alt={v.from_xy(x['cell']) for x in early if x['result']=='verified loss' and x['root_proof'][:2]==('all_replies',[8,6])}
 assert {tuple(v.xy(t)) for t in alt}=={(5,2),(5,4),(5,7)}
 pair=(v.cell(4,9),v.cell(3,10));q=v.cell(8,6)
 rows=[];plain=0
 for m in v.members(v.FULL&~(a|d)):
  line=v.solve(d,a|m,7)
  if line:
   v.verify(d,a|m,line);plain+=1;continue
  if m in alt:continue
  if m not in pair:raise ValueError('unexpected survivor')
  reply=pair[1] if m==pair[0] else pair[0]
  if v.ray_wins(a|m,d)!=reply or v.ray_wins(d,a|m):raise ValueError('not forced')
  totranspose=[];count=0
  for w in v.members(v.FULL&~(a|m|d|reply)):
   if v.ray_win(a|m|w,w):raise ValueError('immediate defender win')
   L=v.solve(d|reply,a|m|w,7)
   if L:
    v.verify(d|reply,a|m|w,L); count+=1
    continue
   if w not in alt:raise ValueError('unproved alternative')
   # After actual A=m,B=reply,A=w, B=q reaches precisely the same nonterminal
   # A-to-play position as the already universal subtree A=w, B=q, A=m, B=reply.
   if v.ray_win(d|reply|q,q) or (v.ray_wins(a|w|m,d|q)!=reply) or v.ray_wins(d|q,a|w|m):raise ValueError('subtree did not force reply')
   state1=(a|m|w,d|reply|q); state2=(a|w|m,d|q|reply)
   if state1!=state2:raise ValueError('transposition mismatch')
   totranspose.append(v.xy(w))
  rows.append(dict(white12=v.xy(m),black13=v.xy(reply),white14_direct_losses=count,
    white14_reaching_identical_verified_subtree_after_B15_8_6=totranspose))
 return dict(source='canonical game 2',attacker_turn_bound=7,white12_legal=214,white12_direct_loss=plain,
   white12_quiet_compound_verified=[v.xy(t) for t in sorted(alt)],white12_checking_alternatives=rows,
   earlier='Recorded W10 [4,5], B11 [5,3] leads to W12 with every legal move proved losing.')
if __name__=='__main__':print(json.dumps(derive(),indent=2))
