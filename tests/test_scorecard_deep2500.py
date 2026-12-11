"""Artificial in-memory reports and temporary journals only; launch neither player."""
import copy,hashlib,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
import deep_standard_match_v2 as driver
import verify_scorecard as s
import verify_deep_standard_diagnostic as v
def save(p,x):p.write_text(json.dumps(x)+'\n')
def synth(e,n,tag,sid,m):
    slot=m['fixtures'][n-1];pts=[[x,0] if k%2==0 else [2*x,13] for k,x in enumerate([0,0,1,1,2,2,3,3,4])]
    if tag=='technical_or_unknown':pts=pts[:2]
    rec=[dict(t='start',scope=sid,slot=slot),dict(t='s_cmd',cmd='BOARD\n7,7,1\nDONE'),dict(t='s_rx',v={'raw':'6,7'})]
    for i,xy in enumerate(pts):rec.append(dict(t='admit',ply=5+i,color=1+i%2,xy=xy,ns=25_000_000+i))
    reason='fake timeout' if tag=='technical_or_unknown' else None
    rec.append(dict(t='end',result=tag,reason=reason))
    (e/f'game-{n:02}.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in rec))
    g=v.reboard(rec,n);g.pop('terminal');return dict(n=n,candidate_color=n,result=tag,reason=reason,unadmitted_ply=None,**g)
class Checks(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.p=Path(t.name);self.e=self.p/v.FOLDER/'evidence';self.e.mkdir(parents=True)
        self.m=dict(contract=driver.contract(driver.D),nonce='a'*64,fixtures=driver.fixtures(driver.D,'a'*64))
        (self.e.parent/'streams').mkdir()
        (self.e/'pre.jsonl').write_text('')
        save(self.e/'manifest.json',self.m);save(self.e/'pre.receipt.json',{});save(self.e/'series.receipt.json',{})
        self.sid=v.sha(self.e/'manifest.json');self.reg=dict(scope=self.sid,pre=v.sha(self.e/'pre.receipt.json'),phase='series',seal=v.sha(self.e/'series.receipt.json'),driver=self.m['contract']['match_logic'])
    def report(self,tags,pre=False):
        base=dict(scope=self.sid,profile=v.PROFILE,nominal_ms=2500,formal_observation=False,local_hardware_max_verified=False,may_resume=False)
        if pre:return dict(**base,state='QUARANTINED_NO_RETRY')
        gs=[synth(self.e,i,t,self.sid,self.m) for i,t in enumerate(tags,1)]
        wc=tags.count('win');dc=tags.count('draw');lc=tags.count('loss')
        return dict(**base,externally_sealed=True,open_attempt=None,local_20s_target_observed=False,state='QUARANTINED_NO_RETRY' if 'technical_or_unknown' in tags else 'DIAGNOSTIC_FINISHED',games=gs,unstarted=list(range(len(gs)+1,3)),wins=wc,draws=dc,losses=lc,scored=wc+dc+lc)
    def run_hook(self,data):
        with patch.object(driver,'audit',return_value=data):return v.verify(self.p,v.FOLDER,self.reg,s.ledger,s.entry)
    def test_completed_color_reversal_separate_not_formal(self):
        o=self.run_hook(self.report(['win','loss']));self.assertEqual(o['played'],dict(wins=1,draws=0,losses=1,black=1,white=1))
        self.assertFalse(o['complete_20s_qualifier']);self.assertEqual(o['candidate_sha256'],v.CANDIDATE)
        self.assertEqual(len(o['attempts']),2);self.assertEqual([p['competitive_plies'] for p in o['fixture_details']],[9,9])
    def test_first_stop_unscored_second_unstarted(self):
        o=self.run_hook(self.report(['technical_or_unknown']));self.assertEqual(o['played'],dict.fromkeys(('wins','draws','losses','black','white'),0))
        self.assertEqual([x['result'] for x in o['attempts']],['unscored','unstarted'])
        self.assertEqual([x['competitive_plies'] for x in o['fixture_details']],[2,0])
    def test_raw_streams_anchored_and_disconnected_from_game_moves(self):
        d=self.report(['technical_or_unknown']);p=self.e/'game-01.jsonl'
        raw=self.e.parent/'streams';out=raw/'game-01-rapfi.stdout';out.write_bytes(b'8,6\n')
        err=raw/'game-01-rapfi.stderr';err.write_bytes(b'')
        rows=list(map(json.loads,p.read_bytes().splitlines()));rows.insert(-1,dict(t='closed',side='rapfi',stdout=v.sha(out),stderr=v.sha(err)))
        p.write_text(''.join(json.dumps(row)+'\n' for row in rows))
        o=self.run_hook(d);self.assertEqual(o['attempts'][0]['plies'],6);self.assertEqual(o['played']['wins'],0)
        out.write_bytes(b'8,7\n')
        with self.assertRaisesRegex(ValueError,'changed deep diagnostic'):self.run_hook(d)
        out.unlink()
        with self.assertRaisesRegex(ValueError,'inventory mismatch'):self.run_hook(d)
    def test_sealed_setup_failure_or_no_receipt_is_never_game(self):
        self.reg.update(phase='preflight-stop',seal=self.reg['pre']);(self.e/'series.receipt.json').unlink()
        o=self.run_hook(self.report([],pre=True));self.assertEqual([g['result'] for g in o['attempts']],['unstarted','unstarted'])
        (self.e/'pre.receipt.json').unlink()
        with self.assertRaises(ValueError):self.run_hook(self.report([],pre=True))
    def test_color_clock_claim_and_anchors(self):
        x=self.report(['win','loss']);bad=copy.deepcopy(x);bad['games'][0]['candidate_color']=2
        with self.assertRaisesRegex(ValueError,'slot'):self.run_hook(bad)
        bad=copy.deepcopy(x);bad['games'][0]['result']='loss'
        with self.assertRaisesRegex(ValueError,'fixture/report'):self.run_hook(bad)
        q=self.e/'game-01.jsonl';z=[json.loads(l) for l in q.read_text().splitlines()]
        next(v for v in z if v['t']=='admit')['ns']=2_500_000_001;q.write_text(''.join(json.dumps(l)+'\n' for l in z))
        with self.assertRaisesRegex(ValueError,'overtime'):self.run_hook(x)
        save(self.e/'series.receipt.json',{'tamper':True})
        with self.assertRaisesRegex(ValueError,'changed deep'):self.run_hook(x)
if __name__=='__main__':unittest.main()
