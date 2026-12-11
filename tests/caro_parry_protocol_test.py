"""Gomocup BOARD uses relative own/opponent fields; run two binaries for a descriptive A/B."""
import argparse,hashlib,json,pathlib,os,subprocess,unittest

def transformed(p,i):
    x,y=p
    if i&1:x=14-x
    if i&2:x,y=y,x
    if i&4:y=14-y
    return x,y
OPP={(3,7),(4,7),(6,7),(7,7),(8,8),(8,9),(8,11),(8,12)}
DEF={(2,7),(8,13),(0,0),(2,13),(13,1),(0,10),(14,14)}
def evaluate(exe):
    cases=[]; coordinates=lambda stones,field:[f'{x},{y},{field}' for x,y in sorted(stones)]
    with subprocess.Popen([exe],text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        def request(msg):
            proc.stdin.write(msg+'\n');proc.stdin.flush();return proc.stdout.readline().strip()
        assert request('START 15')=='OK';assert request('INFO rule 9\nINFO timeout_turn 150\nBEGIN')=='7,7'
        for c in (1,2):
            for rot in range(8):
                own={transformed(m,rot) for m in DEF|({(14,3)} if c==1 else set())}
                other={transformed(m,rot) for m in OPP}
                reply=request('\n'.join(['BOARD']+coordinates(own,1)+coordinates(other,2)+['DONE']))
                selected=tuple(map(int,reply.split(',')));safe=transformed((8,7),rot)
                cases.append(dict(side=c,transform=rot,chosen=selected,unique_immediate_parry=safe,saved=selected==safe))
        proc.stdin.write('END\n');proc.stdin.flush()
    return dict(sha256=hashlib.sha256(pathlib.Path(exe).read_bytes()).hexdigest(),cases=cases)
class CaroParryProtocol(unittest.TestCase):
    def test_all_shared_caps(self):
        e=os.environ.get('GOMOKU_ENGINE',str(pathlib.Path(__file__).resolve().parents[1]/'build'/'pbrain-gomoku'))
        self.assertTrue(all(v['saved'] for v in evaluate(e)['cases']))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('binaries',nargs='+')
    print(json.dumps([evaluate(e) for e in p.parse_args().binaries],indent=2))
