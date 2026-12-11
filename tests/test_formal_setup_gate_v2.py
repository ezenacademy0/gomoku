"""Pure scripted fakes and real OS processes running only generated mock code; never official engines."""
import contextlib,hashlib,importlib.util,json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import formal_setup_gate_v2 as g
def examples(counts,keep=False):
    out=[]
    for i,n in enumerate(counts):
        names=['ancillary'+str(j) for j in range(7)]+[('same' if keep else str(i))+':'+str(j) for j in range(n)]
        ids=sorted(hashlib.sha256(x.encode()).hexdigest() for x in names);size=len(ids)
        out.append(dict(type='idle_os_observation_v2',phase='options_fenced',access_errors={},enumerated_before=size,enumerated_after=size,
            status_threads=size,same_visible_task_ids=True,process_affinity=g.CP,soft_hard_as=[g.AS,g.AS],
            task_summaries=[dict(count=size,cpu_mask=g.CP,linux_state='S')],pseudonymous_task_ids=dict(before=ids,after=ids,errors={})))
    return out
class Fakes(unittest.TestCase):
    def test_full_replacement(self):
        self.assertEqual(g.topology(examples([3,1,3,1,3])),[10,8,10,8,10])
    def test_counts_only_not_proof(self):
        for arr in ([3,1,3,1,3],[3,1,1,1,3],[3,3,1,3,1]):
            with self.assertRaises(ValueError):g.topology(examples(arr,True))
    def test_volatile_os_ids_or_wrong_limits(self):
        for change in ('ids','as','threads'):
            r=examples([3,1,3,1,3])
            if change=='ids':r[0]['pseudonymous_task_ids']['after']=None
            if change=='as':r[0]['soft_hard_as']=[1,1]
            if change=='threads':r[0]['status_threads']+=1
            with self.assertRaises(ValueError):g.topology(r)
    def test_no_competitive_interface_or_extra_work(self):
        for role in g.ROLES:
            z=[q for _,q,_ in g.listcmds(role)];self.assertEqual(z.count(g.old.WARM),1)
            self.assertFalse(any(s.startswith(('BEGIN','TURN','SWAP')) for s in z))
        self.assertEqual([q for p,q,e in g.listcmds(g.R) if p.startswith('count') and q.startswith('INFO')],['INFO thread_num 1','INFO thread_num 3','INFO thread_num 1','INFO thread_num 3'])
    def test_reject_unrelated_weight_and_explicit_fallback(self):
        for x in ('MESSAGE mix9svq nnue: load weight from other.bin','MESSAGE Evaluator set to other.','MESSAGE failed','MESSAGE fallback'):
            self.assertFalse(g.safe_detail(x))
        self.assertTrue(g.safe_detail(g.old.NEURAL));self.assertTrue(g.safe_detail(g.old.MIX))
    def test_evaluator_only_not_weight(self):
        with self.assertRaises(ValueError):g.check_diag(g.R,[g.old.MIX,g.old.CLEAR])
FAKE=r"""#!/usr/bin/env python3
import os,sys,time,threading
candidate=IS_C;mode=MODE;workers=[];ancillary=[];requests={};inboard=False
def say(line):print(line,flush=True)
def resize(n):
 for e,t in workers:e.set()
 for e,t in workers:t.join()
 workers.clear()
 for _ in range(n):
  e=threading.Event();t=threading.Thread(target=e.wait,daemon=True);t.start();workers.append((e,t))
if not candidate:
 for _ in range(4):
  e=threading.Event();t=threading.Thread(target=e.wait,daemon=True);t.start();ancillary.append((e,t))
for line in sys.stdin:
 q=line.strip()
 if q=='END':break
 if q=='START 15':say('OK');continue
 if q=='ABOUT':say(A if candidate else B);continue
 if q=='YXSHOWHASHUSAGE':say('MESSAGE Transposition table full: 0.0%');continue
 if q=='YXHASHCLEAR':say('MESSAGE Transposition table cleared.');continue
 if q=='RESTART':say('OK');continue
 if q.startswith('INFO '):
  _,k,val=q.split();requests[k]=val
  if not candidate and k=='thread_num' and not mode=='nochange':resize(int(val))
  continue
 if q=='YXSEARCHPROFILE':say('UNKNOWN' if mode=='noack' else PROFILE);continue
 if q=='BOARD':inboard=True;continue
 if q=='DONE' and inboard:
  if mode=='crash':os._exit(17)
  if not candidate:
   say(MIX)
   if mode!='badnet':say(NET)
  say('6,7');inboard=False;continue
 if inboard:continue
 say('ERROR unknown')
resize(0)
"""
@unittest.skipUnless(sys.platform.startswith('linux'),'Linux procfs fake-native tests')
class Native(unittest.TestCase):
 def setup_scope(self,mode):
    root=Path(tempfile.mkdtemp());self.addCleanup(__import__('shutil').rmtree,root);dist=root/'bundle';dist.mkdir()
    cp=sorted(os.sched_getaffinity(0))[:3]
    if len(cp)<3:self.skipTest('requires three visible CPUs for OS evidence')
    ca=root/'fake-candidate';ra=dist/g.old.EXE
    for isa,f in ((True,ca),(False,ra)):
        s=FAKE.replace('IS_C',str(isa)).replace('MODE',repr(mode)).replace('say(A if candidate else B)','say('+repr(g.old.AP)+' if candidate else '+repr(g.old.BP)+')')
        s=s.replace('else PROFILE)', 'else '+repr(g.PROFILE)+')').replace('say(MIX)','say('+repr(g.old.MIX)+')').replace('say(NET)','say('+repr(g.old.NEURAL)+')')
        f.write_text(s);f.chmod(0o700)
    assets={}
    for n in g.old.ASSETS:
        f=dist/n;f.write_text('fake fixture '+n);assets[n]=g.old.sha(f)
    arc=root/'fakearchive';arc.write_text('fixture')
    scope=root/'fresh';stack=contextlib.ExitStack();self.addCleanup(stack.close);host=g.old.host
    stack.enter_context(patch.multiple(g.old,CAND=g.old.sha(ca),OPP=g.old.sha(ra),ASSETS=assets))
    stack.enter_context(patch.dict(g.old.formal.STABLE,{'archive':g.old.sha(arc)}))
    stack.enter_context(patch.object(g,'CP',cp))
    stack.enter_context(patch.object(g.old,'host',lambda:{**host(),'arch':'x86_64','isa_flags':['avx512_vnni','avx512f','bmi2']}))
    sid=g.stageside(scope,dist,arc,ca);return scope,sid
 def test_success_sealed_and_offline_tamper_refusal(self):
    s,h=self.setup_scope('good');r=g.attempt(s,h);self.assertEqual(r['result'],'SETUP_OBSERVED_NO_GAMES');v=g.audit(s/'evidence',h,r['receipt'])
    self.assertEqual(v['rapfi_warmed_pre3_and_reversible_counts'],[8,6,8,6,8]);self.assertFalse(v['eligible_to_score'])
    with self.assertRaises(ValueError):g.attempt(s,h)
    with self.assertRaises(ValueError):g.audit(s/'evidence',h,'9'*64)
    p=s/'evidence/journal.jsonl';p.write_bytes(p.read_bytes().replace(b'YXSEARCHPROFILE',b'YXSEARCHPROFILX',1))
    with self.assertRaises(ValueError):g.audit(s/'evidence',h,r['receipt'])
 def test_fake_missing_readback_net_or_thread_response(self):
    for mode,why in [('noack','unexpected'),('badnet','missing exact'),('nochange','thread response'),('crash','closed')]:
     with self.subTest(mode=mode):
      s,h=self.setup_scope(mode);r=g.attempt(s,h);self.assertEqual(r['result'],'QUARANTINED_NO_RETRY')
      v=g.audit(s/'evidence',h,r['receipt']);self.assertIn(why,v['reason']);self.assertFalse(v['verified_completed_setup'])
      with self.assertRaises(ValueError):g.attempt(s,h)
if __name__=='__main__':unittest.main()
