"""Actual four user entries, separate seat/placement checks, and tampered handoffs. No matches."""
import copy,hashlib,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
import renju_opening as rc
from renju_referee import classify
BUILD=Path(os.environ.get('GOMOKU_OPEN_BUILD',ROOT/'build')).resolve()
PYCLI=[sys.executable,'-B',str(ROOT/'tools/renju_opening.py')]
RULES={'RIF':'rif','Yamaguchi':'yamaguchi','Soosõrv-8':'soosyrv8','Taraguchi-10':'taraguchi10'}
def invoke(*a,inp=None):
    return subprocess.run([*PYCLI,*map(str,a)],input=inp,capture_output=True,text=True,encoding='utf-8',timeout=8)
def record(root):
    p=invoke(root,'--build-dir',BUILD,'--format','json','--b7')
    if p.returncode:raise RuntimeError(p.stderr)
    return json.loads(p.stdout)
def independent(r):
    rule=r['rule'];stone=[];black='A';white='B';offers=[];roles=[]
    for e in r['events']:
        t=e['action'];who=e['seat'];a=e['args'];n=len(stone);roles.append((t,who))
        if rule=='taraguchi10':
            owner=black if n%2==0 else white
            if t=='select':owner=white
            if owner!=who:raise ValueError('wrong Taraguchi participant')
            if t=='swap':black,white=white,black
            elif t=='offer10':offers=a[0]
            elif t=='select':
                if a[0] not in offers:raise ValueError('selected unoffered fifth')
                stone.append(a[0])
            elif t=='place':stone.append(a[0])
        else:
            if t=='triplet':assert who=='A';stone.extend(a[0])
            elif t in ('swap3','swap4'):
                assert who==('B' if t=='swap3' else black)
                if a[0]:black,white=white,black
            elif t=='place4':assert who==white;stone.append(a[0])
            elif t=='propose':assert who==black;offers=a[0]
            elif t=='choose':assert who==white and a[0] in offers;stone.extend(a)
    assert len(stone)==6;g=[[0]*15 for _ in range(15)]
    for i,(x,y) in enumerate(stone):
        assert classify(g,x,y,1+i%2)=='legal';g[y][x]=1+i%2
    expected=[[x,y,1+i%2] for i,(x,y) in enumerate(stone)]
    h=r['handoff'];assert h['stones']==expected and h['colors']=={'Black':black,'White':white}
    assert h['next']=={'ply':7,'color':'Black','seat':black}
    assert h['pbrain']['rule']==4 and h['pbrain']['relative_to']==black
    assert h['pbrain']['board_command']=='BOARD\n'+'\n'.join(','.join(map(str,p)) for p in expected)+'\nDONE'
    assert r['b7']['seat']==black and classify(g,*r['b7']['xy'],1)=='legal'
    return roles
@unittest.skipUnless((BUILD/'opening-actors/actors.json').is_file() and (BUILD/('pbrain-gomoku'+rc.SUFFIX)).is_file(),'make test-renju-openings builds real actors and placement engine')
class CLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.rec={k:record(k) for k in RULES}
    def test_actual_four_named_owners_and_b7(self):
        for k,r in self.rec.items():
            with self.subTest(k):
                self.assertEqual(r['rule'],RULES[k]);assert independent(r);rc.verify(r,BUILD)
                a,b=r['participants'].values();self.assertNotEqual(a['seat'],b['seat'])
                self.assertEqual(a['source_sha256'],b['source_sha256'])
    def test_real_wire_handoff_and_relative_coding(self):
        r=self.rec['RIF'];h=r['handoff']
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'receipt.json';path.write_text(json.dumps(r),encoding='utf-8-sig')
            wire=invoke('verify',path,'--format','wire','--check-local-build',BUILD)
            self.assertEqual(wire.returncode,0,wire.stderr)
            check=subprocess.run([str(BUILD/('pbrain-gomoku'+rc.SUFFIX))],input=wire.stdout,text=True,capture_output=True,timeout=3,check=True)
            self.assertEqual(check.stdout.splitlines()[0],'OK');self.assertRegex(check.stdout.splitlines()[2],r'^\d+,\d+$')
            self.assertEqual(rc.wire(h['stones'],2).splitlines()[1].split(',')[-1],'2')
    def test_corrupt_impossible_or_wrong_owner(self):
        def reject(tag,op):
            r=copy.deepcopy(self.rec[tag]);op(r)
            with self.assertRaises((ValueError,TypeError,KeyError)):rc.verify(r,BUILD)
        reject('RIF',lambda r:r['events'][0].update(seat='B'))
        reject('RIF',lambda r:r['events'].pop())
        reject('RIF',lambda r:r['events'][-1]['args'].__setitem__(0,[0,0]))
        reject('RIF',lambda r:r['handoff']['stones'][0].__setitem__(2,True))
        reject('RIF',lambda r:r['handoff']['pbrain'].update(board_command='BOARD\nDONE'))
        reject('RIF',lambda r:r['handoff']['colors'].update(Black='B'))
        reject('RIF',lambda r:r['participants']['A'].update(policy='opponent'))
        reject('Yamaguchi',lambda r:r['events'][0]['args'].__setitem__(1,0))
        reject('Soosõrv-8',lambda r:r['events'].pop(3))
        reject('Taraguchi-10',lambda r:r['events'][0].update(args=[[3,3]]))
        reject('Taraguchi-10',lambda r:r['b7'].update(xy=[7,7]))
        reject('Taraguchi-10',lambda r:r['b7'].update(seat='B'))
        reject('RIF',lambda r:r['events'][1].update(ns=500000001))
        reject('RIF',lambda r:[v.update(binary_sha256='0'*64) for v in r['participants'].values()])
        reject('RIF',lambda r:r['b7'].update(engine_sha256='0'*64))
    def test_legitimate_swap_assigns_other_black_seat(self):
        # Synthetic rule replay only, never fed to a candidate as its default.
        e=copy.deepcopy(self.rec['RIF']['events']);e[1]['args']=[True]
        for v in e[2:]:v['seat']={'A':'B','B':'A'}[v['seat']]
        h=rc.replay('rif',e);self.assertEqual(h['colors'],{'Black':'B','White':'A'});self.assertEqual(h['next']['seat'],'B');self.assertEqual(h['pbrain']['relative_to'],'B')
    def test_cli_rejects_without_emitting_board(self):
        r=copy.deepcopy(self.rec['RIF']);r['events'].clear()
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'bad.json';p.write_text(json.dumps(r),encoding='utf-8')
            out=invoke('verify',p,'--format','wire');self.assertNotEqual(out.returncode,0);self.assertEqual(out.stdout,'')
    def test_utf8_output_new_file_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'opening.json'
            q=invoke('Taraguchi-10','--format','json','--out',p);self.assertEqual(q.returncode,0,q.stderr);self.assertEqual(q.stdout,'')
            before=p.read_bytes();self.assertEqual(invoke('verify',p).returncode,0)
            q=invoke('Taraguchi-10','--format','json','--out',p);self.assertNotEqual(q.returncode,0);self.assertEqual(p.read_bytes(),before)
    def test_text_identity_crlf_but_no_binary_normalization(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'test.cpp';p.write_bytes(b'line\r\n');self.assertEqual(rc.source_digest(p),hashlib.sha256(b'line\n').hexdigest());self.assertNotEqual(rc.source_digest(p),rc.digest(p))
if __name__=='__main__':unittest.main()
