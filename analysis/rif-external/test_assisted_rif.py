import time,unittest
import assisted_rif as a
def static(k):
 return [f'MESSAGE Static Eval[Black]: {k+1000} (WDL 42.20, SF 200.00)',f'MESSAGE Evaluator Eval[Black]: {k} WR: 0.41 LR: 0.39 DR: 0.20']
def row(i,n,root,sc,depth=3):
 return [f'INFO PV {i}',f'INFO NUMPV {n}',f'INFO DEPTH {depth}','INFO SELDEPTH 3','INFO NODES 4','INFO TOTALNODES 18','INFO TOTALTIME 2','INFO SPEED 2000',f'INFO EVAL {sc}','INFO WINRATE 0.5',f'INFO BESTLINE {root[0]},{root[1]} 0,0','INFO PV DONE']
class Fake:
 def __init__(self,static_values=(),pvs=()):self.static_values=iter(static_values);self.pvs=iter(pvs);self.actions=[]
 def ask(self,cmds,test,deadline):
  self.actions.append(cmds)
  if test=='about':return static(next(self.static_values)),'name="FAKE"'
  pts,sc=next(self.pvs);lines=['MESSAGE Transposition table cleared.']
  for i,(p,v) in enumerate(zip(pts,sc)):lines+=row(i,len(pts),p,v)
  lines+=['MESSAGE Depth 3-3 | Eval 1 | Time 2ms | FAKE']
  return lines,f'{pts[0][0]},{pts[0][1]}'
def state(take=False):
 s=a.Opening('rif');s.triplet('A',((7,7),(7,8),(8,7)));s.swap('B',take);return s
class Checks(unittest.TestCase):
 def test_26_class_coverage_and_tie_break(self):
  s=a.Opening('rif');v=[32]*26;v[4]=-1;v[9]=1;io=Fake(v)
  o=a.external(s,io,1);self.assertEqual(o['action'],o['scored'][4][:3]);self.assertEqual(len(io.actions),26)
  self.assertEqual(len({tuple(x[:3]) for x in o['scored']}),26)
  a.apply(s,'A',o);self.assertEqual(s.stage,'swap3')
  with self.assertRaises(StopIteration):a.external(a.Opening('rif'),Fake(v[:-1]),1)
 def test_raw_black_no_second_sign_flip(self):
  self.assertEqual(a.static_score(static(-8)),-8)
  for v,want in [(63,1),(-63,0),(0,0)]:
   s=a.Opening('rif');s.triplet('A',((7,7),(7,6),(6,6)))
   o=a.external(s,Fake([v]),1);self.assertEqual(o['action'],[want]);a.apply(s,'B',o);self.assertEqual(s.black,'B' if want else 'A')
  for bad in [static(0)+static(1),static(0)[:1], [x.replace('Eval[Black]','Eval[White]') for x in static(0)]]:
   with self.assertRaises(ValueError):a.static_score(bad)
 def test_true_W4_B5_then_Wchoice_and_unmasked_W6(self):
  for take in (False,True):
   s=state(take);I=Fake(pvs=[([(6,6)],[-4]), ([(8,6),(9,8)],[12,5]), ([(8,6),(9,8)],[20,-7]), ([(8,6)],[-5])])
   for stage in ('place4','propose','choose'):
    self.assertEqual(s.stage,stage);who=s.actor;o=a.external(s,I,1)
    if stage=='propose':self.assertEqual(o['action'],[a.c.cell((8,6)),a.c.cell((9,8))])
    if stage=='choose':self.assertEqual(o['action'],[a.c.cell((9,8)),a.c.cell((8,6))])
    a.apply(s,who,o)
   self.assertEqual(s.stage,'complete');self.assertEqual(s.board[-2:],[(9,8,1),(8,6,2)])
   self.assertIn('YXBLOCKRESET',I.actions[-1]);self.assertEqual(I.actions[-1][-1].splitlines()[-2],'9,8,2')
   self.assertNotIn('8,6,2',I.actions[-1][-1].splitlines())
 def test_symmetry_ties_incomplete_and_unowned(self):
  s=a.Opening('rif');s.triplet('A',((7,7),(7,8),(7,6)));s.swap('B',False);s.fourth('B',(7,5))
  with self.assertRaises(ValueError):a.external(s,Fake(pvs=[([(6,7),(8,7)],[11,10])]),1)
  for pts,vs in [([(6,7),(5,5)],[9,9]),([(6,7)],[2]),([(6,7),(6,7)],[9,3])]:
   with self.assertRaises(ValueError):a.external(s,Fake(pvs=[(pts,vs)]),1)
  with self.assertRaises(ValueError):a.apply(s,'B',{'action':[40,41]})
 def test_shared_clock_rejects_before_any_writes_and_bad_transcript(self):
  obj=a.Live.__new__(a.Live)
  with self.assertRaisesRegex(ValueError,'cutoff'):obj.ask(['TRACESEARCH'],'about',time.monotonic_ns()-1)
  for bad in [dict(cmd=['ABOUT'],expect='about',lines=['ERROR broken'],answer='name="stub"'),dict(cmd=['SWAP2BOARD'],expect='about',lines=[],answer='name="stub"')]:
   with self.assertRaises(ValueError):a.Replay([bad]).ask(['ABOUT'],'about',1)
if __name__=='__main__':unittest.main()
