"""Asynchronous fixture: deliberately loses busy tokens; never uses Rapfi."""
import pathlib,sys,tempfile,time,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
from match import Brain
from rapfi_wire_sync import Wire,WireError
PROGRAM='''import sys,time
mode=sys.argv[1];busy=0;count=0;acked=False
def echo(v):print(v,flush=True)
for line in sys.stdin:
    line=line.strip()
    if line=='END':break
    if mode=='never' or time.monotonic()<busy:continue
    if line=='ABOUT':
        if not acked:time.sleep(.016);acked=True
        echo('name="Rapfi",version="FAKE"')
    elif line=='YXSHOWHASHUSAGE':echo('MESSAGE Transposition table full: 0.0%')
    elif line.startswith('INFO '):continue
    elif line.startswith('TURN '):
        count+=1;echo(f'{count},1')
        if mode=='stale':echo('13,13')
        busy=time.monotonic()+.014;acked=False
    else:echo('ERROR unexpected fake input')
'''
class TestWire(unittest.TestCase):
    def runwire(self,mode,fn):
        with tempfile.TemporaryDirectory() as p:
            s=pathlib.Path(p)/'fake.py';s.write_text(PROGRAM);b=Brain([sys.executable,'-u',str(s),mode],p)
            try:fn(b)
            finally:b.close()
    def test_drops_and_duplicate_readiness(self):
        def check(b):
            log=[];w=Wire(b,log.append)
            for i in range(4):
                m,r=w.transaction(f'TURN {i},4');self.assertEqual(m,(i+1,1));self.assertLessEqual(r['total_ns'],500000000)
            self.assertTrue(any(z.get('seen',0)>1 for z in log))
            self.assertTrue(any(z.get('sent',0)>z.get('seen',0) for z in log if z['kind']=='ready'))
        self.runwire('drop',check)
    def test_no_ack_no_decision_and_no_reissue(self):
        def check(b):
            log=[];w=Wire(b,log.append)
            with self.assertRaises(WireError):w.transaction('TURN 3,4',wall_ms=40,reserve_ms=5)
            self.assertFalse(log[-1]['issued'])
            with self.assertRaises(WireError):w.transaction('TURN 3,4')
        self.runwire('never',check)
    def test_extra_coordinate_aborts(self):
        def check(b):
            log=[];w=Wire(b,log.append)
            with self.assertRaises(WireError):w.transaction('TURN 3,4')
            self.assertTrue(log[-1]['issued'])
            with self.assertRaises(WireError):w.transaction('TURN 3,4')
        self.runwire('stale',check)
if __name__=='__main__':unittest.main()
