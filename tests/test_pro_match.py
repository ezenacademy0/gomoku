import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from pro_match import mask, run_board, MatchError

class TestProMatch(unittest.TestCase):
    def test_all_actors_are_real_choices_and_exact_five(self):
        # Black creates 6 on row 0 before winning with 5 on row 5; six does not win.
        black=[(7,7),(0,0),(1,0),(2,0),(4,0),(5,0),(3,0),
               (0,5),(1,5),(2,5),(3,5),(4,5)]
        white=[(1,8),(1,9),(1,10),(3,11),(3,13),(5,9),(5,12),
               (7,9),(7,12),(9,10),(9,11)]
        for variant,expected in [('pro',25),('long-pro',49)]:
            for c in (1,2):
                calls=[]; events=[]; resets=[]
                def ask(actor,command,ms):
                    turn=len(calls)+1; calls.append((actor,command))
                    xy=(black if turn%2 else white)[(turn-1)//2]
                    return f'{xy[0]},{xy[1]}',1000
                result=run_board(variant,c,20000,ask,lambda:resets.append(True),events.append)
                self.assertEqual(result,{'status':'won','winner':1,'winner_actor':'candidate' if c==1 else 'rapfi','plies':23})
                self.assertEqual(calls[0][1],'BEGIN')
                self.assertIn('7,7,2',calls[1][1])
                self.assertIn('BOARD\n7,7,1\n1,8,2\nDONE',calls[2][1])
                self.assertEqual(sum('YXBLOCK\n' in x for _,x in calls),int(c==2))
                if c==2: self.assertEqual(len(calls[2][1].split('YXBLOCK\n')[1].split('\nDONE')[0].splitlines()),expected)
                self.assertEqual(len(resets),int(c==2))
                self.assertEqual(events[1]['constraint'],'center')
                self.assertEqual(events[2]['xy'],[1,8])  # no preselected white opening
                self.assertEqual(events[3]['actor'],calls[2][0])
    def test_referee_rejects_forged_or_wrong_opening(self):
        def sequence(moves):
            it=iter(moves)
            return lambda actor,cmd,ms: (next(it),1000)
        for tries in [['6,7'],['7,7','7,7'],['7,7','9,8','9,9']]:
            with self.assertRaises(MatchError):
                run_board('pro',1,100,sequence(tries),lambda:None)
        for packed in (['7,7','9,8','10,7'],):
            with self.assertRaisesRegex(MatchError,'restricted'):
                run_board('long-pro',1,100,sequence(packed),lambda:None)
    def test_cleanup_after_timeout_invalid_line_or_bad_coordinate(self):
        for bad in ['9,7','999,0','ERROR','timeout','late']:
            restored=[];calls=[]
            def ask(actor,cmd,ms):
                calls.append(cmd);p=len(calls)
                if p==1:return '7,7',1
                if p==2:return '8,7',1
                if bad=='timeout':raise MatchError('transport timeout')
                if bad=='late':return '11,7',ms*1000000+1
                return bad,1
            with self.assertRaises(MatchError):
                run_board('long-pro',2,100,ask,lambda:restored.append(True))
            self.assertEqual(len(restored),1)
    def test_mask_bounds_and_only_illegal_points(self):
        for variant,d in [('pro',2),('long-pro',3)]:
            coords={tuple(map(int,m.split(','))) for m in mask(variant).splitlines()[1:-1]}
            self.assertEqual(coords,{(x,y) for x in range(15) for y in range(15)
                                     if max(abs(x-7),abs(y-7))<=d})
if __name__=='__main__': unittest.main()

