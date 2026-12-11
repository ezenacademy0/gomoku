"""Native-process, generated FAKE engine tests only. No private/stable executable is available to these tests."""
import contextlib,json,multiprocessing,os,signal,sys,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import formal_standard_series as s

FAKE='''#!/usr/bin/env python3
import os,sys,time,threading
C=CANDIDATE;MODE=MODE_HERE;opts={};k=0;board=None;hot=False;stop=threading.Event();workers=[]
def say(v):print(v,flush=True)
def move():
 global k
 if MODE=='crash' and C:os._exit(17)
 if MODE=='hang' and C:time.sleep(25)
 good=C if MODE=='win' else not C
 x=k if good else 2*k;y=12 if good else 2;k+=1;say(f'{x},{y}')
for line in sys.stdin:
 t=line.strip()
 if t=='END':break
 if t=='ABOUT':say(AP_HERE if C else BP_HERE);continue
 if t=='YXSHOWHASHUSAGE':say('MESSAGE Transposition table full: 0.0%');continue
 if t=='YXHASHCLEAR':say('MESSAGE Transposition table cleared.');continue
 if t.startswith('START '):say('OK');continue
 if t=='RESTART':k=0;say('OK');continue
 if t.startswith('INFO '):
  _,key,v=t.split();opts[key]=v
  if not C and key=='thread_num':
   for i in range(int(v)):
    w=threading.Thread(target=stop.wait,daemon=True);w.start();workers.append(w)
  continue
 if t=='YXSEARCHPROFILE':
  n=int(opts['thread_num']); cap=10 if MODE=='old' else 16
  say(f'SEARCH_PROFILE v1 deep_search=1 ceiling={cap} thread_num={n} team_limit={min(3,n)}');continue
 if t=='BOARD':board=[];continue
 if t=='DONE':
  if not hot:
   hot=True
   if not C:
    say('MESSAGE Evaluator set to mix9svq.')
    if MODE!='nnfail':say('MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4')
   say('6,7')
  else:move()
  board=None;continue
 if board is not None:board.append(t);continue
 if t=='BEGIN' or t.startswith('TURN '):move()
 else:say('ERROR unknown')
stop.set()
'''
@unittest.skipUnless(sys.platform.startswith('linux'),'Linux live fake supervision')
class Series(unittest.TestCase):
 def make(self,mode,purpose='competitive'):
    td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);base=Path(td.name);f=base/'bundle';f.mkdir()
    cand=base/'candidate';rap=f/s.EXE
    for c,path in ((True,cand),(False,rap)):
        source=FAKE.replace('CANDIDATE',repr(c)).replace('MODE_HERE',repr(mode)).replace('AP_HERE',repr(s.AP)).replace('BP_HERE',repr(s.BP))
        path.write_text(source);path.chmod(0o700)
    ah={};archive=base/'archive';archive.write_bytes(b'inert test release')
    for n in s.ASSETS:
        p=f/n;p.write_bytes(('not a model: '+n).encode());ah[n]=s.sha(p)
    ctx=contextlib.ExitStack();self.addCleanup(ctx.close)
    ctx.enter_context(patch.multiple(s,CAND=s.sha(cand),OPP=s.sha(rap),ASSETS=ah))
    ctx.enter_context(patch.dict(s.formal.STABLE,{'archive':s.sha(archive)}))
    # Skip only the host AVX512 requirement if test runs elsewhere; interpreters need no such ISA.
    ohost=s.host
    ctx.enter_context(patch.object(s,'host',lambda:{**ohost(),'arch':'x86_64','isa_flags':['avx512_vnni','avx512f','bmi2']}))
    self.a=SimpleNamespace(state=base/'series',distribution=f,candidate=cand,archive=archive,
        purpose=purpose,cpus=[min(os.sched_getaffinity(0))],address_space=512<<20,tt_bytes=32<<20)
    self.sc=s.stage(self.a);self.e=self.a.state/'evidence';return self.a.state
 def prep(self,mode):
    self.make(mode);self.pr=s.run(self.a.state,self.sc,'preflight')['preflight_receipt'];return self.pr
 def test_irrevocably_preflight_only_scope(self):
    self.make('win','preflight-only');r=s.run(self.a.state,self.sc,'preflight')
    self.assertEqual(r['preflight'],'VERIFIED')
    with self.assertRaisesRegex(ValueError,'permanently excludes'):s.run(self.a.state,self.sc,'games',r['preflight_receipt'])
    self.assertFalse((self.e/'started.json').exists())
 def test_fake_two_nonwins_exact_protocol_per_move(self):
    self.prep('loss');d=s.run(self.a.state,self.sc,'games',self.pr)
    self.assertEqual((d['state'],d['counts']['losses'],d['unstarted']),('TARGET_IMPOSSIBLE',2,list(range(3,11))))
    self.assertEqual([x['color'] for x in d['fixture_results']],[1,2])
    for p in self.e.glob('game-*.jsonl'):
        z=s.rows(p);self.assertTrue(all((r['hard_ms'],r['nominal_ms'])==(20000,20000) for r in z if r['t']=='intent'))
        self.assertEqual([r['pre_profile'] for r in z if r['t']=='setup_ok' and r['side']=='candidate'],['SEARCH_PROFILE v1 deep_search=1 ceiling=16 thread_num=1 team_limit=1'])
    with self.assertRaises(ValueError):s.run(self.a.state,self.sc,'games',self.pr)
    self.assertEqual(s.audit(self.e,self.sc,d['final_receipt'])['state'],'TARGET_IMPOSSIBLE')
 def test_fake_ten_actual_colors_and_separate_external_fingerprints(self):
    self.prep('win')
    with self.assertRaises(ValueError):s.run(self.a.state,self.sc,'games','0'*64)
    out=s.run(self.a.state,self.sc,'games',self.pr);self.assertEqual((out['state'],out['counts']['wins']),('QUALIFIED',10))
    self.assertEqual([r['color'] for r in out['fixture_results']],[1,2]*5);self.assertFalse(out['official_hardware_max_certified'])
    with self.assertRaises(ValueError):s.audit(self.e,self.sc,'0'*64)
 def test_before_start_no_auth_changed_assets_and_no_stage_overwrite(self):
    self.make('loss');self.assertEqual(s.audit(self.e,self.sc)['preflight'],'UNSTARTED')
    with self.assertRaises(FileExistsError):s.stage(self.a)
    with self.assertRaises(ValueError):s.run(self.a.state,self.sc,'games','1'*64)
    p=self.a.state/'private/rapfi/config.toml';p.chmod(0o600);p.write_bytes(b'x')
    with self.assertRaises(ValueError):s.run(self.a.state,self.sc,'preflight')
    self.assertFalse((self.e/'started.json').exists())
 def test_missing_deep_readback_and_missing_net_quarantine_preflight(self):
    for mode in ('old','nnfail'):
        with self.subTest(mode=mode):
            self.make(mode);r=s.run(self.a.state,self.sc,'preflight')
            self.assertEqual(r['preflight'],'QUARANTINED')
            with self.assertRaises(ValueError):s.run(self.a.state,self.sc,'games',r['preflight_receipt'])
            self.assertFalse(list(self.e.glob('game-*.jsonl')))
 def test_engine_crash_not_loss_or_retry(self):
    self.prep('crash');r=s.run(self.a.state,self.sc,'games',self.pr)
    self.assertEqual((r['state'],r['counts']['scored'],r['unstarted']),('QUARANTINED',0,list(range(2,11))))
    with self.assertRaises(ValueError):s.run(self.a.state,self.sc,'games',self.pr)
 def test_killed_controller_cannot_resume_and_no_forfeit(self):
    self.prep('hang')
    proc=multiprocessing.get_context('fork').Process(target=s.run,args=(self.a.state,self.sc,'games',self.pr));proc.start()
    try:
        j=self.e/'game-01.jsonl';start=time.monotonic()
        while (not j.exists() or b'"t":"intent"' not in j.read_bytes()) and time.monotonic()-start<5:time.sleep(.01)
        self.assertTrue(j.exists() and b'"t":"intent"' in j.read_bytes());os.kill(proc.pid,signal.SIGKILL);proc.join(3)
    finally:
        if proc.is_alive():proc.kill();proc.join()
    r=s.audit(self.e,self.sc);self.assertEqual((r['state'],r['open_attempt'],r['counts']['scored']),('UNSEALED_NO_RESUME',1,0))
    with self.assertRaises(ValueError):s.run(self.a.state,self.sc,'games',self.pr)
 @unittest.skipUnless(os.environ.get('FORMAL_SLOW_FAKE')=='1','optional actual 20-second sleeping fake')
 def test_actual_wall_deadline_without_forged_nanoseconds(self):
    self.prep('hang');lo=time.monotonic();r=s.run(self.a.state,self.sc,'games',self.pr);elapsed=time.monotonic()-lo
    self.assertEqual((r['state'],r['counts']['scored']),('QUARANTINED',0));self.assertGreaterEqual(elapsed,20)
    f=next(z for z in s.rows(self.e/'game-01.jsonl') if z['t']=='turn_failure')
    self.assertGreaterEqual(f['hi']-f['lo'],20_000_000_000);self.assertIsNone(f['unadmitted_reply'])
 def test_tamper_board_clock_over_hard_limit(self):
    self.prep('loss');s.run(self.a.state,self.sc,'games',self.pr);p=self.e/'game-01.jsonl';z=s.rows(p)
    r=next(r for r in z if r['t']=='response');r['hi']=r['lo']+20_000_000_001
    p.write_bytes(b''.join(s.pack(q) for q in z))
    with self.assertRaises(ValueError):s.audit(self.e,self.sc)
if __name__=='__main__':unittest.main()
