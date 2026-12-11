"""Black-box checks against the actual built pbrain, not the search API."""
import os
from pathlib import Path
import re
import subprocess
import unittest

DEFAULT = Path(__file__).resolve().parents[1] / "build" / "pbrain-gomoku"
ENGINE = str(Path(os.environ.get("GOMOKU_ENGINE", DEFAULT)).resolve())


def run_brain(commands):
    data = "\r\n".join(["INFO timeout_turn 40", *commands, "END", ""])
    p = subprocess.run([ENGINE], input=data, capture_output=True, text=True,
                       check=True, timeout=8)
    return p.stdout.splitlines()


def moves_in(line):
    stones = [tuple(map(int, xy.split(","))) for xy in line.split()]
    assert all(0 <= x < 15 and 0 <= y < 15 for x, y in stones)
    return stones


class ProtocolTest(unittest.TestCase):
    def test_handshake_and_reset(self):
        out = run_brain(["ABOUT", "START 20", "RESTART", "FOO"])
        self.assertIn('name="', out[0])
        self.assertEqual(out[1:], ["OK", "OK", "UNKNOWN"])

    def test_unknown_rule_fails_when_move_requested_not_during_info(self):
        out = run_brain(["START 15", "INFO rule 2", "BOARD", "DONE",
                         "INFO rule 1", "BEGIN"])
        self.assertEqual(len(out), 3)
        self.assertEqual(out[0], "OK")
        self.assertTrue(out[1].startswith("ERROR"))
        moves_in(out[2])

    def test_reject_unsupported_board_and_malformed_commands(self):
        out = run_brain(["BEGIN", "START 99", "START 15", "TURN -1,1",
                         "TURN 1,2,3", "TURN 1,1garbage", "TURN 9999999999999999,0"])
        self.assertEqual(out[2], "OK")
        self.assertTrue(all(x.startswith("ERROR") for x in out[:2] + out[3:]))

    def test_relative_player_color_unsorted_board_and_forced_win(self):
        # Own four are BLACK (same counts); opponent blocks only left. The
        # protocol permits standard rule boards in *arbitrary input order*.
        out = run_brain(["START 15", "INFO rule 1", "BOARD", "4,5,2","5,5,1",
                         "6,5,1","7,5,1","8,5,1", "0,0,2","2,0,2","4,0,2","DONE"])
        self.assertEqual(out, ["OK", "9,5"])

    def test_relative_white_not_rejected_by_black_renju_overline(self):
        # White can win with six; this legal chronological position makes own
        # field 1 white. Winning spots include bridge (5,7) and right (10,7).
        out = run_brain(["START 15","INFO rule 4","BOARD","0,0,2","3,7,1",
                         "2,0,2","4,7,1","4,0,2","6,7,1","6,0,2","7,7,1",
                         "8,0,2","8,7,1","10,0,2","9,7,1","12,0,2","DONE"])
        self.assertEqual(out[0], "OK")
        self.assertIn(out[1], ("5,7", "10,7"))

    def test_turn_from_white_and_occupied_input(self):
        out = run_brain(["START 15", "TURN 7,7", "TURN 7,7"])
        self.assertEqual(out[0], "OK")
        self.assertNotEqual(moves_in(out[1]), [(7,7)])
        self.assertTrue(out[2].startswith("ERROR"))

    def test_reject_bad_board_then_recover(self):
        out = run_brain(["START 15","BOARD","0,0,2","0,0,1","DONE",
                         "BOARD","3,4,3","DONE","BOARD","0,0,1","DONE",
                         "INFO rule 4","BOARD","5,5,2","2,5,1","DONE",
                         "INFO rule 0","BEGIN"])
        self.assertEqual(out[0], "OK")
        self.assertTrue(all(x.startswith("ERROR") for x in out[1:5]))
        moves_in(out[5])

    def test_board_does_not_continue_after_a_win(self):
        out = run_brain(["START 15","INFO rule 1","BOARD",
                         *[f"{x},5,1" for x in range(5)],
                         *[f"{2*x},1,2" for x in range(5)],"DONE"])
        self.assertEqual(out, ["OK","ERROR terminal position"])

    def test_standard_caro_is_rule_nine(self):
        out = run_brain(["START 15","INFO rule 8","BEGIN","INFO rule 9","BEGIN"])
        self.assertEqual(out[0], "OK")
        self.assertTrue(out[1].startswith("ERROR"))
        moves_in(out[2])

    def test_swap2_requires_authoritative_colors_before_incremental_play(self):
        for stage in ([], ["7,7","8,6","8,7"], ["2,2","3,4","9,7"]):
            out=run_brain(["START 15","INFO rule 1","SWAP2BOARD",*stage,"DONE",
                           "TURN 7,8","BEGIN","BOARD","7,7,1","DONE","BEGIN",
                           "BOARD","7,7,2","DONE","RESTART","BEGIN"])
            self.assertEqual(out[2:4], ["ERROR BOARD required after Swap2"]*2)
            self.assertTrue(out[4].startswith("ERROR"))
            self.assertEqual(out[5],"ERROR BOARD required after Swap2")
            self.assertNotEqual(moves_in(out[6]), [(7,7)])
            self.assertEqual(out[7:], ["OK","7,7"])

    def test_swap2_real_stages_and_color_assignment_reset(self):
        out = run_brain(["START 15","INFO rule 1","SWAP2BOARD","DONE",
                         "SWAP2BOARD","7,7","7,8","8,7","DONE",
                         "SWAP2BOARD","7,7","7,8","9,8","9,7","10,10","DONE",
                         "SWAP2BOARD","2,2","4,4","2,2","DONE",
                         "BOARD","7,7,2","7,8,1","8,7,2","DONE"])
        self.assertEqual(out[0], "OK")
        self.assertEqual(len(set(moves_in(out[1]))), 3)
        self.assertEqual(out[2], "SWAP")
        self.assertEqual(len(moves_in(out[3])), 1)
        self.assertTrue(out[4].startswith("ERROR"))
        self.assertNotIn(moves_in(out[5])[0], {(7,7),(7,8),(8,7)})


if __name__ == "__main__":
    unittest.main()
