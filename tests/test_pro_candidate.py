"""Black-box coverage of the project-specific, candidate-chosen Pro opening."""
import os
from pathlib import Path
import subprocess
import unittest

BIN = str(Path(os.environ.get("GOMOKU_ENGINE",
          Path(__file__).resolve().parents[1] / "build/pbrain-gomoku")).resolve())
def brain(cmd):
    p=subprocess.run([BIN], input='\n'.join([*cmd, 'END', '']), text=True,
                     capture_output=True, timeout=6, check=True)
    return p.stdout.splitlines()

def setup(mode, size=15, rule=1):
    return [f'INFO rule {rule}', f'INFO opening {mode}',
            'INFO timeout_turn 400', f'START {size}']

def point(line):
    x,y=map(int,line.split(','))
    assert 0<=x<15 and 0<=y<15
    return x,y

class ProCandidate(unittest.TestCase):
    modes=(('pro',3),('longpro',4))
    def test_live_black_third_policy_accounts_for_white_not_fixed_referee_move(self):
        for mode,k in self.modes:
            replies=[]
            for w in [(6,7),(8,7)]:
                lines=brain(setup(mode)+['BEGIN',f'TURN {w[0]},{w[1]}'])
                self.assertEqual(lines[:2],['OK','7,7'])
                p=point(lines[2]); self.assertNotEqual(p,w)
                self.assertGreaterEqual(max(abs(v-7) for v in p),k)
                replies.append(p)
            self.assertNotEqual(replies[0],replies[1])

    def test_white_enforces_opponent_first_and_third_but_not_own_second(self):
        for mode,k in self.modes:
            out=brain(setup(mode)+['TURN 0,0','TURN 7,7','TURN 8,8','TURN 0,0'])
            self.assertTrue(out[1].startswith('ERROR'))
            self.assertNotEqual(point(out[2]), (7,7))
            self.assertTrue(out[3].startswith('ERROR'))
            self.assertNotIn(point(out[4]),[(0,0),(7,7),point(out[2])])

    def test_white_anywhere_and_chronological_board_replay(self):
        for mode,k in self.modes:
            out=brain(setup(mode)+['BOARD','7,7,1','14,14,2','DONE',
                    'BOARD','7,7,2','14,14,1',f'{7+k},7,2','DONE'])
            self.assertEqual(out[0],'OK')
            self.assertGreaterEqual(max(abs(v-7) for v in point(out[1])),k)
            self.assertNotIn(point(out[2]),[(7,7),(14,14),(7+k,7)])

    def test_boundary_and_malformed_board_rejected_without_partial_commit(self):
        for mode,k in self.modes:
            out=brain(setup(mode)+['BOARD','7,7,2','0,0,1',f'{7+k-1},7,2','DONE',
                                    'BOARD','3,3,2','0,0,1','7,7,2','DONE','BEGIN'])
            self.assertTrue(all(a.startswith('ERROR') for a in out[1:3]))
            self.assertEqual(out[-1],'7,7')

    def test_post_win_history_cannot_hide_an_earlier_five_in_a_final_six(self):
        # Chronological Pro input, both variants. After B at x4 Black already
        # won; further B at x5 makes that line look like a harmless six.
        black=[(7,7),(0,9),(1,9),(2,9),(3,9),(4,9),(5,9)]
        white=[(0,0),(2,0),(4,0),(6,0),(8,0),(10,0),(12,0)]
        rows=[f"{p[0]},{p[1]},{field}" for a,b in zip(black,white)
              for p,field in ((a,1),(b,2))]
        for mode,_ in self.modes:
            out=brain(setup(mode)+["BOARD",*rows,"DONE","BEGIN"])
            self.assertEqual(out,["OK","ERROR terminal Pro history","7,7"])

    def test_restart_preserves_mode_and_disallows_swap2_mix(self):
        out=brain(setup('long-pro')+['BEGIN','RESTART','SWAP2BOARD','DONE',
                                     'BOARD','7,7,1','8,7,2','DONE'])
        self.assertEqual(out[:3],['OK','7,7','OK'])
        self.assertTrue(out[3].startswith('ERROR'))
        self.assertGreaterEqual(max(abs(v-7) for v in point(out[4])),4)

    def test_reject_invalid_sizes_modes_rules(self):
        for mode,size,rule in [('pro',20,1),('longpro',15,4),('pro',15,0),
                               ('mystery',15,1),('pro extra',15,1)]:
            out=brain(setup(mode,size,rule)+['BEGIN'])
            self.assertEqual(len(out),2)
            self.assertTrue(out[1].startswith('ERROR'))

    def test_explicit_candidate_extension_capability_ack(self):
        for mode,k in self.modes:
            out=brain(setup(mode)+['YXOPENINGINFO','INFO rule 4','YXOPENINGINFO'])
            self.assertEqual(out[:2], ['OK', 'OPENING '+mode.upper()])
            self.assertTrue(out[2].startswith('ERROR'))

    def test_in_game_switch_requires_reset_or_new_board(self):
        out=brain(setup('pro')+['BEGIN','INFO opening none','TURN 8,7',
                                  'INFO timeout_turn 30','RESTART','BEGIN'])
        self.assertEqual(out[1],'7,7')
        self.assertTrue(out[2].startswith('ERROR'))
        self.assertEqual(out[3],'OK')
        point(out[4])

if __name__=='__main__':
    unittest.main()
