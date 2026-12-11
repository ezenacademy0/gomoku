"""All process tests use synthetic executables and inert local test-data weights."""
import hashlib,json,os,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
T=Path(__file__).resolve().parents[1]/'tools';sys.path.insert(0,str(T))
import renju_placement_diagnostic as r

FAKE='''#!/usr/bin/env python3
import sys,time
black=False;idx=0;warm=True;board=False
lines=['MESSAGE Load config from "config.toml"','MESSAGE Evaluator set to mix9svq.','MESSAGE mix9svq nnue: load weight from mix9svqrenju_bs15_black.bin.lz4','MESSAGE mix9svq nnue: load weight from mix9svqrenju_bs15_white.bin.lz4']
def echo(x):print(x,flush=True)
def step():
 global idx
 pts=BLACKS if black else [(n,0) for n in (0,2,4,6,8,10,12)]
 if SLOW:time.sleep(1)
 p=pts[idx];idx+=1;echo(f"{p[0]},{p[1]}")
for line in sys.stdin:
 c=line.strip()
 if c=='END':break
 elif c.startswith('START'):
  if IS_RAPFI:
   for s in lines[:2]:echo(s)
  echo('OK')
 elif c=='YXHASHCLEAR':echo('MESSAGE Transposition table cleared.')
 elif c=='RESTART':warm=False;echo('OK')
 elif c.startswith('INFO'):pass
 elif c=='BOARD':board=True
 elif c=='DONE':
  board=False
  if warm:
   if IS_RAPFI:
    for s in lines[2:][:WEIGHTS]:echo(s)
   echo('6,7')
  else:step()
 elif board:pass
 elif c=='BEGIN':black=True;step()
 elif c.startswith('TURN'):step()
'''
class RenjuDiagnostic(unittest.TestCase):
 def init(self,alt=False,badcenter=False,slow=False,weights=2):
  td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);self.root=Path(td.name);d=self.root/'op';d.mkdir();self.ca=self.root/'candidate'
  blacks=[(7,7),(8,7),(9,7),(11,7),(12,7),(10,7)] if alt else [(7+n,7) for n in range(5)]
  if badcenter:blacks[0]=(8,8)
  for opp,q in [(True,d/r.ENGINE),(False,self.ca)]:
   q.write_text(FAKE.replace('BLACKS',repr(blacks)).replace('SLOW',str(slow and not opp)).replace('IS_RAPFI',str(opp)).replace('WEIGHTS',str(weights)));q.chmod(0o700)
  for name in r.OFFICIAL:
   if name!=r.ENGINE:(d/name).write_text('inert test fixture '+name)
  # No command-line override exists. Only this private in-process fake suite
  # supplies fixture pins. No invocation can pick up the real distribution.
  fake={x:r.sha(d/x) for x in r.OFFICIAL};mock=patch.object(r,'OFFICIAL',fake);mock.start();self.addCleanup(mock.stop)
  orig=os.sched_getaffinity(0);self.addCleanup(os.sched_setaffinity,0,orig)
  self.a=SimpleNamespace(state=self.root/'state',cpu=min(orig),candidate=self.ca,candidate_sha=r.sha(self.ca),rapfi_dir=d)
  self.a.scope=r.stage(self.a);self.e=self.a.state/'evidence'
 def test_complete_neural_config_center_and_two_colors(self):
  self.init();self.assertEqual(r.run(self.a),0);a=r.audit(self.e,self.a.scope)
  self.assertEqual((a['scored'],a['counts'],a['advanced_opening'],a['acceptance']),(2,{'win':1,'loss':1,'draw':0},False,False))
  for i in (1,2):
   f=self.e/f'game-{i:02d}.jsonl';vals=r.rawrows(f);g=vals[-1]['game']
   self.assertEqual((g['candidate_color'],g['opening'],g['moves'][0][:2],g['winner']),(i,[],[7,7],1))
   self.assertTrue(r.EXPECTED<=set(next(v['messages'] for v in vals if v['t']=='neural_setup')))
  with self.assertRaises((ValueError,FileExistsError)):r.run(self.a)
  f=self.e/'game-02.jsonl';f.write_text(f.read_text().replace('INFO strength 100','INFO strength 99'))
  with self.assertRaises(ValueError):r.audit(self.e,self.a.scope)
 def test_true_black_foul_white_wins_not_an_engine_report(self):
  self.init(alt=True);self.assertEqual(r.run(self.a),0)
  for i in (1,2):
   g=r.rawrows(self.e/f'game-{i:02d}.jsonl')[-1]['game']
   self.assertEqual((g['winner'],g['status'],g['foul'],g['moves'][-1][:2]),(2,'white_foul_win','overline',[10,7]))
   with self.assertRaises(ValueError):r.replay({**g,'winner':1},i-1)
 def test_missing_white_weight_fails_closed_before_play(self):
  self.init(weights=1);self.assertEqual(r.run(self.a),2);a=r.audit(self.e,self.a.scope)
  self.assertEqual((a['scored'],a['not_started']),(0,[2]));self.assertIn('both Renju weights',a['reason'])
  self.assertEqual(r.rawrows(self.e/'game-01.jsonl')[-1]['game']['moves'],[])
 def test_off_center_attempt_does_not_get_silently_fixed(self):
  self.init(badcenter=True);self.assertEqual(r.run(self.a),2);a=r.audit(self.e,self.a.scope)
  self.assertIn('first move must be Black at center',a['reason']);self.assertEqual(a['not_started'],[2])
 def test_timeout_is_not_a_foul_win_and_no_retry(self):
  self.init(slow=True);self.assertEqual(r.run(self.a),2);a=r.audit(self.e,self.a.scope)
  self.assertEqual((a['scored'],a['not_started']),(0,[2]));self.assertIn('deadline',a['reason'])
  with self.assertRaises((ValueError,FileExistsError)):r.run(self.a)
 def test_release_assets_and_source_identity_mutations_refused(self):
  self.init();q=self.a.state/'private'/'B'/r.WHITE;q.chmod(0o600);q.write_text('changed')
  with self.assertRaisesRegex(ValueError,'changed'):r.run(self.a)
  self.assertFalse((self.e/'started.json').exists())
  with self.assertRaises(ValueError):r.audit(self.e,'0'*64)
if __name__=='__main__':unittest.main()
