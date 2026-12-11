import unittest
import rif_terminal as r
def group(idx,pt,count=2,value='5',depth=3,reply=(4,4)):
 b=[f'INFO PV {idx}']
 for key,val in [('NUMPV',count),('DEPTH',depth),('SELDEPTH',3),('NODES',5),('TOTALNODES',55),('TOTALTIME',1),('SPEED',1000),('EVAL',value),('WINRATE',.5),('BESTLINE',f'{pt[0]},{pt[1]} {reply[0]},{reply[1]}')]: b.append(f'INFO {key} {val}')
 return b+['INFO PV DONE']
final=['MESSAGE Depth 3-3 | Eval 5 | Time 1ms | x']
def events():return group(0,r.OFFERS[0],value='70')+group(1,r.OFFERS[1],value='-23')+final
class Fixture(unittest.TestCase):
 def record(self,lines):return r.read_pvs(lines,r.BOARD4,r.OFFERS,2,1)
 def test_white_chooses_lower_black_both_seats(self):
  v=self.record(events())
  for swap in (False,True):
   s=r.fixture(swap);q=r.choose(s,v,r.OFFERS[0]);self.assertEqual(q,r.OFFERS[1])
   with self.assertRaises(ValueError):s.select(s.black,q,(4,4))
   s.select(s.white,q,(4,4));self.assertEqual(s.board[-2:],[(*r.OFFERS[1],1),(4,4,2)])
 def test_white_node_score_sign_and_offer_remains_unplaced(self):
  s=r.fixture();q=r.OFFERS[0];w=r.OFFERS[1];base=r.BOARD4+(q,)
  v=r.read_pvs(group(0,w,1,value='45')+final,base,None,1,2)
  self.assertEqual(v[w]['black_score'],-45);s.select(s.white,q,w)
 def test_mates(self):
  for s,t in [('-M1','-M8'),('-M8','-200'),('-200','+M8'),('+M8','+M1')]:self.assertLess(r.score(s),r.score(t))
  for s in ('VAL_NONE','-VAL_INF','+M*','-M*','+M501','30000','3.1','+12'):
   with self.assertRaises(ValueError):r.score(s)
 def test_incomplete_unequal_duplicate_missing(self):
  for bad in [events()[:-2]+final,events()[:-1],group(0,r.OFFERS[0])+final,
              group(0,r.OFFERS[0])+group(1,r.OFFERS[1],depth=2)+final,
              group(0,r.OFFERS[0],count=1)+group(1,r.OFFERS[1])+final,
              group(0,r.OFFERS[0])+group(1,r.OFFERS[0])+final,
              group(0,r.OFFERS[0])+group(1,(0,0))+final,
              events()+['INFO PV 0'],[l for l in events() if 'INFO NODES' not in l]]:
   with self.assertRaises(ValueError):self.record(bad)
 def test_tie_and_wrong_final(self):
  v=self.record(group(0,r.OFFERS[0])+group(1,r.OFFERS[1])+final)
  with self.assertRaises(ValueError):r.choose(r.fixture(),v,r.OFFERS[0])
  with self.assertRaises(ValueError):r.choose(r.fixture(),self.record(events()),r.OFFERS[1])
 def test_illegal_and_non_equivalent_offers(self):
  with self.assertRaises(ValueError):r.board_ok(r.BOARD4+(r.BOARD4[0],))
  s=r.Opening('rif');s.triplet('A',[(7,7),(7,8),(7,6)]);s.swap('B',False);s.fourth(s.white,(7,5))
  with self.assertRaises(ValueError):s.offer(s.black,[(6,7),(8,7)])
  with self.assertRaises(ValueError):self.record(group(0,r.OFFERS[0],reply=r.OFFERS[0])+group(1,r.OFFERS[1])+final)
  s=r.fixture()
  with self.assertRaises(ValueError):s.select(s.white,r.OFFERS[0],r.OFFERS[0])
if __name__=='__main__':unittest.main()
