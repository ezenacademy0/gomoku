"""Synthetic actors only. This suite never loads real neural weights or binaries."""
import contextlib,hashlib,json,os,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
T=Path(__file__).resolve().parents[1]/'tools';sys.path.insert(0,str(T))
import value_only_screen as v
FAKE='''#!/usr/bin/env python3
import os,sys
hybrid=HYBRID;mode=MODE;warm=True;buf=[];board=False;turn=0
def err(s):print(s,file=sys.stderr,flush=True)
def out(s):print(s,flush=True)
def stat(kind):
 if kind=="warm":err("NNSTAT 0 0 0 0 0")
 else:err("NNSTAT 9 %d 2 0 %d"%((4 if hybrid else 0),(1 if hybrid else 0)) if not(mode=="silent" and kind=="move" and hybrid) else "NNSTAT 9 0 2 1 0")
def step():
 global turn
 stat("move");x=turn if hybrid else turn*2;y=13 if hybrid else 1;turn+=1;out(f"{x},{y}")
if hybrid and mode!="no-init":err("NNLAB loaded 1 1 1")
for l in sys.stdin:
 c=l.strip()
 if c=="END":break
 elif c.startswith("START"):out("OK")
 elif c=="RESTART":warm=False;turn=0;out("OK")
 elif c.startswith("INFO"):pass
 elif c=="BOARD":board=True;buf=[]
 elif c=="DONE":
  board=False
  if warm:stat("warm");out("6,7")
  elif len(buf)==4:stat("cal");out("9,9")
  else:step()
 elif board:buf.append(c)
 elif c.startswith("TURN"):step()
'''
class Test(unittest.TestCase):
 def init(self,mode='normal'):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.p=Path(tmp.name);d=self.p/'b';(d/'host').mkdir(parents=True);(d/'native').mkdir();w=self.p/'w';w.mkdir()
  for role in (0,1):
   q=d/'host'/f'pbrain-{role}';q.write_text(FAKE.replace('HYBRID',str(bool(role))).replace('MODE',repr(mode)));q.chmod(0o700)
  so=d/'native'/'value-private.so';so.write_text('inert helper fixture')
  wk='dummy-model';(w/wk).write_text('inert bytes')
  self.ctx=contextlib.ExitStack();self.addCleanup(self.ctx.close);self.ctx.enter_context(patch.multiple(v,A=v.sha(d/'host/pbrain-1'),B=v.sha(d/'host/pbrain-0'),HELPER=v.sha(so),WEIGHTS={wk:v.sha(w/wk)},SYSTEM={'liblz4.so.1':'1'*64},mapped=lambda pid,role:v.expected_maps(role),bundle_proof=lambda d:None,verify_system=lambda:None));self.ctx.enter_context(v.profile())
  orig=os.sched_getaffinity(0);self.addCleanup(os.sched_setaffinity,0,orig)
  # Synthetic processes do not depend on historical logical CPU ID 3. If it is
  # absent, map that fixture label to one real allowed core, never widen affinity.
  if 3 not in orig:
   actual=min(orig);get=os.sched_getaffinity;set_cpu=os.sched_setaffinity
   self.ctx.enter_context(patch.object(os,'sched_getaffinity',lambda pid:{3 if n==actual else n for n in get(pid)}))
   self.ctx.enter_context(patch.object(os,'sched_setaffinity',lambda pid,cpus:set_cpu(pid,{actual if n==3 else n for n in cpus})))
  self.a=SimpleNamespace(state=self.p/'trial',bundle=d,weights=w);self.a.scope=v.stage(self.a);self.e=self.a.state/'evidence'
 def test_complete_and_replay_and_no_runtime_in_evidence(self):
  self.init();self.assertEqual(v.go(self.a),0);a=v.base.audit(self.e,self.a.scope);self.assertEqual((a['scored'],a['gate']),(8,'PASS'))
  self.assertTrue(all(p.suffix in ('.json','.jsonl') and str(self.p) not in p.read_text() for p in self.e.iterdir()))
  with self.assertRaises((ValueError,FileExistsError)):v.go(self.a)
 def test_missing_load_message_quarantines(self):
  self.init('no-init');self.assertEqual(v.go(self.a),2);a=v.base.audit(self.e,self.a.scope);self.assertEqual((a['scored'],a['gate']),(0,'NO_DECISION'));self.assertIn('loader',a['reason'])
 def test_silent_classic_fallback_never_scores(self):
  self.init('silent');self.assertEqual(v.go(self.a),2);a=v.base.audit(self.e,self.a.scope);self.assertEqual((a['scored'],a['not_started']),(0,list(range(2,9))));self.assertIn('silently fell back',a['reason'])
 def test_injected_weights_must_still_match_after_stage(self):
  self.init();q=self.a.state/'private/runtime/dummy-model';q.chmod(0o600);q.write_text('changed bytes')
  with self.assertRaisesRegex(ValueError,'changed'):v.go(self.a)
  self.assertFalse((self.e/'started.json').exists())
 def test_telemetry_and_kernel_identity_require_both_sides(self):
  for lines,role,k in [(['NNLAB fallback: no library'],'A','init'),(['NNSTAT 10 1 2 9 1'],'B','move'),(['NNSTAT 2 0 0 0 0'],'A','move'),(['NNSTAT 2 0 1 0 1'],'A','calibration')]:
   with self.assertRaises(ValueError):v.classify(lines,role,k)
if __name__=='__main__':unittest.main()
