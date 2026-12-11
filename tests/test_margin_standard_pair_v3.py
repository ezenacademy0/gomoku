"""No real inputs, binary discovery or network. Linux native processes here are generated mocks."""
import contextlib,hashlib,importlib,multiprocessing,os,signal,sys,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'tests')]
import margin_standard_pair_v3 as v
import test_deep_standard_match_v2 as oldtests
FAKE=oldtests.FAKE.replace("if MODE=='hang' and C:time.sleep(12)","""if MODE=='hang' and C:time.sleep(12)
 if MODE=='late' and C:time.sleep(3.15)
 if MODE=='burst':
  for i in range(2600):echo('MESSAGE dry telemetry '+str(i)+' '+'x'*40)
 if MODE=='cap' and C:
  for i in range(30000):echo('MESSAGE dry '+'q'*110)
 if MODE=='badutf' and C:os.write(sys.stdout.fileno(),b'\\xff\\n')""").replace("if post and C and MODE=='timeout':time.sleep(2.7)","if post and C and MODE=='timeout':time.sleep(3.15)")
FAKE=FAKE.replace("echo(str(x)+','+str(y))","""if MODE=='split' and C:
  os.write(sys.stdout.fileno(),str(x).encode()+b',');time.sleep(.015);os.write(sys.stdout.fileno(),str(y).encode()+b'\\n')
 else:echo(str(x)+','+str(y))
 if MODE=='duplicate' and C:echo('14,14')""")
class Pure(unittest.TestCase):
 def test_profiles_opens_never_merge(self):
    a=v.slots('0'*64);self.assertEqual([r['color'] for r in a],[1,2]);self.assertTrue(a[0]['opening']==a[1]['opening']==[[7,7],[8,8],[6,8],[8,6],[9,9],[5,7]])
    self.assertFalse(v.contract()['may_formally_qualify']);self.assertEqual((v.NOM,v.HARD),(2300,3000))
    self.assertNotEqual(v.slots('0'*64)[0]['fixture_id'],v.prior.fixtures(v.prior.D,'0'*64)[0]['fixture_id'])
 def test_newline_receipt_timestamp_in_second_chunk(self):
    k={'phase':'move','start_ns':100,'finish_ns':1000,'raw_bytes':6,'rx':[[125,v.b.b64(b'2,')],[400,v.b.b64(b'3\nO')],[800,v.b.b64(b'K')]]}
    self.assertEqual(v.b.wire_lines(k),([(400,'2,3')],b'OK'))
@unittest.skipUnless(sys.platform.startswith('linux'),'Linux process supervision')
class Native(unittest.TestCase):
 def setup_scope(self,mode):
    # Previous suite's factory only constructs inert fixture files, returns a fresh test directory;
    # all real binary/model identities replaced in memory inside the fixture; no official process ever runs.
    with patch.object(oldtests,'FAKE',FAKE):
        legacy,h=oldtests.Native.make(self,mode)
    root=legacy.parent;s=root/'margin-unique'
    sid=v.stage(s,root/'candidate',root/'bundle',root/'archive')
    return s,sid
 def ready(self,mode):
    s,sid=self.setup_scope(mode);q=v.pre(s,sid);self.assertEqual(q['status'],'READY_OWN_V3_ONLY');return s,sid,q['preflight_receipt']
 def test_fake_symmetric_scores_and_raw_timing(self):
    s,sid,token=self.ready('wins');o=v.play(s,sid,token);self.assertEqual((o['state'],o['wins'],o['scored']),('PAIRED_DIAGNOSTIC_FINISHED',2,2))
    self.assertFalse(o['qualification']);self.assertEqual([q['candidate_color'] for q in o['games']],[1,2])
    for n in [1,2]:
        z=v.old.rows(s/'evidence'/f'game-{n:02}.jsonl')
        self.assertTrue(all((r['nominal_ms'],r['hard_ms'])==(2300,3000) for r in z if r['t']=='intent'))
        self.assertEqual(len([r for r in z if r['t']=='setup_step' and r['step'].get('cmd')=='INFO timeout_turn 2300']),2)
        for r in z:
            if r['t']=='window':
                w=r['wire'];self.assertTrue(w['rx']);self.assertLessEqual(w['finish_ns']-w['start_ns'],3_000_000_000)
    with self.assertRaises(ValueError):v.play(s,sid,token)
 def test_bursty_chatter_no_fsync_in_clock(self):
    s,h,pr=self.ready('burst');active=[False];old=v.b.BufferedWire.move;real=os.fsync
    def check(fd):
        if active[0]:raise RuntimeError('fsync inside timed path')
        return real(fd)
    def checked(self,*args):
        active[0]=True
        try:return old(self,*args)
        finally:active[0]=False
    with patch.object(v.b.BufferedWire,'move',checked),patch.object(os,'fsync',check):o=v.play(s,h,pr)
    self.assertEqual(o['scored'],2)
    z=v.old.rows(s/'evidence/game-01.jsonl');ws=[r['wire'] for r in z if r['t']=='window'];self.assertTrue(all(w['raw_bytes']>131072 and len(w['rx'])>15 for w in ws))
 def test_split_coordinate_and_tampered_raw_rejected(self):
    s,h,pr=self.ready('split');o=v.play(s,h,pr);self.assertEqual(o['scored'],2)
    f=s/'evidence/game-01.jsonl';z=v.old.rows(f);w=next(r['wire'] for r in z if r['t']=='window' and r['role']==v.C)
    # The first chunk containing an unterminated coordinate and the next chunk actually finish it at distinct times.
    chunks=[(t,v.b.unb64(src)) for t,src in w['rx']]
    self.assertTrue(any(c.endswith(b',') for ts,c in chunks if ts<w['coordinate_read_ns']))
    w['coordinate_read_ns']-=1;f.write_bytes(b''.join(v.old.pack(r) for r in z))
    with self.assertRaises(ValueError):v.audit(s/'evidence',h,o['receipt'])
 def test_budget_cannot_escape_with_slow_postfence(self):
    s,h,pr=self.ready('timeout');o=v.play(s,h,pr);self.assertEqual((o['scored'],o['state'],o['unstarted']),(0,'QUARANTINED_NO_RETRY',[2]))
    z=v.old.rows(s/'evidence/game-01.jsonl');w=next(r['wire'] for r in z if r['t']=='window');self.assertIsNotNone(w['coordinate']);self.assertIsNone(w['post']);self.assertGreaterEqual(w['finish_ns']-w['start_ns'],3_000_000_000)
 def test_late_coordinate_never_admitted(self):
    s,h,pr=self.ready('late');o=v.play(s,h,pr);self.assertEqual((o['scored'],o['games'][0]['competitive_plies']),(0,0))
    rows=v.old.rows(s/'evidence/game-01.jsonl');self.assertFalse(any(r['t']=='admit' for r in rows));self.assertIsNone(next(r['wire']['coordinate'] for r in rows if r['t']=='window'))
 def test_extra_coordinate_unsafe_and_overflow_failclosed(self):
    for mode in ('duplicate','cap','badutf'):
      with self.subTest(mode=mode):
       s,h,pr=self.ready(mode);q=v.play(s,h,pr);self.assertEqual((q['scored'],q['unstarted']),(0,[2]))
       win=next(r['wire'] for r in v.old.rows(s/'evidence/game-01.jsonl') if r['t']=='window')
       self.assertEqual(win['terminal'],'fault');self.assertLessEqual(win['raw_bytes'],v.b.MAX_BYTES)
 def test_preflight_orphans_and_wrong_receipts(self):
    s,h,pr=self.ready('wins')
    with self.assertRaises(ValueError):v.play(s,h,'b75eb1c259ee2f36e70e91fb1763e4c4a2d43cf49c18a6b8d311befb1ab7df27')
    self.assertFalse((s/'evidence/games.started.json').exists())
    s,h=self.setup_scope('badnet');q=v.pre(s,h);self.assertEqual(q['status'],'QUARANTINED_NO_RETRY')
    with self.assertRaises(ValueError):v.play(s,h,q['preflight_receipt'])
 def test_killed_inflight_intent_no_score_no_rerun(self):
    s,h,pr=self.ready('hang');proc=multiprocessing.get_context('fork').Process(target=v.play,args=(s,h,pr));proc.start()
    try:
        f=s/'evidence/game-01.jsonl';until=time.monotonic()+5
        while (not f.exists() or b'"t":"intent"' not in f.read_bytes()) and time.monotonic()<until:time.sleep(.005)
        self.assertTrue(f.exists() and b'"t":"intent"' in f.read_bytes());os.kill(proc.pid,signal.SIGKILL);proc.join(2)
    finally:
        if proc.is_alive():proc.kill();proc.join()
    q=v.audit(s/'evidence',h);self.assertEqual((q['state'],q['scored'],q['open_attempt']),('UNSEALED_NO_RESUME',0,1))
    with self.assertRaises(ValueError):v.play(s,h,pr)
if __name__=='__main__':unittest.main()
