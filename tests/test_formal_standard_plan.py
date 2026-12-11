"""Pure synthetic options and already-admitted outcome tokens only. No real or fake process starts."""
import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import formal_standard_plan as p

class Contract(unittest.TestCase):
 def setUp(self):
    self.n='a'*64;self.fs=p.fixtures(self.n)
 def valid(self):
    return dict(candidate_sha256=p.CANDIDATE,candidate_profile_before_warmup='SEARCH_PROFILE v1 deep_search=1 ceiling=16 thread_num=4 team_limit=3',
        candidate_profile_after_reset='SEARCH_PROFILE v1 deep_search=1 ceiling=16 thread_num=4 team_limit=3',opponent=copy.deepcopy(p.STABLE),rule='standard',turn_ms=20000,nominal_ms=20000,board=15,
        fixtures=self.fs,nonce=self.n,imported_records=0,attempts=[],shared_cpu_mask_candidate=[2,3,4,5],
        shared_cpu_mask_opponent=[2,3,4,5],cpu_budget=4,quota_disposition='operator_guarantee',
        memory_disposition='verified_envelope',tt_budget_bytes=64<<20,per_side_envelope_bytes=1<<30,
        commands=p.info_commands(4,64<<20),disabled_external_db=True,no_private_book=True,ponder_off_verified=True,
        no_added_node_depth_match_limit=True,readback_verified=True,effective_depth_cap=16,effective_worker_budget=3,
        rapfi_threads_configured=4,nnue_positive=True,no_retry_or_override=True,immutable_run_identity_verified=True)
 def feed(self,results):
    return [{**self.fs[i],'result':r} for i,r in enumerate(results)]
 def test_symmetric_fresh_fixture_ids_and_pure_contract(self):
    self.assertTrue(p.readiness(self.valid()).startswith('PROFILE_ADMISSIBLE_ONLY'))
    for i in range(0,10,2):
        self.assertEqual([s['color'] for s in self.fs[i:i+2]],[1,2]);self.assertEqual(self.fs[i]['opening'],self.fs[i+1]['opening'])
    self.assertFalse({r['fixture_id'] for r in self.fs}&{r['fixture_id'] for r in p.fixtures('b'*64)})
    self.assertFalse(p.report()['may_start'])
 def test_10_not_9_and_second_nonwin_mathematically_terminal(self):
    self.assertEqual(p.disposition(self.fs,self.feed(['win']*9))['next_permitted'],10)
    self.assertEqual(p.disposition(self.fs,self.feed(['win']*9+['draw']))['disposition'],'QUALIFIED')
    for a,b in [('draw','loss'),('draw','draw'),('loss','loss')]:
        out=p.disposition(self.fs,self.feed([a,b]))
        self.assertEqual((out['disposition'],out['next_permitted'],out['ceiling_if_remaining_won']),('TARGET_IMPOSSIBLE',None,8))
        with self.assertRaises(ValueError):p.disposition(self.fs,self.feed([a,b,'win']))
 def test_unscored_clock_or_host_problem_is_not_forfeit(self):
    out=p.disposition(self.fs,self.feed(['technical_or_unknown']))
    self.assertEqual((out['disposition'],out['scored'],out['next_permitted']),('QUARANTINED',0,None))
    with self.assertRaises(ValueError):p.disposition(self.fs,self.feed(['technical_or_unknown','win']))
 def test_foreign_duplicate_color_and_old_scores(self):
    rec=self.feed(['win','win'])
    for vals in ([rec[0]]*2,[{**rec[0],'color':2}],[{**rec[0],'fixture_id':'bad'}]):
        with self.assertRaises(ValueError):p.disposition(self.fs,vals)
    for k,v in [('attempts',[{}]),('imported_records',8)]:
        x=self.valid();x[k]=v
        with self.assertRaises(ValueError):p.readiness(x)
 def test_development_not_stable_nominal_not_hard(self):
    for key,val in [('opponent',p.DEV),('nominal_ms',500),('turn_ms',500),('readback_verified',False),
                    ('effective_depth_cap',10),('effective_worker_budget',4),('rapfi_threads_configured',3),
                    ('nnue_positive',False),('quota_disposition','unknown'),('memory_disposition','unknown'),
                    ('shared_cpu_mask_candidate',[0,2,4,5]),('no_retry_or_override',False)]:
        x=self.valid();x[key]=val
        with self.subTest(key=key),self.assertRaises(ValueError):p.readiness(x)
 def test_positive_candidate_readback_before_and_after_reset(self):
    for field in ('candidate_profile_before_warmup','candidate_profile_after_reset'):
        for line in ('UNKNOWN','OK','SEARCH_PROFILE v1 deep_search=1 ceiling=10 thread_num=4 team_limit=3',
                     'SEARCH_PROFILE v1 deep_search=1 ceiling=16 thread_num=4 team_limit=3 stale'):
            x=self.valid();x[field]=line
            with self.assertRaisesRegex(ValueError,'readback'):p.readiness(x)
    x=self.valid();x['candidate_sha256']='0'*64
    with self.assertRaisesRegex(ValueError,'candidate image'):p.readiness(x)
 def test_missing_explicit_candidates_and_changed_rapfi_memory(self):
    for key in ('candidate','opponent'):
        x=self.valid();x['commands'][key].pop()
        with self.assertRaises(ValueError):p.readiness(x)
if __name__=='__main__':unittest.main()
