"""Cheap PBrain option acceptance; trace is compiled out of release builds."""
import os, re, shlex, subprocess, tempfile, unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / 'src'

class LongTurnProfile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        override = os.environ.get('GOMOKU_DEEP_TRACE_ENGINE')
        if override:
            cls.engine = override
        else:
            cls._tmp = tempfile.TemporaryDirectory()
            cls.addClassCleanup(cls._tmp.cleanup)
            cls.engine = os.path.join(cls._tmp.name, 'pbrain-trace')
            subprocess.run([*shlex.split(os.environ.get('CXX', 'c++')),
                            '-std=c++17', '-O2', '-pthread', '-DGOMOKU_TRACE_DEPTH_PROFILE',
                            '-I'+str(SOURCE), *[str(SOURCE/p) for p in ('main.cpp','board.cpp','search.cpp')],
                            '-o', cls.engine], check=True)

    def examine(self, commands, expected, results):
        r = subprocess.run([self.engine], input='\n'.join(commands + ['END','']),
                           capture_output=True, text=True, check=True, timeout=4)
        self.assertEqual(r.stdout.splitlines(), results)
        traces = [(int(c), int(t)) for c,t in re.findall(r'^DEPTH_PROFILE ceiling=(\d+) team=(\d+)$',
                                                          r.stderr, re.M)]
        self.assertEqual([c for c,_ in traces], expected)
        self.assertTrue(all(1 <= t <= 3 for _,t in traces))
        return traces

    def test_explicit_readback_matches_next_turn_context(self):
        out = subprocess.run([self.engine], input='\n'.join([
            'YXSEARCHPROFILE','START 15','INFO rule 1','INFO timeout_turn 20000',
            'YXSEARCHPROFILE','INFO deep_search 1','INFO thread_num 3','YXSEARCHPROFILE','BEGIN',
            'INFO timeout_turn 150','YXSEARCHPROFILE','INFO deep_search 1 0','YXSEARCHPROFILE',
            'YXSEARCHPROFILE bad','END','']), text=True,capture_output=True,check=True)
        a=out.stdout.splitlines()
        self.assertEqual(a[:3],['ERROR invalid search profile query or context','OK',
            'SEARCH_PROFILE v1 deep_search=0 ceiling=10 thread_num=1 team_limit=1'])
        self.assertRegex(a[3], r'^SEARCH_PROFILE v1 deep_search=1 ceiling=16 thread_num=3 team_limit=[123]$')
        self.assertEqual(a[4:],['7,7','SEARCH_PROFILE v1 deep_search=1 ceiling=10 thread_num=3 team_limit=1',
            'SEARCH_PROFILE v1 deep_search=0 ceiling=10 thread_num=3 team_limit=1',
            'ERROR invalid search profile query or context'])
        self.assertIn('DEPTH_PROFILE ceiling=16 team='+a[3][-1],out.stderr)

    def test_default_off_toggle_and_restart(self):
        self.examine(['START 15','INFO rule 1','INFO timeout_turn 20000',
                      'BEGIN','RESTART','INFO deep_search 1','BEGIN','RESTART','BEGIN',
                      'RESTART','INFO deep_search 0','BEGIN'], [10,16,16,10], ['OK','7,7']*4)

    def test_malformed_reverts_to_default_no_spurious_info_response(self):
        forms = ['', '2', '-1', 'no', '1 0', '99999999999999999999', '01']
        commands = ['INFO rule 1','INFO timeout_turn 20000']
        for v in forms:
            commands += ['START 15','INFO deep_search 1','INFO deep_search '+v,'BEGIN']
        self.examine(commands,[10]*len(forms),['OK','7,7']*len(forms))

    def test_uses_available_time_not_advertised_limit_alone(self):
        self.examine(['INFO deep_search 1','INFO rule 1','INFO timeout_turn 2049','START 15','BEGIN',
                      'INFO timeout_turn 2050','RESTART','BEGIN','INFO time_left 2049','RESTART','BEGIN',
                      'INFO timeout_turn 40','RESTART','BEGIN'], [10,16,10,10],['OK','7,7']*4)

    def test_nonordinary_modes_not_opted_in(self):
        self.examine(['INFO deep_search 1','INFO timeout_turn 20000','START 15','INFO rule 0','BEGIN',
                      'RESTART','INFO rule 4','BEGIN','RESTART','INFO rule 9','BEGIN',
                      'START 13','INFO rule 1','BEGIN','START 15','SWAP2BOARD','DONE','BOARD','DONE'],
                     [10]*5,['OK','7,7','OK','7,7','OK','7,7','OK','6,6','OK','7,7 8,7 6,8','7,7'])
        for opening in ['PRO','LONGPRO']:
            r = ['7,7,1','6,6,2','2,2,1','6,5,2','2,3,1','10,12,2','2,4,1','12,10,2','2,5,1','2,1,2']
            self.examine(['START 15','INFO rule 1','INFO opening '+opening,'INFO timeout_turn 20000',
                          'INFO deep_search 1','BOARD',*r,'DONE'],[10],['OK','2,6'])

    def test_forced_win_and_parry_under_cap_with_thread_request(self):
        r = ['5,5,1','4,5,2','6,5,1','0,0,2','7,5,1','2,0,2','8,5,1','4,0,2']
        # Same opportunity belong to white in the second position (own field
        # switched); sole exact-five endpoint requires black to block at 9,5.
        s = [xy[:-1]+('2' if xy[-1]=='1' else '1') for xy in r]
        self.examine(['START 15','INFO rule 1','INFO deep_search 1','INFO timeout_turn 20000',
                      'INFO thread_num 99','BOARD',*r,'DONE','BOARD',*s,'DONE'],
                     [16,16],['OK','9,5','9,5'])
