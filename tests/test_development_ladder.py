"""Synthetic executable fixtures only. No real candidates/Rapfi or network."""
import hashlib,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
T=Path(__file__).resolve().parents[1]/'tools';sys.path.insert(0,str(T))
import development_ladder as dl

FAKE='''#!/usr/bin/env python3
import sys,time
strong=STRONG; broken=BROKEN; wait=WAIT
state=[];loading=False;warm=True;my=0;turn=0
def reply(s):print(s,flush=True)
def step():
 global turn
 if wait:time.sleep(1)
 if broken:reply("BORK");return
 # Strong always makes an uninterrupted five; weak plays every two cells.
 x=turn if strong else (turn*2)%15;y=(13 if strong else 1)
 turn+=1;reply(f"{x},{y}")
for line in sys.stdin:
 c=line.strip()
 if c.startswith("START"):reply("OK")
 elif c=="RESTART":warm=False;reply("OK")
 elif c=="END":break
 elif c.startswith("INFO"):pass
 elif c=="BOARD":loading=True;state=[]
 elif c=="DONE":
  loading=False
  if warm:reply("6,7")
  else:step()
 elif loading:state.append(c)
 elif c.startswith("TURN"):step()
'''
class LadderTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.d=Path(self.tmp.name)
  self.st=self.d/'state';self.e=self.st/'evidence'
 def cmd(self,*v):
  return subprocess.run([sys.executable,'-B',str(T/'development_ladder.py'),*map(str,v)],capture_output=True,text=True,timeout=15)
 def stage(self,bad=False,wait=False):
  a=self.d/'a';b=self.d/'b'
  for strong,p in [(True,a),(False,b)]:
   p.write_text(FAKE.replace('STRONG',str(strong)).replace('BROKEN',str(strong and bad)).replace('WAIT',str(strong and wait)));p.chmod(0o700)
  c=self.cmd('stage','--state',self.st,'--a',a,'--a-sha',dl.sha(a),'--b',b,'--b-sha',dl.sha(b),'--cpu',min(os.sched_getaffinity(0)))
  self.assertEqual(c.returncode,0,c.stderr);self.sid=c.stdout.strip()
  self.assertEqual(self.audit()['status'],'UNSTARTED')
 def audit(self):
  c=self.cmd('audit','--evidence',self.e,'--scope',self.sid);self.assertEqual(c.returncode,0,c.stderr);return json.loads(c.stdout)
 def go(self):return self.cmd('run','--state',self.st,'--scope',self.sid)
 def test_complete_eight_export_clock_and_tamper(self):
  self.stage();r=self.go();self.assertEqual(r.returncode,0,r.stderr);q=self.audit()
  self.assertEqual((q['scored'],q['points_A'],q['pairs_won_A'],q['gate'],q['rapfi_acceptance']),(8,8,4,'PASS',False))
  self.assertEqual(q['completed_pair_points_A'],[2]*4)
  self.assertNotEqual(self.go().returncode,0)
  f=self.e/'game-03.jsonl';txt=f.read_text().replace('"limit_ms":200','"limit_ms":201',1);f.write_text(txt)
  self.assertNotEqual(self.cmd('audit','--evidence',self.e,'--scope',self.sid).returncode,0)
 def test_real_fake_timeout_and_protocol_failure_stop_without_resampling(self):
  for bad in [True,False]:
   with self.subTest(bad=bad):
    self.st=self.d/('s'+str(int(bad)));self.e=self.st/'evidence';self.stage(bad=bad,wait=not bad)
    r=self.go();self.assertEqual(r.returncode,2,r.stdout);q=self.audit()
    self.assertEqual((q['status'],q['gate'],q['scored'],q['not_started']),('STOPPED','NO_DECISION',0,list(range(2,9))))
    self.assertIn('invalid move response' if bad else 'deadline',q['reason']);self.assertNotEqual(self.go().returncode,0)
    if not bad:
     failures=[v for v in dl.rawrows(self.e/'game-01.jsonl') if v.get('t')=='request_failure'];self.assertEqual(len(failures),1);self.assertGreaterEqual(failures[0]['observed_ns'],200000000)
 def test_interrupted_or_changed_binary_never_launches_again(self):
  self.stage();b=self.st/'private'/'A'/'engine';b.chmod(0o700);b.write_bytes(b.read_bytes()+b'\n')
  r=self.go();self.assertNotEqual(r.returncode,0);self.assertIn('binary changed',r.stderr)
  (self.e/'started.json').write_text(json.dumps({'scope_sha256':self.sid})+'\n');q=self.audit();self.assertEqual((q['status'],q['gate']),('UNSEALED','NO_DECISION'))
 def test_exact_five_not_six_and_threshold(self):
  # Black joins XXX_XX into six, should not win. Opening is prescribed; use cells well away from it.
  m=[]; blacks=[(0,0),(1,0),(2,0),(4,0),(5,0),(3,0)]; whites=[(0,14),(2,14),(4,14),(6,14),(8,14)]
  for j,pt in enumerate(blacks):
   m.append([*pt,10000])
   if j<len(whites):m.append([*whites[j],10000])
  g={'id':1,'pair':1,'candidate_color':1,'opening':dl.policy()['pairs'][0],'moves':m,'winner':0,'status':'incomplete'}
  self.assertIsNone(dl.independent(g,0))
  with self.assertRaises(ValueError):dl.independent({**g,'status':'won','winner':1},0)
  self.assertEqual(dl.summarize([1,1,1,1,0,1,1,0],True)['gate'],'NOT_MET') # six points, only two won pairs
  self.assertEqual(dl.summarize([1,1,1,1,1,1,0,0],True)['gate'],'PASS')
  self.assertEqual(dl.summarize([1]*7,False)['gate'],'NO_DECISION')
 def test_preregistered_openings_neither_reused_nor_symmetry_duplicates(self):
  roots={tuple(sorted((abs(o[1][0]-7),abs(o[1][1]-7)))) for o in dl.OPEN}
  self.assertEqual(roots,{(1,2),(0,2),(2,2),(1,3)});self.assertFalse(roots&{(0,1),(1,1)})
  self.assertTrue(all(len(o)==len(set(o))==4 and o[0]==(7,7) for o in dl.OPEN))
if __name__=='__main__':unittest.main()
