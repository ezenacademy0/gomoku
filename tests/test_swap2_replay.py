"""Replay the bundled short-clock Swap2 trace without running either engine."""
import json
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from swap2 import negotiate


def exact_five(board, pt):
    x,y=pt
    for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
        count=1
        for sign in (-1,1):
            a,b=x+dx*sign,y+dy*sign
            while board.get((a,b))==board[pt]:
                count+=1
                a+=dx*sign
                b+=dy*sign
        if count==5:
            return True
    return False


class TestSwap2Diagnostic(unittest.TestCase):
    def test_all_plys_and_roles(self):
        doc=json.loads((ROOT/'benchmarks/swap2-diagnostic.json').read_text())
        self.assertEqual(doc['record']['acceptance_games'],0)
        self.assertEqual(doc['configuration']['nominal_turn_ms'],150)
        self.assertEqual(doc['configuration']['hard_wall_ms'],3000)
        wins=losses=black=white=0
        for g in doc['games']:
            events=iter(g['decisions'])
            def ask(actor,stones):
                event=next(events)
                self.assertEqual((event['actor'],event['stones_before']),(actor,len(stones)))
                return event['reply']
            result=negotiate(ask,g['opener'])
            self.assertIsNone(next(events,None))
            self.assertEqual((result.black,result.white),(g['black'],g['white']))
            self.assertEqual(list(map(list,result.stones)),g['opening'])
            b={s:1+i%2 for i,s in enumerate(result.stones)}
            names={1:result.black,2:result.white}
            black+=names[1]=='candidate';white+=names[2]=='candidate'
            for i,(x,y,ns) in enumerate(g['events']):
                self.assertIn(x,range(15));self.assertIn(y,range(15)); self.assertNotIn((x,y),b)
                self.assertGreaterEqual(ns,0);self.assertLess(ns,3_000_000_000)
                c=1+len(b)%2;b[x,y]=c
                self.assertEqual(exact_five(b,(x,y)),i==len(g['events'])-1)
            self.assertEqual(names[c],g['winner'])
            wins+=g['winner']=='candidate';losses+=g['winner']=='rapfi'
        self.assertEqual((wins,losses,black,white),(0,2,0,2))

if __name__=='__main__': unittest.main()
