"""Candidate-only tests; no native opponent or actual game is run."""
import itertools,pathlib,sys,time,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
from taraguchi_actor import Policy,View,Values,Taraguchi10,play,replay,transact,NS,xy,num
P4=((7,7),(8,8),(8,6),(4,5))
def prefix(points=P4,swaps=(False,False,False)):
    g=Taraguchi10()
    for i,p in enumerate(points):
        if i:g.apply(g.actor,'swap' if swaps[i-1] else 'keep')
        g.apply(g.actor,'place',p)
    return g
def events(ref):return [[s,a,d] for s,a,d,_ in ref.log]
def equal_shapes(B1,W1,B2,W2):
    # D4 + translation as direct colored-set equality, not the production orbit helper.
    for flip,turn in itertools.product((False,True),range(4)):
        def rotate(p):
            x,y=p
            if flip:x=-x
            for _ in range(turn):x,y=-y,x
            return x,y
        b={rotate(p) for p in B1};w={rotate(p) for p in W1}
        x0,y0=next(iter(w))
        for x,y in W2:
            def shift(points):return {(a+x-x0,c+y-y0) for a,c in points}
            if shift(b)==B2 and shift(w)==W2:return True
    return False
WEIGHTS=(0,1,10,70,500,5000)
def naive_value(stones):
    # Independent sparse window enumeration: accumulate each stone's incidence
    # by reconstructing all its legitimate five-cell runs, with no shared table.
    counts={}
    for x,y,c in stones:
        for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
            for i in range(5):
                a,b=x-i*dx,y-i*dy
                if 0<=a<15 and 0<=b<15 and 0<=a+4*dx<15 and 0<=b+4*dy<15:
                    key=(a,b,dx,dy)
                    if key not in counts:counts[key]=[0,0]
                    counts[key][c-1]+=1
    return sum((0 if w else WEIGHTS[b])-(0 if b else WEIGHTS[w]) for b,w in counts.values())
class ActorTest(unittest.TestCase):
    def test_autonomous_with_replay_and_seat(self):
        z=play();g=Taraguchi10();colors={}
        for event in z['trace']:
            self.assertEqual(event['seat'],g.actor);self.assertEqual(event['prior_black'],g.black)
            before=g.moves;g.apply(event['seat'],event['action'],event['data'])
            if event['action']=='swap':self.assertEqual(before,g.moves)
            self.assertEqual(g.black,event['black_after']);self.assertLessEqual(event['elapsed_ns'],200*NS)
            if event['phase_before']=='decision':
                scores=event['policy']['utilities'];self.assertEqual(scores[event['action']],max(scores.values()))
        self.assertEqual(g.final_colors,z['final_colors']);self.assertEqual(g.moves,z['moves'])
        self.assertEqual(z['handoff']['next_seat'],g.black);self.assertEqual(z['handoff']['next_color'],1)
        self.assertEqual(z['handoff']['relative_board_command'],'BOARD\n'+'\n'.join(f'{x},{y},{c}' for x,y,c in g.moves)+'\nDONE')
        self.assertTrue(any(q['action']=='swap' for q in z['trace']));self.assertTrue(any(q['action']=='keep' for q in z['trace']))
    def test_neutral_offer_actual_after_all_early_seat_permutations(self):
        for earlier in itertools.product((False,True),repeat=3):
            ref=prefix(swaps=earlier);seat=ref.actor
            z=play(events(ref));offer,select,six=z['trace']
            self.assertEqual([e['action'] for e in z['trace']],['offer10','select','place'])
            self.assertEqual([e['seat'] for e in z['trace']],[seat,ref.white,ref.white])
            scores=offer['policy']['utilities'];self.assertGreater(scores['offer10'],max(scores['keep'],scores['swap']))
            proposed=offer['data'];self.assertEqual(len(set(proposed)),10);self.assertTrue(all(p not in ref.board for p in proposed))
            b={p for p,c in ref.board.items() if c==1};w=set(ref.board)-b
            for p,q in itertools.combinations(proposed,2):self.assertFalse(equal_shapes(b|{p},w,b|{q},w))
            options=dict(select['policy']['black_after_white_reply']);self.assertEqual(options[select['data']],min(options.values()))
            self.assertEqual(z['moves'][4],(*select['data'],1));self.assertEqual(z['moves'][5],(*six['data'],2))
            self.assertEqual(z['handoff']['next_seat'],seat);self.assertEqual(z['final_colors'][2],ref.white)
    def test_offer_min_uses_best_actual_sixth_for_each(self):
        ref=prefix();z=play(events(ref));offer,select,six=z['trace']
        # Check all ten offered B5 boards, each against ALL 220 legal W6 points.
        independent={}
        for p in offer['data']:
            b5=ref.moves+((*p,1),);empty=[(x,y) for y in range(15) for x in range(15) if (x,y) not in set(ref.board)|{p}]
            independent[p]=min(naive_value(b5+((*q,2),)) for q in empty)
        self.assertEqual(independent,dict(select['policy']['black_after_white_reply']))
        self.assertEqual(offer['policy']['utilities']['offer10'],min(independent.values()))
        self.assertEqual(naive_value(z['moves']),independent[select['data']])
    def test_view_immutable_wrong_seat_and_late_noncommit(self):
        ref=prefix();before=(ref.moves,ref.log,ref.offers,ref.black,ref.phase);v=View.of(ref)
        with self.assertRaises(ValueError):Policy().decide(v,ref.white,time.monotonic_ns()+100*NS)
        with self.assertRaises(TimeoutError):Policy().decide(v,ref.actor,time.monotonic_ns())
        class Slow:
            def decide(self,*_):time.sleep(.004);return 'swap',None,{}
        with self.assertRaises(TimeoutError):transact(ref,{ref.actor:Slow()},1)
        self.assertEqual((ref.moves,ref.log,ref.offers,ref.black,ref.phase),before)
    def test_same_policy_adapts_to_board_and_profile(self):
        offered=prefix();neutral=Policy()
        ev=neutral.decide(View.of(offered),offered.actor,time.monotonic_ns()+100*NS)
        other=prefix(((7,7),(6,6),(8,6),(6,8)))
        alt=neutral.decide(View.of(other),other.actor,time.monotonic_ns()+100*NS)
        self.assertEqual(ev[0],'offer10');self.assertEqual(alt[0],'swap')
        full=play(actors={'A':Policy(24,-24),'B':Policy(-24,24)})
        self.assertNotEqual([x['action'] for x in full['trace']],[x['action'] for x in play()['trace']])
if __name__=='__main__':unittest.main()
