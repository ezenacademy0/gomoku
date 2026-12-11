import contextlib,hashlib,json,os,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fixture_affinity import synthetic_cpu3
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import policy_only_screen as s
F='''#!/usr/bin/env python3
import sys
role=ROLE;fault=FAULT;warm=True;turn=0;marks=[];board=False
def say(x):print(x,flush=True)
def err(x):print(x,file=sys.stderr,flush=True)
def stats(k):
 active=int(role and k!='warm' and not(k=='move' and fault=='fallback'))
 if fault=='nochild' and k=='cal':child=0
 else:child=2*active
 err(f'PSTAT {active} {child} 0 0');err(f'NNSTAT {0 if k=="warm" else 10} {int(fault=="leaf" and k=="move")} {0 if k=="warm" else 2} 0 {active}')
def move():
 global turn
 stats('move');say(f'{turn if role else 2*turn},{13 if role else 1}');turn+=1
if role and fault!='init':err('POLICYLAB standard_loaded 1')
for line in sys.stdin:
 t=line.strip()
 if t=='END':break
 if t.startswith('INFO'):continue
 if t.startswith('START'):say('OK')
 elif t=='RESTART':warm=False;turn=0;say('OK')
 elif t=='BOARD':marks=[];board=True
 elif t=='DONE':
  board=False
  if warm:stats('warm');say('6,7')
  elif len(marks)==4:stats('cal');say('9,9')
  else:move()
 elif board:marks.append(t)
 elif t.startswith('TURN'):move()
'''
class Checks(unittest.TestCase):
 def fake(self,mode='ok'):
    t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);p=Path(t.name)
    b=p/'bundle';w=p/'weights';(b/'host').mkdir(parents=True);(b/'native').mkdir();w.mkdir()
    for v in (0,1):
        q=b/'host'/f'pbrain-policy{v}';q.write_text(F.replace('ROLE',str(v)).replace('FAULT',repr(mode)));q.chmod(0o700)
    h=b/'native/policy-private.so';h.write_bytes(b'not an ELF');(w/s.NET).write_bytes(b'not a model')
    ctx=contextlib.ExitStack();self.addCleanup(ctx.close)
    synthetic_cpu3(self,ctx)
    ctx.enter_context(patch.multiple(s,A=s.sha(b/'host/pbrain-policy1'),B=s.sha(b/'host/pbrain-policy0'),
       HELPER=s.sha(h),NH=s.sha(w/s.NET),bundleproof=lambda _:None))
    ctx.enter_context(patch.multiple(s.elf,expected=lambda r:[s.A if r=='A' else s.B],
       mapped=lambda pid,r:s.elf.expected(r),closure=lambda e,h,r:{'engine':{'sha256':s.sha(e),'requires':[]}}))
    ctx.enter_context(s.profile())
    pre=SimpleNamespace(state=p/'cal',bundle=b,weights=w);pre.scope=s.preflight_stage(pre)
    a=SimpleNamespace(state=p/'study',bundle=b,weights=w,preflight=pre.state/'evidence',preflight_scope=pre.scope)
    return pre,a
 def test_assigned_fakes_without_competitive_preflight(self):
    pre,a=self.fake();self.assertEqual(s.preflight(pre),'VERIFIED')
    with self.assertRaises(FileExistsError):s.preflight(pre)
    a.scope=s.stage(a);e=a.state/'evidence';self.assertFalse(list(e.glob('game-*')))
    self.assertEqual(s.d.run(a),0);self.assertEqual(s.d.audit(e,a.scope)['gate'],'PASS')
    with self.assertRaises(ValueError):s.d.run(a)
    self.assertTrue(all(str(a.state) not in q.read_text() for q in e.iterdir()))
 def test_missing_root_child_telemetry_cannot_stage_actual_games(self):
    pre,a=self.fake('nochild');self.assertEqual(s.preflight(pre),'STOPPED')
    with self.assertRaises(ValueError):s.stage(a)
    self.assertFalse(a.state.exists())
 def test_uncalibrated_changed_preflight_receipt_refused(self):
    pre,a=self.fake();self.assertEqual(s.preflight(pre),'VERIFIED');a.scope=s.stage(a)
    p=a.state/'evidence/preflight-receipt.json';p.chmod(0o600);p.write_bytes(p.read_bytes()+b'\n')
    with self.assertRaises(ValueError):s.checked(a.state/'evidence',a.scope)
 def test_searched_fallback_halts_unsampled_schedule(self):
    pre,a=self.fake('fallback');self.assertEqual(s.preflight(pre),'VERIFIED');a.scope=s.stage(a)
    self.assertEqual(s.d.run(a),2);out=s.d.audit(a.state/'evidence',a.scope)
    self.assertEqual((out['scored'],out['not_started']),(0,list(range(2,9))))
 def test_neural_value_forbidden_even_when_active_policy(self):
    with self.assertRaises(ValueError):s.telemetry(['PSTAT 1 2 0 0','NNSTAT 10 1 2 0 1'],'A','move')
    self.assertEqual(s.has_block([(3,5),(10,0),(4,5),(12,1),(5,5),(9,2),(6,5)]),True)
 def test_recursive_runtime_contains_lz4_child_but_not_control(self):
    h=s.elf.SYSTEM['libxxhash.so.0'];self.assertIn(h,s.elf.expected('A'));self.assertNotIn(h,s.elf.expected('B'))
if __name__=='__main__':unittest.main()
