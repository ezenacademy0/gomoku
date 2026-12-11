import json,unittest
from pathlib import Path
from replay_rif_terminal import replay
F=Path(__file__).with_name('official-once.json')
class Replay(unittest.TestCase):
 def test_complete_and_unequal_nodes_labeled(self):
  r=replay(json.loads(F.read_bytes()));self.assertTrue(r['verified']);self.assertFalse(r['equal_nodes'])
 def test_damaged_trace_status_timeout_exit_mask_w6_score(self):
  for mutation in ['partial','exit','late','badmask','stale-board','wrong-score','partial-pv']:
   with self.subTest(mutation):
    z=json.loads(F.read_bytes())
    if mutation=='partial':z['status']='incomplete'
    elif mutation=='exit':z['exit_code']=1
    elif mutation=='late':z['shared_elapsed_ns']=500_000_001
    elif mutation=='badmask':
     i=next(i for i,r in enumerate(z['transcript']) if r[0]=='send' and r[1].startswith('YXBLOCK\n'));z['transcript'][i][1]=z['transcript'][i][1].replace('0,0\n','')
    elif mutation=='stale-board':
     i=max(i for i,r in enumerate(z['transcript']) if r[0]=='send' and r[1].startswith('BOARD\n'));z['transcript'][i][1]=z['transcript'][i][1].replace('9,8,2','8,6,2')
    elif mutation=='wrong-score':z['fifth_black_pov'][0]['black_score']*=-1
    else:
     i=next(i for i,r in enumerate(z['transcript']) if r==['recv','INFO PV DONE']);del z['transcript'][i]
    with self.assertRaises(ValueError):replay(z)
if __name__=='__main__':unittest.main()
