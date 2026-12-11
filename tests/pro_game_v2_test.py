"""All processes here are fake Python actors; no stock engine or real game."""
import json,os,pathlib,sys,tempfile,unittest
from unittest.mock import patch
P=pathlib.Path
sys.path.insert(0,str(P(__file__).resolve().parents[1]/'tools'))
import pro_game_v2 as d
FAKE='''#!/usr/bin/env python3
import sys,time
ROLE,MODE=__ROLE__,__MODE__
seq=[(7,7),(0,0),(11,7),(0,2),(8,7),(2,0),(9,7),(2,2),(10,7)]
if MODE=='white-win':seq=[(7,7),(0,0),(11,7),(2,0),(8,8),(3,0),(10,11),(4,0),(14,14),(1,0)]
n=0;mode='';phase='';mask=False;clean=False;busy=0
def out(s):print(s,flush=True)
def choose():
 global n,busy
 if ROLE=='candidate' and MODE=='timeout' and n==0:return
 p=(7,7) if ROLE=='rapfi' and MODE=='illegal' and n==1 else seq[n]
 out('%d,%d'%p);n+=1
 if ROLE=='candidate' and MODE=='duplicate' and n==1:out('13,13')
 if ROLE=='rapfi':busy=time.monotonic()+.009
for line in sys.stdin:
 l=line.strip()
 if l=='END':break
 if time.monotonic()<busy:continue
 if l=='ABOUT':
  if ROLE=='candidate':out('name="Gomoku baseline", version="0.1"')
  else:out('ERROR bad cleanup' if clean and MODE=='restore' else 'name="Rapfi",version="FAKE"')
 elif l=='YXSHOWHASHUSAGE':out('MESSAGE Transposition table full: 0.0%')
 elif l=='START 15':out('OK')
 elif l.startswith('INFO opening '):mode=l.split()[-1].upper()
 elif l=='YXOPENINGINFO':out('OPENING '+mode)
 elif l=='RESTART':n=0;out('OK')
 elif l=='YXHASHCLEAR':out('MESSAGE Transposition table cleared.')
 elif l=='YXBLOCKRESET':mask=False;clean=True
 elif l.startswith('INFO '):continue
 elif l=='BEGIN':n=0;choose()
 elif l.startswith('TURN '):
  other=tuple(map(int,l.split()[1].split(',')))
  if other!=seq[n]:out('ERROR out of sync');continue
  n+=1;choose()
 elif l in ('BOARD','YXBLOCK'):
  coords=[]
  for z in sys.stdin:
   if z.strip()=='DONE':break
   coords.append(z.strip())
  if l=='YXBLOCK':mask=True;continue
  if len(coords)==8 and '1,1,2' in coords:
   if ROLE=='rapfi':out('MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4')
   out('6,7');continue
  n=len(coords);choose()
 else:out('ERROR unexpected input: '+l)
'''
class ProV2(unittest.TestCase):
    def trial(self,mode,expected):
        with tempfile.TemporaryDirectory() as root:
            root=P(root);paths={}
            for role in ('candidate','rapfi'):
                p=paths[role]=root/(role+'-fake');p.write_text(FAKE.replace('__ROLE__',repr(role)).replace('__MODE__',repr(mode)));p.chmod(0o700)
            # This is specifically a mock-only sandbox profile: the real CLI
            # checks its official opponent hash and weights before spawning anything.
            with patch.object(d,'RAPFI_EXE_HASH',d.sha(paths['rapfi'])),patch.object(os,'sched_getaffinity',return_value={3}):
                e=root/'fake-evidence';sc=d.stage(e,d.sha(paths['candidate']));m=d.checked(e,sc)
                ok=d.once(e,sc,m,paths,lambda _:d.PIN);self.assertEqual(ok,expected==['complete']*4)
                r=d.audit(e,sc);self.assertEqual([z['status'] for z in r['slots']],expected)
                with self.assertRaises((ValueError,FileExistsError)):d.once(e,sc,m,paths,lambda _:d.PIN)
                for i,z in enumerate(r['slots']):
                    if z['status']=='complete':
                        winner,ply=(2,10) if mode=='white-win' else (1,9)
                        self.assertEqual((z['winner'],z['plies'],z['outcome']),(winner,ply,'candidate_win' if z['slot']['side']==winner else 'candidate_loss'))
                if mode=='normal':
                    self.assertEqual(len({s['slot']['id'] for s in r['slots']}),4)
                    p=d.fp(e,1);raw=p.read_text();rows=[json.loads(x) for x in raw.splitlines()]
                    def reject(changes):
                        p.write_text(''.join(d.pack(z)+'\n' for z in changes))
                        with self.assertRaises((ValueError,KeyError,IndexError,TypeError)):d.audit_slot(p,m['slots'][1],sc,m)
                    reject([z for z in rows if z['t']!='restore-ack'])
                    b=next(z for z in rows if z['t']=='issue' and z['ply']==3);reject(rows[:rows.index(b)]+[b]+rows[rows.index(b):])
                    reject([dict(z,ns=500000001) if z['t']=='turn-end' else z for z in rows])
                    p.write_text(raw);self.assertEqual(d.audit(e,sc)['state'],'complete')
                elif 'incomplete' in expected:
                    n=expected.index('incomplete');rows=[json.loads(line) for line in d.fp(e,n).read_text().splitlines()]
                    self.assertIsNone(rows[-1]['winner']);self.assertTrue(rows[-1]['reason'])
                    if mode=='restore':self.assertTrue(any(q['t']=='turn-error' and q['ply']==3 for q in rows));self.assertEqual(r['slots'][n]['plies'],2)
                    if mode=='timeout':self.assertEqual(len([q for q in rows if q['t']=='issue']),1)
    def test_complete_paired_profiles_and_reject_tampering(self):self.trial('normal',['complete']*4)
    def test_white_wins_the_four_fake_fixtures(self):self.trial('white-win',['complete']*4)
    def test_no_retry_timeout(self):self.trial('timeout',['incomplete']+['unstarted']*3)
    def test_occupied_move_refused_without_score(self):self.trial('illegal',['incomplete']+['unstarted']*3)
    def test_duplicate_coordinate_refused(self):self.trial('duplicate',['incomplete']+['unstarted']*3)
    def test_mask_restore_failure_is_not_scored(self):self.trial('restore',['complete','incomplete','unstarted','unstarted'])
    def test_exact_five_previously_observed(self):
        # Fixed immutable real synthetic trace 41266a74; no process is launched.
        pts=[(7,7),(4,3),(11,8),(4,9),(9,11),(2,7),(14,1),(1,6),(1,14),(3,8),(14,12),(0,5)]
        hist=[(*p,1+i%2) for i,p in enumerate(pts)]
        for f in (d.adjudicate,d.independent):
            self.assertIsNone(f('pro',hist[:-1]));self.assertEqual(f('pro',hist),2)
            with self.assertRaises(ValueError):f('pro',hist+[(14,14,1)])
    def test_full_draw_and_overline_live_referee(self):
        black={(x,y) for x in range(15) for y in range(15) if (x+2*y)%4<2}
        white={(x,y) for x in range(15) for y in range(15)}-black
        bs=[(7,7)]+sorted(black-{(7,7)});ws=sorted(white);hist=[]
        for i in range(225):hist.append((*((bs if i%2==0 else ws)[i//2]),1+i%2))
        class Fake:
            def decide(self,ply,*_):return hist[ply-1][:2]
        fake=Fake()
        for v in ('pro','long-pro'):
            result=d.game({'variant':v,'side':1},{'candidate':fake,'rapfi':fake},lambda _:None)
            self.assertEqual((result['winner'],result['plies'],result['outcome']),(0,225,'draw'))
            self.assertEqual(d.independent(v,hist),0)
        # A new sixth stone in the gap does not win under Standard exact five.
        b=[(7,7),(11,7),(8,7),(10,7),(12,7),(9,7)]
        w=[(2,1),(1,3),(2,5),(2,8),(1,10)];seq=[]
        for i,p in enumerate(b):
            seq.append((*p,1))
            if i<len(w):seq.append((*w[i],2))
        self.assertIsNone(d.adjudicate('long-pro',seq));self.assertIsNone(d.independent('long-pro',seq))
if __name__=='__main__':unittest.main()
