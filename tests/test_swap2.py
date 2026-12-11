import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from swap2 import command_text, negotiate, OpeningError

class TestSwap2(unittest.TestCase):
    three = '7,7 8,7 9,9'
    def scripted(self, responses, opener='candidate'):
        seen = []
        def ask(p, stones):
            seen.append((p,len(stones)))
            return responses[len(seen)-1]
        return negotiate(ask, opener), seen

    def test_choices_and_colors(self):
        cases=[(['SWAP'], 'rapfi', 'candidate', 3),
               (['6,8'], 'candidate','rapfi',4),
               (['8,8 8,6','SWAP'], 'candidate','rapfi',5),
               (['8,8 8,6','6,8'], 'rapfi','candidate',6)]
        for rest, black, white, length in cases:
            result, seen=self.scripted([self.three,*rest])
            self.assertEqual((result.black,result.white,len(result.stones)),(black,white,length))
            self.assertEqual([phase for _,phase in seen], [0,3,5][:len(seen)])
            self.assertEqual(len(result.events),len(seen))
        result,seen=self.scripted([self.three,'SWAP'],'rapfi')
        self.assertEqual(result.black,'candidate')
        self.assertEqual(seen,[('rapfi',0),('candidate',3)])

    def test_invalid_actions(self):
        for replies in [['SWAP'],['1,1 1,1 2,2'],[self.three,'7,7'],[self.three,'-1,2'],[self.three,'15,14'],[self.three,'1,1 1,1'],[self.three,'8,8 8,6','1,1 2,2']]:
            with self.subTest(replies=replies), self.assertRaises(OpeningError): self.scripted(replies)
    def test_dialect(self):
        stones=[(7,7),(8,7),(9,9)]
        self.assertEqual(command_text(stones),'SWAP2BOARD\n7,7\n8,7\n9,9\nDONE')
        self.assertEqual(command_text(stones,True),'SWAP2BOARD\n7,7,1\n8,7,2\n9,9,1\nDONE')
        self.assertEqual(command_text((),True),'SWAP2BOARD\nDONE')
        with self.assertRaises(ValueError): command_text(stones[:2])

if __name__ == '__main__': unittest.main()
