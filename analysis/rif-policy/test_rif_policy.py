import copy,json,os,subprocess,sys,unittest
from pathlib import Path
import negotiated_rif as h
import replay_rif_policy as r
ROOT=Path(__file__).resolve().parent
EXE=Path(os.environ['RIF_ACTOR']).resolve() if 'RIF_ACTOR' in os.environ else None
def trace():return json.loads((ROOT/'research_trace.json').read_text())
def call(actor,request):
 data=subprocess.run([str(EXE),actor],input=request+'\nEND\n',text=True,capture_output=True,check=True,timeout=2)
 return json.loads(data.stdout)
class Checks(unittest.TestCase):
 def test_independent_recompute(self):
  z=r.replay(trace());self.assertEqual(z['checked_opening_classes'],26);self.assertEqual(z['triplet_black_range'],[-108,-17])
 def test_false_claims_rejected(self):
  for err in ('exit','time','offered','score','seat','window','partial','false_board'):
   z=trace()
   if err=='exit':z['exit_codes']['B']=3
   elif err=='time':z['phases'][2]['elapsed_ns']=500000001
   elif err=='offered':z['phases'][4]['output']['action'][0]=0
   elif err=='score':z['phases'][3]['output']['branches'][3][1]+=1
   elif err=='seat':z['phases'][1]['actor']='A'
   elif err=='window':z['phases'][0]['output']['static_evals']-=1
   elif err=='partial':z['phases'][0]['output']['branches'].pop()
   else:z['board'][-1][2]=1
   with self.subTest(err):
    with self.assertRaises(ValueError):r.replay(z)
 def test_actor_swap_pov(self):
  # Sign unit control ONLY: these are not observed alternative triplet values.
  z=trace()['phases'][1]['output']
  for v,take in [(1,1),(-1,0),(0,0)]:
   s=h.Opening('rif');s.triplet('A',[(7,7),(7,6),(6,6)]);a=copy.deepcopy(z)
   for i,row in enumerate(a['branches']):row[1]=v+i
   a['action']=[take];h.dispatch(s,'B',a);self.assertEqual(s.black,'B' if take else 'A')
 @unittest.skipUnless(EXE,'set RIF_ACTOR for actor subprocess tests')
 def test_real_actor_rejects_invalid_requests(self):
  for actor,cmd in [('B','triplet A 0 0'),('A','swap3 A 3 112 97 96 0'),('B','place4 A 3 112 0 96 0'),('B','propose A 4 112 97 96 111 0'),('B','choose A 4 112 97 96 111 2 112 225'),('B','choose A 4 112 127 97 82 2 111 113'),('A','triplet A 0 0 extra')]:
   with self.subTest(cmd):self.assertIn('error',call(actor,cmd))
 @unittest.skipUnless(EXE,'set RIF_ACTOR for actor subprocess tests')
 def test_interchange_roles_and_new_offers(self):
  # Force swap as a role-transition test, not as a claimed played move.
  s=h.Opening('rif');s.triplet('A',[(7,7),(7,6),(6,6)]);s.swap('B',True)
  for actor in ('A','B'):
   ans=call(actor,h.profile_input(s));h.dispatch(s,actor,ans)
  # The same seat can select any actual externally supplied legal pair.
  t=h.Opening('rif');t.triplet('A',[(7,7),(7,6),(6,6)]);t.swap('B',True)
  t.fourth(t.white,(6,7));t.offer(t.black,[(3,1),(12,9)])
  out=call('A',h.profile_input(t));h.dispatch(t,'A',out);self.assertIn(t.board[-2][:2],[(3,1),(12,9)]);self.assertEqual(t.stage,'complete')
if __name__=='__main__':unittest.main()
