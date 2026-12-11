"""Swapping chronology of stones of the same color leaves the 5-stone right and role unchanged.
These test the color decision; a wall-clock-limited ordinary White coordinate can vary.
"""
import itertools,os,subprocess,unittest
from pathlib import Path
class Swap2PermutationTest(unittest.TestCase):
    engine=Path(os.environ.get('GOMOKU_ENGINE','build/pbrain-gomoku')).resolve()
    def check(self,black,white,want_swap):
        histories=[]
        for B in itertools.permutations(black):
            for W in itertools.permutations(white):
                histories.append([p for bw in zip(B,W) for p in bw]+[B[-1]])
        req=['START 15','INFO rule 1','INFO timeout_turn 20','INFO thread_num 1']
        for h in histories:req+=['SWAP2BOARD',*[f'{x},{y}' for x,y in h],'DONE']
        res=subprocess.run([str(self.engine)],input='\n'.join(req+['END','']),text=True,
                           capture_output=True,check=True,timeout=8).stdout.splitlines()
        self.assertEqual(res[0],'OK');self.assertEqual(len(res),len(histories)+1)
        for h,m in zip(histories,res[1:]):
            self.assertEqual(m=='SWAP',want_swap)
            if not want_swap:
                self.assertRegex(m,r'^\d+,\d+$');x,y=map(int,m.split(','))
                self.assertTrue(0<=x<15 and 0<=y<15 and (x,y) not in h)
    def test_mixed_five_stone_cases(self):
        self.check([(4,7),(5,7),(7,7)],[(10,4),(11,10)],True)   # two of three pairs
        self.check([(5,9),(6,9),(9,4)],[(7,6),(8,6)],False)     # one pair
    def test_three_stone_uses_its_only_pair(self):
        self.check([(0,5),(1,5)],[(7,7)],True)
        self.check([(0,0),(14,14)],[(8,6)],False)
if __name__=='__main__':unittest.main()
