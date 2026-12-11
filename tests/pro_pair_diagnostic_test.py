"""Fake actors only, outside timed CPU3. No engine or opponent downloads."""
import copy,json,os,pathlib,sys,tempfile,unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
import pro_pair_diagnostic as d
FAKE='''#!/usr/bin/env python3
import sys
mode='';coords=[(7,7),(0,0),(11,7),(0,2),(8,7),(2,0),(9,7),(2,2),(10,7)]
def send(v):print(v,flush=True)
for l in sys.stdin:
    l=l.strip()
    if l=='START 15':
        send('MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4');send('OK')
    elif l.startswith('INFO opening '):mode=l.split()[-1]
    elif l=='YXOPENINGINFO':send('OPENING '+mode.upper())
    elif l=='RESTART':send('OK')
    elif l=='ABOUT':send('name="Rapfi"')
    elif l=='END':break
    elif l=='BEGIN':send('7,7')
    elif l in ('BOARD','YXBLOCK'):
        rows=[]
        for r in sys.stdin:
            if r.strip()=='DONE':break
            rows.append(r.strip())
        if l=='BOARD':
            if len(rows)==8 and '1,1,2' in rows:send('6,7')
            else:send('%s,%s'%coords[len(rows)])
'''
class Diagnostics(unittest.TestCase):
    def test_fake_pairs_and_reject_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp);a=p/'fake-a';b=p/'fake-b';a.write_text(FAKE);b.write_text(FAKE+'\n#fake-b\n')
            a.chmod(0o700);b.chmod(0o700);e=p/'fake-evidence';sc=d.stage(e);m=d.checked(e,sc)
            m.update(candidate=d.sha(a),rapfi=d.sha(b)) # synthetic scope; real auditor requires real hashes.
            with patch.object(d.pm,'verify_bundle',return_value=d.pm.PIN),patch.object(os,'sched_getaffinity',return_value={3}):
                for i,slot in enumerate(m['fixtures']):
                    q=d.gamefile(e,i)
                    with q.open('x') as f:d.capture(f,slot,sc,a,b)
                    r=d.audit_game(q,m,i,sc);self.assertEqual((r['status'],r['plies'],r['terminal_color']),('complete',9,1))
                    self.assertEqual(r['outcome'],'candidate_win' if i%2==0 else 'candidate_loss')
                original=q.read_bytes()
                records=[json.loads(x) for x in original.splitlines()]
                for mut in ('wrong-clock','wrong-B3','lost-mask','duplicated-terminal','wrong-salt'):
                    raw=copy.deepcopy(records)
                    if mut=='wrong-clock':next(x for x in raw if x.get('type')=='move')['ns']+=1
                    if mut=='wrong-B3':next(x for x in raw if x.get('type')=='move' and x['ply']==3)['xy']=[7,6]
                    if mut=='lost-mask':raw=[x for x in raw if x.get('type')!='mask_restored']
                    if mut=='duplicated-terminal':raw.insert(-1,next(x for x in raw if x.get('type')=='result'))
                    if mut=='wrong-salt':raw[0]['id']='0'*64
                    q.write_text(''.join(d.pack(x)+'\n' for x in raw))
                    with self.assertRaises((ValueError,TypeError)):d.audit_game(q,m,i,sc)
                q.write_bytes(original[:original.rfind(b'\n',0,-1)+1])
                self.assertEqual(d.audit_game(q,m,i,sc)['status'],'unsealed')
                with self.assertRaises(FileExistsError):d.stage(e)
if __name__=='__main__':unittest.main()
