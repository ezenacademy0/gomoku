import os,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import rapfi_idle_measure_v2 as d
class Fake:
 def __init__(self):self.commands=[]
 def act(self,phase,c):self.commands.append(c)
class Test(unittest.TestCase):
 def test_registered_no_moves(self):
  f=Fake();phase=[]
  def snap(p,n):phase.append((p,n));return dict(os_limits='match')
  d.sequence(f,snap);self.assertEqual(phase,[(d.ob.STAGES[0],2),(d.ob.STAGES[1],4),(d.ob.STAGES[2],4)])
  self.assertEqual(f.commands,['START 15','ABOUT','YXSHOWHASHUSAGE',*d.OPTIONS,'ABOUT','YXSHOWHASHUSAGE','RESTART','ABOUT','YXSHOWHASHUSAGE'])
  self.assertFalse({'BOARD','BEGIN','TURN','YXHASHCLEAR'} & d.ALL_CMDS);self.assertEqual(set(d.OPTIONS),d.ob.SAFE_OPTIONS)
 def test_envelope_failure_no_proceed(self):
  f=Fake()
  with self.assertRaises(ValueError):d.sequence(f,lambda p,n:dict(os_limits='mismatch'))
  self.assertEqual(f.commands,['START 15','ABOUT','YXSHOWHASHUSAGE'])
 def test_inconclusive_observation_cannot_certify(self):
  f=Fake();p=[];d.sequence(f,lambda ph,n:(p.append(ph) or dict(os_limits='unverified')))
  self.assertEqual(len(p),3)
 def test_unexpected_wire_kept_before_rejection(self):
  class X:
   def send(self,p,c):pass
   def get(self,p):self.seen=['bad reply'];return self.seen[0]
  x=X()
  with self.assertRaises(ValueError):d.IO.act(x,'started_fenced','ABOUT')
  self.assertEqual(x.seen,['bad reply'])
 def test_wire_accepts_only_exact_identity_hash(self):
  class X:
   def send(self,p,c):pass
   def get(self,p):return self.line
  x=X()
  for cmd,good,bad in [('START 15','OK','UNKNOWN'),('ABOUT',d.ob.EXPECTED_ABOUT,'name="Rapfi"'),('YXSHOWHASHUSAGE','MESSAGE Transposition table full: 0.0%','MESSAGE Transposition table full: 207.0%')]:
   x.line=good;d.IO.act(x,'started_fenced',cmd)
   x.line=bad
   with self.assertRaises(ValueError):d.IO.act(x,'started_fenced',cmd)
if __name__=='__main__':unittest.main()
