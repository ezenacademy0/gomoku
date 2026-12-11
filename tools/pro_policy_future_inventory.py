"""Separate POINTERS ONLY: last recorded candidate move not refuted by the five-turn
opponent VCF family before the first all-choice-losing turn. Never eligible gate rows."""
import argparse,json
from pathlib import Path
from freeze_pro_policy_gate import verify_historical,from_xy,all_moves
from pro_policy_gate_grade import HASH as FROZEN
import hashlib
def run(folder,frozen):
 if hashlib.sha256(frozen.read_bytes()).hexdigest()!=FROZEN:raise ValueError('not the frozen gate')
 out=[]
 for (slot,v,c,h),g in zip(verify_historical(folder),json.loads(frozen.read_text())['games']):
  stop=next((p for p,s in g['scanned']if s=='all_legal_moves_lose_in_family'),None)
  p=next((p for p,s in reversed(g['scanned'])if stop and p<stop and s=='recorded_move_has_no_opponent_direct_certificate'),None)
  if p is None:out.append({'slot':slot,'pointer':None});continue
  moves=[from_xy(m)for m in h[:p-1]];black=sum(moves[::2]);white=sum(moves[1::2])
  a,d=(black,white)if c==1 else(white,black)
  m=from_xy(h[p-1]);row=all_moves(a,d,m)
  actual=next(s[1]for s in row['actions']if s[0]==m.bit_length()-1)
  out.append({'slot':slot,'variant':v,'candidate_color':c,'ply':p,'next_all_legal_loss_ply':stop,
              'recorded_grade':actual,'all_legal_counts':row['counts'],'scalar_baseline_grade':row['scalar']['grade']})
 return {'status':'unscored future pointers, explicitly OUTSIDE the closed gate; no model queried',
         'important':'Unknown within one forcing family is not a neutral/drawn minimax value or confirmed save. No selection or A/B is authorized from this inventory.','slots':out}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('folder',type=Path);p.add_argument('frozen',type=Path);a=p.parse_args()
 print(json.dumps(run(a.folder,a.frozen),indent=2))
