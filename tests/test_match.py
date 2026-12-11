import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PATH = Path(__file__).resolve().parents[1] / "tools" / "match.py"
spec=importlib.util.spec_from_file_location("gomoku_match",PATH)
M=importlib.util.module_from_spec(spec); spec.loader.exec_module(M)


def fixture(i, win=1):
    opening=list(map(list,M.OPENINGS[i//2]))
    moves=[]
    for n in range(9 if win==1 else 10):
        if n%2+1==win: x,y=2+n//2,12
        else: x,y=2*(n//2),2
        moves.append([x,y,12345])
    return dict(type="game",id=i+1,pair=i//2+1,
                candidate_color=i%2+1,opening=opening,moves=moves,winner=win,status="won")


def manifest(ms=20000,n=10):
    return dict(type="manifest",schema=1,size=15,rule="standard",turn_ms=ms,games=n)


class RefereeTests(unittest.TestCase):
    def test_five_or_overline(self):
        for dx,dy in M.DIRECTIONS:
            b={(7+dx*(i-2),7+dy*(i-2)):1 for i in range(6)}
            self.assertTrue(M.wins(b,7,7,"freestyle"))
            self.assertFalse(M.wins(b,7,7,"standard"))
            b.pop((7+3*dx,7+3*dy))
            self.assertTrue(M.wins(b,7,7,"standard"))
    def test_exact_five_and_simultaneous_overline(self):
        b={(x,7):1 for x in range(4,10)}
        b.update({(7,y):1 for y in range(5,10)})
        self.assertTrue(M.wins(b,7,7,"standard"))
    def test_replay_rejects_forged_winner(self):
        g=fixture(0);g["winner"]=2
        with self.assertRaises(ValueError): M.validate_game(g,manifest(),0)
    def test_replay_rejects_post_terminal(self):
        g=fixture(0);g["moves"].append([0,0,1])
        with self.assertRaises(ValueError): M.validate_game(g,manifest(),0)
    def test_replay_rejects_occupied_outside_time(self):
        for bad in ([2,12,8],[50,50,1],[3,1,20_000_000_001]):
            g=fixture(0);g["moves"][1]=bad
            with self.assertRaises(ValueError): M.validate_game(g,manifest(),0)
    def test_replay_rejects_wrong_schedule(self):
        g=fixture(3)
        for a,v in [("pair",1),("candidate_color",1),("id",1),("opening",[])]:
            with self.assertRaises(ValueError): M.validate_game(dict(g,**{a:v}),manifest(),3)
    def test_renju_forbidden_overline_and_white_win(self):
        b={(i,7):1 for i in (2,3,4,6,7)}
        with self.assertRaisesRegex(ValueError,"Renju forbidden: overline"):
            M.placed_outcome(b,5,7,1,"renju")
        self.assertTrue(M.placed_outcome({k:2 for k in b},5,7,2,"renju"))
    def test_swap2_replay_seats_not_colors(self):
        g=fixture(0,2);g.update(opener="candidate",candidate_color=2,opening=[[7,7],[7,8],[8,8]],
            negotiation=[{"actor":"candidate","stones_before":0,"reply":"7,7 7,8 8,8","ns":1},
                         {"actor":"rapfi","stones_before":3,"reply":"SWAP","ns":2}])
        # White starts next after 3 stones; generate a legal white five.
        g["moves"]=[[2+n//2,12,123] if n%2==0 else [2*(n//2),2,123] for n in range(9)]
        m=dict(manifest(),rule="swap2")
        self.assertEqual(M.validate_game(g,m,0),"win")
        with self.assertRaises(ValueError): M.validate_game(dict(g,candidate_color=1),m,0)
        g["negotiation"][1]["ns"]=20_000_000_001
        with self.assertRaises(ValueError): M.validate_game(g,m,0)
    def test_malformed_swap_decision_and_unsupported_modes(self):
        g=fixture(0,2);g.update(opener="candidate",candidate_color=2,opening=[],
            negotiation=[{"actor":"candidate","stones_before":0,"reply":"7,7 7,7 8,8","ns":5}])
        with self.assertRaises(ValueError): M.validate_game(g,dict(manifest(),rule="swap2"),0)
        for variant in ("rif","pro","alien"):
            p=subprocess.run([sys.executable,str(PATH),"run","--candidate","does-not-exist",
                "--opponent","does-not-exist","--out","unused.jsonl","--rule",variant],
                capture_output=True,text=True)
            self.assertEqual(p.returncode,2)
            self.assertIn("invalid choice",p.stderr)
    def test_transport_times_out_and_consumes_progress_lines(self):
        code="import sys,time; print('MESSAGE hi',flush=True); print('OK',flush=True); time.sleep(10)"
        brain=M.Brain([sys.executable,"-u","-c",code],None)
        try:
            self.assertEqual(M.req(brain,"START 15",2000)[0],"OK")
            with self.assertRaisesRegex(M.MatchError,"deadline"): M.req(brain,"BEGIN",25)
        finally: brain.close()
        self.assertIsNotNone(brain.p.poll())
    def test_rule_draw_on_filled_board(self):
        groups=[[],[]]
        for y in range(15):
            for x in range(15): groups[((x+2*y)%4)//2].append([x,y,2])
        groups.sort(key=len,reverse=True)
        self.assertEqual([len(x) for x in groups],[113,112])
        stones=[m for pair in zip(*groups) for m in pair]+[groups[0][-1]]
        g=fixture(0); g.update(moves=stones,winner=0,status="draw")
        self.assertEqual(M.validate_game(g,manifest(),0),"draw")
    def test_score_conditions(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"log"
            def audit(m,gs):
                p.write_text("\n".join(map(json.dumps,[m,*gs])));return M.audit(p)
            games=[fixture(i,i%2+1) for i in range(9)]+[fixture(9,1)]
            r=audit(manifest(),games)
            self.assertEqual(r["counts"],{"win":9,"loss":1})
            self.assertEqual(r["ten_game_score"],"met");self.assertFalse(r["target_certified"])
            self.assertEqual(audit(manifest(n=1),games[:1])["ten_game_score"],"ineligible")
            self.assertEqual(audit(manifest(ms=1000),games)["ten_game_score"],"ineligible")
            games[3]=fixture(3,1)
            self.assertEqual(audit(manifest(),games)["ten_game_score"],"not_met")
            with self.assertRaises(ValueError):audit(manifest(),games+[games[0]])
    def test_no_timeout_as_a_board_win(self):
        g=fixture(0);g.update(moves=[],winner=0,status="incomplete",error="deadline")
        self.assertEqual(M.validate_game(g,manifest(),0),"incomplete")


if __name__=="__main__":unittest.main()
