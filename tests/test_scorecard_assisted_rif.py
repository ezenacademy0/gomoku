"""In-process read-only checks for the external-assist bucket; only test copies are mutated."""
import copy,gzip,json,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import verify_scorecard as card
import verify_assisted_rif as ext

class Checks(unittest.TestCase):
    def test_unrelated_cwd_readonly_no_spawn_no_network_and_separate(self):
        with tempfile.TemporaryDirectory() as t:
            # An unrelated cwd contains a module using the same project-local name.
            # A legacy cwd-relative import must not load it.
            p=Path(t)/'tools';p.mkdir();(p/'renju_openings.py').write_text("raise RuntimeError('wrong import root')")
            guard="""import os,sys,runpy
def guard(e,a):
    if e in {'os.chdir','os.mkdir','os.remove','os.rename','os.chmod','os.truncate','os.system','os.posix_spawn','os.exec','subprocess.Popen','socket.__new__'} or (e=='open' and a[2]&(os.O_WRONLY|os.O_RDWR|os.O_APPEND|os.O_TRUNC|os.O_CREAT)):
        raise RuntimeError('forbidden side effect '+e)
sys.addaudithook(guard)
script=sys.argv[1];sys.path.insert(0,os.path.dirname(script));sys.argv=[script,'--json'];runpy.run_path(script,run_name='__main__')
"""
            p=subprocess.run([sys.executable,'-I','-B','-c',guard,str(ROOT/'tools/verify_scorecard.py')],cwd=t,capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr);d=json.loads(p.stdout)
        self.assertEqual(len(d['profiles']),10+len(card.DEEP_NATIVE)+len(card.MARGIN_NATIVE));self.assertFalse(d['passed_rules'])
        self.assertEqual(d['profiles'][0]['played'],dict(wins=0,draws=0,losses=8,black=4,white=4))
        self.assertFalse(any('RIF' in r['rule'] for r in d['profiles']))
        self.assertEqual(len(d['excluded_from_rapfi']),3);self.assertIn('RIF championship opening',d['pinned_release_without_full_native_benchmark'])
        a,=d['assisted_opening_diagnostics'];self.assertEqual(a['played'],dict(wins=0,draws=0,losses=2,black=0,white=2))
        self.assertFalse(a['qualifies'] or a['native_opening'])
        self.assertEqual([(g['provisional_candidate_seat'],g['actual_candidate_color'],g['plies']) for g in a['attempts']],[('A','W',25),('B','W',29)])
    def test_modified_receipt_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            src=ROOT/'benchmarks'/ext.FOLDER;d=Path(t)/ext.FOLDER;shutil.copytree(src,d)
            p=d/'receipt.json';p.write_bytes(p.read_bytes()+b' ')
            with self.assertRaisesRegex(ValueError,'changed assisted evidence: receipt'):ext.verify(d)
    def test_semantic_color_and_clock_even_without_byte_seal(self):
        d=ROOT/'benchmarks'/ext.FOLDER;m=json.loads((d/'manifest.json').read_bytes())
        with gzip.open(d/'game-1.jsonl.gz','rt') as f:rows=[json.loads(l) for l in f]
        with ext.replayer(d) as audit:
            slot=m['slots'][0]
            for tag,key,bad in [('handoff','black','A'),('phase-result','ns',501_000_000),('turn-end','ns',501_000_000)]:
                altered=copy.deepcopy(rows);next(x for x in altered if x['t']==tag)[key]=bad
                with self.assertRaises(ValueError):audit.r.audit_complete(altered,slot)
            altered=copy.deepcopy(rows)
            x=next(v for v in altered if v['t']=='turn-begin');x['command']=x['command'].replace('7,7,1','7,7,2')
            with self.assertRaisesRegex(ValueError,'first BOARD'):audit.geometric(altered,slot['candidate_seat'])
if __name__=='__main__':unittest.main()
