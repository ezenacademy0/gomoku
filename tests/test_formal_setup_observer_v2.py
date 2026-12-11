"""In-memory fake observations only: no PIDs, engine or process launcher."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import formal_setup_observer_v2 as v

def row(n):
    return {'type':'idle_os_observation_v2','phase':'options_fenced','access_errors':{},
            'enumerated_before':n,'enumerated_after':n,'status_threads':n,'process_affinity':[4,5,6],
            'soft_hard_as':[1024,1024],'same_visible_task_ids':True,
            'task_summaries':[{'cpu_mask':[4,5,6],'linux_state':'S','count':n}]}

class Test(unittest.TestCase):
    def run_fake(self,r):
        z=[];out=v.observe(z.append,None,'options_fenced',[4,5,6],1024,4,collector=lambda child,phase:r)
        self.assertIs(z[0],r);self.assertEqual(len(z),2);self.assertFalse(out['accepted_for_competition'])
        return out
    def test_actualCountBeforeRejection(self):
        a=self.run_fake(row(5));self.assertEqual((a['observed_visible_count'],a['historical_topology_prediction'],a['os_limits']),(5,'mismatch','match'))
    def test_matchingNeverGrantsGames(self):
        a=self.run_fake(row(4));self.assertEqual(a['historical_topology_prediction'],'match');self.assertIsNone(a['search_workers_used'])
    def test_changedOrInaccessible(self):
        for change in [{'status_threads':3},{'enumerated_after':6},{'same_visible_task_ids':False},{'access_errors':{'task_state_0':'denied'}}]:
            a=self.run_fake({**row(4),**change});self.assertEqual(a['task_observation'],'unverified');self.assertIsNone(a['observed_visible_count'])
    def test_badResourceCannotPass(self):
        for change in [{'process_affinity':[4]},{'soft_hard_as':[512,1024]},{'task_summaries':[{'cpu_mask':[5],'linux_state':'S','count':4}]}]:
            a=self.run_fake({**row(4),**change});self.assertEqual(a['os_limits'],'mismatch')
    def test_persistFailsNoVerdict(self):
        calls=[]
        def reject(x):calls.append(x);raise OSError('test')
        with self.assertRaises(OSError):v.observe(reject,None,'options_fenced',[4,5,6],1024,4,collector=lambda c,p:row(4))
        self.assertEqual(len(calls),1)
    def test_absentSubjectFailClosed(self):
        self.assertEqual(self.run_fake(v.sample_child(None,'options_fenced'))['os_limits'],'unverified')
    def test_protocolObservationSanitized(self):
        z=[];v.remember_reply(z.append,'started_fenced',v.EXPECTED_ABOUT)
        v.remember_reply(z.append,'started_fenced','private path or unexpected content')
        self.assertEqual(z[0]['evidence'],{'raw':v.EXPECTED_ABOUT});self.assertEqual(set(z[1]['evidence']),{'sha256'})
if __name__=='__main__':unittest.main()
