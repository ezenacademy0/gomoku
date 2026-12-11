"""Read-only scorecard checks. Only temporary COPIES of public evidence are modified."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import verify_scorecard as s


class Scorecard(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.b=Path(self.tmp.name)/'benchmarks'
        shutil.copytree(ROOT/'benchmarks',self.b)

    def test_offline_readonly_exact_ledger(self):
        # The hook disallows not just the engines: ANY process, socket, or file write
        # from the real public entry point is a test failure, not a mocked game.
        guard="""import os,runpy,sys
def guard(event,args):
    if event in ('subprocess.Popen','os.system','os.exec','os.posix_spawn','socket.__new__','os.mkdir','os.rename','os.remove','os.chmod','os.truncate') or (event=='open' and args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)):
        raise AssertionError('unexpected side effect: '+event)
sys.addaudithook(guard)
sys.path.insert(0,'tools')
sys.argv=['tools/verify_scorecard.py','--json']
runpy.run_path(sys.argv[0],run_name='__main__')
"""
        p=subprocess.run([sys.executable,'-B','-c',guard],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(p.returncode,0,p.stderr);d=json.loads(p.stdout)
        self.assertEqual(d['passed_rules'],[]);self.assertEqual(len(d['profiles']),10+len(s.DEEP_NATIVE)+len(s.MARGIN_NATIVE))
        self.assertEqual([(r['rule'],r['played']['losses']) for r in d['profiles'][:10]],
            [('standard',8),('standard',2),('freestyle',2),('freestyle',2),('swap2',2),
             ('ordinary-renju-placement',2),('pro',0),('long-pro',0),('pro',2),('long-pro',2)])
        self.assertEqual([(g['fixture'],g['plies']) for g in d['profiles'][1]['attempts'] if g['result']=='unscored'],[(1,31),(3,11)])
        self.assertEqual(d['profiles'][4]['played']['white'],2)
        self.assertEqual([r['scope_sha256'] for r in d['profiles'][10:10+len(s.DEEP_NATIVE)]],
                         [reg['scope'] for reg in s.DEEP_NATIVE.values()])
        self.assertTrue(all(r['rule']=='standard' and r['nominal_ms']==r['hard_ms']==2500
                            and r['candidate_sha256']==s.deep_diagnostic.CANDIDATE for r in d['profiles'][10:10+len(s.DEEP_NATIVE)]))
        self.assertFalse(any(r['complete_20s_qualifier'] for r in d['profiles']))
        self.assertTrue(all(p.startswith('benchmarks/') for r in d['profiles'] for p in r['sources']))

    def test_tamper_sealed_receipt(self):
        p=self.b/'ordinary-renju-29a5e9a2-500ms/receipt.json'
        p.write_bytes(p.read_bytes()+b' ')
        with self.assertRaisesRegex(ValueError,'changed evidence: receipt'):s.verify(self.b)

    def test_bound_journal_tamper(self):
        p=self.b/'pro-longpro-811c02dc-v2-500ms/game-02.jsonl'
        p.write_bytes(p.read_bytes()+b' ')
        with self.assertRaises((ValueError,RuntimeError)):s.verify(self.b)

    def test_mismatched_rule_semantic_even_if_file_reanchored(self):
        n='standard-20s-interrupted.jsonl';p=self.b/n
        rec=s.rows(p);rec[0]['rule']='freestyle'
        p.write_text(''.join(json.dumps(v)+'\n' for v in rec))
        with patch.dict(s.FILES,{n:hashlib.sha256(p.read_bytes()).hexdigest()}):
            with self.assertRaisesRegex(ValueError,'recorded rule'):s.verify(self.b)

    def test_changed_claims_not_trusted_even_if_file_reanchored(self):
        n='swap2-diagnostic.json';p=self.b/n;d=s.obj(p)
        d['record']['candidate'].update(wins=2,losses=0);p.write_text(json.dumps(d))
        with patch.dict(s.FILES,{n:hashlib.sha256(p.read_bytes()).hexdigest()}):
            with self.assertRaisesRegex(ValueError,'score claim'):s.verify(self.b)

    def test_missing_or_duplicate_dataset(self):
        p=self.b/'freestyle-smoke-500ms.jsonl'
        q=self.b/'another-freestyle-series.jsonl';shutil.copyfile(p,q)
        with self.assertRaisesRegex(ValueError,'inventory changed'):s.verify(self.b)
        q.unlink();p.unlink()
        with self.assertRaisesRegex(ValueError,'inventory changed'):s.verify(self.b)
        r={'sources':['benchmarks/series.jsonl'],'attempts':[{'fixture':1}]}
        with self.assertRaisesRegex(ValueError,'duplicate dataset'):s.unique([r,r])


if __name__=='__main__':unittest.main()
