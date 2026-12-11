"""Mock executables only, injected mock assets; cannot source official inputs."""
import contextlib,hashlib,json,multiprocessing,os,signal,sys,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import deep_standard_match_v2 as d
FAKE=r'''#!/usr/bin/env python3
import os,sys,time,threading
C=IS_C;MODE=SELECT_MODE;WORK=[];ANC=[];board=None;warm=False;post=False;k=0;opts={}
def echo(s):print(s,flush=True)
def resize(n):
 for ev,t in WORK:ev.set()
 for ev,t in WORK:t.join()
 WORK.clear()
 for i in range(n):
  ev=threading.Event();t=threading.Thread(target=ev.wait,daemon=True);t.start();WORK.append((ev,t))
def move():
 global k,post
 if MODE=='crash' and C:os._exit(17)
 if MODE=='hang' and C:time.sleep(12)
 win=(C if MODE in ('wins','timeout','crash','hang') else not C)
 x=k if win else 2*k;y=12 if win else 2;k+=1;post=True
 echo(str(x)+','+str(y))
if not C:
 for i in range(2):
  ev=threading.Event();t=threading.Thread(target=ev.wait,daemon=True);t.start();ANC.append((ev,t))
for line in sys.stdin:
 q=line.strip()
 if q=='END':break
 if q=='ABOUT':
  if post and C and MODE=='timeout':time.sleep(2.7)
  echo(C_ABOUT if C else R_ABOUT);post=False;continue
 if q=='YXSHOWHASHUSAGE':echo('MESSAGE Transposition table full: 0.0%');continue
 if q=='YXHASHCLEAR':echo('MESSAGE Transposition table cleared.');continue
 if q=='START 15' or q=='RESTART':echo('OK');continue
 if q.startswith('INFO '):
  _,key,val=q.split();opts[key]=val
  if not C and key=='thread_num':resize(int(val))
  continue
 if q=='YXSEARCHPROFILE':echo('UNKNOWN' if MODE=='old' else PROFILE_LINE);continue
 if q=='BOARD':board=[];continue
 if q=='DONE':
  if not warm:
   if not C:
    echo(MIX_LINE)
    if MODE!='badnet':echo(NET_LINE)
   echo('6,7');warm=True
  else:move()
  board=None;continue
 if board is not None:board.append(q);continue
 if q=='BEGIN' or q.startswith('TURN '):move();continue
 echo('UNKNOWN')
resize(0)
'''
class Pure(unittest.TestCase):
 def test_opening_and_profile_domains(self):
    a=d.fixtures(d.D,'a'*64);self.assertEqual(len(a),2);self.assertEqual([r['color'] for r in a],[1,2])
    self.assertEqual(a[0]['opening'],[[7,7],[8,7],[7,9],[9,8]]);self.assertEqual(a[0]['opening'],a[1]['opening'])
    self.assertTrue({r['fixture_id'] for r in a}.isdisjoint(r['fixture_id'] for r in d.fixtures(d.F,'a'*64)))
    self.assertFalse(d.contract(d.D)['local_20s_target_eligible']);self.assertEqual(d.disposition(d.D,['win','win'])['state'],'DIAGNOSTIC_FINISHED')
    self.assertEqual(d.disposition(d.F,['draw','loss'])['state'],'LOCAL_SHARED3_NINE_OF_TEN_IMPOSSIBLE');self.assertEqual(d.disposition(d.F,['win']*9)['state'],'NEXT')
 def test_overline_not_winning(self):
    b={(x,6):1 for x in range(6)}
    for x in range(6):self.assertFalse(d.old.exact(b,(x,6),1));self.assertFalse(d.old.match.wins(b,x,6,'standard'))
@unittest.skipUnless(sys.platform.startswith('linux'),'Linux subprocess mocks only')
class Native(unittest.TestCase):
 def make(self,mode,p=d.D):
    temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);root=Path(temp.name);dist=root/'bundle';dist.mkdir()
    ca=root/'candidate';ra=dist/d.old.EXE
    for c,f in ((True,ca),(False,ra)):
        src=FAKE
        for k,v in [('IS_C',c),('SELECT_MODE',mode),('C_ABOUT',d.old.AP),('R_ABOUT',d.old.BP),('PROFILE_LINE',d.gate.PROFILE),('NET_LINE',d.old.NEURAL),('MIX_LINE',d.old.MIX)]:src=src.replace(k,repr(v))
        f.write_text(src);f.chmod(0o700)
    arc=root/'archive';arc.write_bytes(b'fake archive');assets={}
    for n in d.old.ASSETS:
        f=dist/n;f.write_text('fake '+n);assets[n]=d.old.sha(f)
    cp=sorted(os.sched_getaffinity(0))[:3]
    if len(cp)!=3:self.skipTest('requires a 3-cpu mask')
    ctx=contextlib.ExitStack();self.addCleanup(ctx.close);original=d.old.host
    ctx.enter_context(patch.object(d.gate,'CP',cp));ctx.enter_context(patch.multiple(d.old,CAND=d.old.sha(ca),OPP=d.old.sha(ra),ASSETS=assets))
    ctx.enter_context(patch.dict(d.old.formal.STABLE,{'archive':d.old.sha(arc)}));ctx.enter_context(patch.object(d.old,'host',lambda:{**original(),'arch':'x86_64','isa_flags':['avx512_vnni','avx512f','bmi2']}))
    state=root/'scope';sid=d.stage(p,state,ca,dist,arc);return state,sid
 def ready(self,mode,p=d.D):
    s,h=self.make(mode,p);pr=d.pre(s,h);self.assertEqual(pr['preflight'],'READY_FOR_OWN_SCOPE_ONLY');return s,h,pr['preflight_receipt']
 def test_diag_two_verified_colors_deep_and_clocks(self):
    s,h,pr=self.ready('wins');out=d.play(s,h,pr);self.assertEqual((out['wins'],out['losses'],out['state']),(2,0,'DIAGNOSTIC_FINISHED'));self.assertFalse(out['formal_observation'])
    self.assertEqual([r['candidate_color'] for r in out['games']],[1,2]);self.assertTrue(all(0<r['peak_turn_ns']<=2_500_000_000 for r in out['games']))
    for n in (1,2):
        z=d.old.rows(s/'evidence'/f'game-{n:02}.jsonl')
        self.assertEqual([r['cmd'] for r in z if r['t']=='s_cmd' and r['cmd'].startswith('INFO timeout_turn')],['INFO timeout_turn 2500']*2)
        self.assertEqual(sum(r['t']=='s_ready' for r in z),2);self.assertEqual(sum(r['t']=='s_rx' and r['v']=={'raw':d.gate.PROFILE} for r in z),2)
        self.assertTrue(any(r['t']=='s_rx' and r['v']=={'raw':d.old.NEURAL} for r in z))
    with self.assertRaises(ValueError):d.play(s,h,pr)
    f=s/'evidence/game-01.jsonl';q=d.old.rows(f);ix=next(i for i,r in enumerate(q) if r['t']=='move_reply');q[ix]['hi']=q[ix]['lo']+2_500_000_001;f.write_bytes(b''.join(d.old.pack(x) for x in q))
    with self.assertRaises(ValueError):d.audit(s/'evidence',h,out['receipt'])
 def test_formal_two_losses_stop(self):
    s,h,pr=self.ready('loss',d.F);o=d.play(s,h,pr);self.assertEqual((o['scored'],o['state'],o['unstarted']),(2,'LOCAL_SHARED3_NINE_OF_TEN_IMPOSSIBLE',list(range(3,11))))
    q=d.old.rows(s/'evidence/game-01.jsonl');self.assertTrue(all(t['hard_ms']==t['nominal_ms']==20000 for t in q if t['t']=='move_intent'))
 def test_formal_ten_and_external_anchor(self):
    s,h,pr=self.ready('wins',d.F);o=d.play(s,h,pr);self.assertEqual((o['wins'],len(o['games']),o['local_20s_target_observed']),(10,10,True))
    self.assertEqual([r['candidate_color'] for r in o['games']],[1,2]*5);self.assertFalse(o['formal_observation']);self.assertFalse(d.audit(s/'evidence',h)['local_20s_target_observed'])
 def test_foreign_receipt_old_scope_and_asset_drift(self):
    s,h,pr=self.ready('wins')
    with self.assertRaises(ValueError):d.play(s,h,'da65e02bcd8aaa3812a4a41007fd47074b11da9681b4942317ea08125396b5d7')
    with self.assertRaises(ValueError):d.play(s,'8'*64,pr)
    f=s/'rapfi/config.toml';f.chmod(0o600);f.write_text('wrong')
    with self.assertRaises(ValueError):d.play(s,h,pr)
    self.assertFalse((s/'evidence/games.started.json').exists())
 def test_sealed_quarantine_preflight(self):
    for mode in ('old','badnet'):
     with self.subTest(mode=mode):
      s,h=self.make(mode);o=d.pre(s,h);self.assertEqual(o['preflight'],'QUARANTINED_NO_RETRY')
      with self.assertRaises(ValueError):d.play(s,h,o['preflight_receipt'])
      with self.assertRaises(ValueError):d.pre(s,h)
 def test_real_postfence_timeout_not_a_loss(self):
    s,h,pr=self.ready('timeout');o=d.play(s,h,pr);self.assertEqual((o['scored'],o['unstarted'],o['state']),(0,[2],'QUARANTINED_NO_RETRY'))
    r=o['games'][0];self.assertEqual((r['competitive_plies'],r['unadmitted_ply']),(0,5));self.assertGreaterEqual(r['failed_turn_ns'],2_500_000_000)
    ev=next(q for q in d.old.rows(s/'evidence/game-01.jsonl') if q['t']=='move_fault');self.assertEqual(ev['unadmitted'],'0,12');self.assertIsNone(ev['post'])
 def test_fake_crash_no_loss(self):
    s,h,pr=self.ready('crash');o=d.play(s,h,pr);self.assertEqual((o['scored'],o['unstarted'],o['state']),(0,[2],'QUARANTINED_NO_RETRY'))
 def test_manager_killed_no_resume(self):
    s,h,pr=self.ready('hang');proc=multiprocessing.get_context('fork').Process(target=d.play,args=(s,h,pr));proc.start()
    try:
        j=s/'evidence/game-01.jsonl';until=time.monotonic()+5
        while (not j.exists() or b'move_intent' not in j.read_bytes()) and time.monotonic()<until:time.sleep(.01)
        self.assertTrue(j.exists() and b'move_intent' in j.read_bytes());os.kill(proc.pid,signal.SIGKILL);proc.join(2)
    finally:
        if proc.is_alive():proc.kill();proc.join()
    o=d.audit(s/'evidence',h);self.assertEqual((o['state'],o['open_attempt'],o['scored']),('UNSEALED_NO_RESUME',1,0))
    with self.assertRaises(ValueError):d.play(s,h,pr)
if __name__=='__main__':unittest.main()
