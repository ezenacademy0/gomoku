import copy,json,os,subprocess,unittest
from pathlib import Path
import negotiate_variants as h
import replay_variants as r
ROOT=Path(__file__).resolve().parent
BIN=os.environ.get('VARIANT_ACTOR')
def record():return json.loads((ROOT/'candidate_openings.json').read_bytes())
def candidate(s,who=None):
 p=subprocess.run([BIN,who or s.actor],input=h.quest(s)+'\nEND\n',capture_output=True,text=True,timeout=2,check=True)
 return json.loads(p.stdout)
class Rules(unittest.TestCase):
 def test_full_oracle_and_legal_actions(self):
  z=r.replay(record());self.assertEqual([(x['actual_N'],len(x['stages'])) for x in z],[(1,5),(1,6)])
 def test_wrong_owner_missing_declaration_or_partial_evaluation(self):
  for mode in ('actor','N','score','late','exits','right','frontier'):
   z=record()
   if mode=='actor':z[1]['phases'][3]['actor']='B'
   if mode=='N':z[0]['phases'][0]['result']['action'][-1]=2
   if mode=='score':z[1]['phases'][2]['result']['rows'][10][2]+=2
   if mode=='late':z[0]['phases'][1]['ns']=500000001
   if mode=='exits':z[1]['exit_codes']['B']=1
   if mode=='right':z[1]['phases'].pop(3)
   if mode=='frontier':z[0]['phases'][0]['result']['rows'].pop()
   with self.subTest(mode):
    with self.assertRaises(ValueError):r.replay(z)
 def test_true_swap_pov_control(self):
  # Soosyrv White choosing the fourth can be assigned either color after the
  # second swap, hence minimizes |v|; current Black swaps iff that v is negative.
  s=h.Opening('soosyrv8');s.triplet('A',[(7,7),(7,6),(6,6)]);s.swap('B',False);s.fourth('B',(6,7),2)
  for v,wanted in [(-9,1),(0,0),(9,0)]:
   self.assertEqual(h.expected_action(s,[(1,2,v+3),(3,4,v),(5,6,v-1)]),[wanted])
 @unittest.skipUnless(BIN,'set VARIANT_ACTOR')
 def test_declared_17_yamaguchi_not_illegally_capped(self):
  s=h.Opening('yamaguchi');s.triplet('A',[(7,7),(7,6),(6,6)],17);s.swap('B',True);s.fourth('A',(6,7))
  out=candidate(s);h.commit(s,'B',out);self.assertEqual(len(s.proposals),17);self.assertEqual(len(set(tuple(q) for q in s.proposals)),17)
  ans=candidate(s);self.assertEqual(len(ans['rows']),17);self.assertEqual(ans['leaves'],17*220)
  h.commit(s,'A',ans);self.assertEqual(s.stage,'complete')
 @unittest.skipUnless(BIN,'set VARIANT_ACTOR')
 def test_8_offers_true_second_swap_fresh_actor(self):
  s=h.Opening('soosyrv8');s.triplet('A',[(7,7),(6,6),(6,5)]);s.swap('B',False);s.fourth('B',(8,4),8)
  ans=candidate(s);self.assertEqual(ans['action'],[1]);h.commit(s,'A',ans);self.assertEqual((s.black,s.white),('B','A'))
  self.assertIn('error',candidate(s,'A'));q=candidate(s);h.commit(s,'B',q);self.assertEqual(len(s.proposals),8)
  w=candidate(s);h.commit(s,'A',w);self.assertEqual(s.stage,'complete');self.assertEqual(s.board[-1][2],2)
 @unittest.skipUnless(BIN,'set VARIANT_ACTOR')
 def test_forbidden_stages_counts_and_equivalent_offers(self):
  for a,cmd in [('B','soosyrv8 choose A 2 4 112 127 97 82 2 111 113'),('A','yamaguchi swap4 A 2 4 112 127 97 82 0'),('A','soosyrv8 propose A 9 4 112 127 97 82 0'),('B','soosyrv8 place4 A 8 3 112 127 97 0'),('B','yamaguchi place4 A 0 3 112 127 97 0')]:
   out=subprocess.run([BIN,a],input=cmd+'\nEND\n',capture_output=True,text=True,check=True)
   with self.subTest(cmd):self.assertIn('error',json.loads(out.stdout))
if __name__=='__main__':unittest.main()
