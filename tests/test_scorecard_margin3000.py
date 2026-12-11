"""Synthetic in-memory bytes and controller projections only; no engine process."""
import base64,copy,hashlib,json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
import margin_standard_pair_v3 as driver
import verify_margin_standard_diagnostic as v
import verify_scorecard as card
def wire(xy,ns):
    coord=','.join(map(str,xy));a,b=(s.encode() for s in coord.split(','));lo=ns;end=ns+90
    def item(ts,x):return [ts,base64.b64encode(x).decode('ascii')]
    return dict(start_ns=lo,finish_ns=end,terminal='ok',pre={'marker_read_ns':lo+1},post={'marker_read_ns':lo+88},
                coordinate=coord,coordinate_read_ns=lo+77,raw_bytes=len(coord)+1,rx=[item(lo+25,a+b','),item(lo+77,b+b'\n')])
def unit(slot,tag):
    moves=[(m,0) if i%2==0 else (m*2,14) for i,m in enumerate([0,0,1,1,2,2,3,3,4])]
    if tag=='unknown':moves=moves[:2]
    n=slot['n'];g=dict(n=n,candidate_color=n,windows=[],failed_turn_ns=None,unadmitted_ply=None,result=tag,reason=None)
    z=[dict(t='started',scope='s',slot=slot)];competitive=0
    for i,xy in enumerate(moves):
        ply=7+i;c=1+i%2;role='candidate' if c==n else 'rapfi';w=wire(xy,100*i)
        z.append(dict(t='intent',ply=ply,role=role,hard_ms=3000,nominal_ms=2300))
        if tag=='unknown' and i==1:
            w.update(terminal='fault',finish_ns=w['start_ns']+3_000_000_003,post=None,reason='post-fence deadline')
            g.update(unadmitted_ply=ply,failed_turn_ns=3_000_000_003,reason=w['reason'])
        z.append(dict(t='window',ply=ply,role=role,wire=w))
        g['windows'].append(dict(ply=ply,role=role,wall_ns=w['finish_ns']-w['start_ns'],decision=w['coordinate'],terminal=w['terminal']))
        if w['terminal']=='ok':z.append(dict(t='admit',ply=ply,color=c,xy=list(xy)));competitive+=1
    z.append(dict(t='finished',result=tag,reason=g['reason']));g.update(competitive_plies=competitive,winner=None if tag=='unknown' else 1,peak_turn_ns=90)
    return z,g
class ScoreMargin(unittest.TestCase):
    def main(self,tags):
        m=dict(contract=driver.contract(),fixtures=driver.slots('f'*64));e=Path(self.tmp.name)
        games=[]
        for i,tag in enumerate(tags,1):
            z,g=unit(m['fixtures'][i-1],tag);games.append(g);(e/f'game-{i:02}.jsonl').write_text(''.join(json.dumps(q)+'\n' for q in z))
        r=dict(scope='s',profile=v.PROFILE,nominal_ms=2300,hard_ms=3000,qualification=False,hardware_max=False,may_resume=False,open_attempt=None,external_final_receipt_checked=True,
               games=games,unstarted=list(range(len(games)+1,3)),state='QUARANTINED_NO_RETRY' if 'unknown' in tags else 'PAIRED_DIAGNOSTIC_FINISHED',
               wins=tags.count('win'),losses=tags.count('loss'),draws=tags.count('draw'),scored=sum(q!='unknown' for q in tags))
        return e,m,r
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    def shape(self,t):return v.shape(*t,'s','seal',[],card.ledger,card.entry)
    def test_full_pair_independent_rays_pov_dual_clock(self):
        data=self.main(['win','loss']);a=self.shape(data)
        self.assertEqual(a['played'],dict(wins=1,draws=0,losses=1,black=1,white=1))
        self.assertEqual([d['competitive_plies'] for d in a['fixture_details']],[9,9]);self.assertFalse(a['complete_20s_qualifier'])
        self.assertEqual((a['nominal_ms'],a['hard_ms']),(2300,3000))
        data[2]['games'][0]['result']='loss'
        with self.assertRaisesRegex(ValueError,'unsupported score'):self.shape(data)
    def test_post_fence_timeout_after_coordinate_is_not_admitted_and_stop(self):
        data=self.main(['unknown']);a=self.shape(data)
        self.assertEqual([q['result'] for q in a['attempts']],['unscored','unstarted']);self.assertEqual(a['fixture_details'][0]['competitive_plies'],1)
        self.assertEqual(a['fixture_details'][0]['unadmitted_side'],'rapfi');self.assertEqual(a['played']['losses'],0)
        data[2]['games'][0]['failed_turn_ns']-=1
        with self.assertRaisesRegex(ValueError,'aggregates mismatch'):self.shape(data)
    def test_setup_only_no_board_no_clock_no_inferred_opponent_move(self):
        e,m,r=self.main(['unknown']);f=m['fixtures'][0];g=r['games'][0]
        g.update(windows=[],competitive_plies=0,peak_turn_ns=0,failed_turn_ns=None,unadmitted_ply=None,reason='setup reply deadline')
        z=[dict(t='started',scope='s',slot=f),dict(t='setup_step',side='rapfi',step=dict(phase='count3-1',cmd='ABOUT',wire=dict(
           phase='setup',start_ns=100,finish_ns=900,raw_bytes=0,rx=[],terminal='fault',tx=[dict(command='ABOUT',start=101,finish=105)]))),
           dict(t='finished',result='unknown',reason=g['reason'])]
        f=e/'game-01.jsonl';f.write_text(''.join(json.dumps(q)+'\n' for q in z))
        a=self.shape((e,m,r));d=a['fixture_details'][0]
        self.assertEqual(a['attempts'][0]['plies'],0);self.assertTrue(d['setup_only']);self.assertEqual(d['base_plies'],0)
        self.assertIsNone(d['peak_turn_ns']);self.assertIsNone(d['failed_turn_ns']);self.assertIsNone(d['unadmitted_ply'])
        self.assertEqual((d['competitive_intents'],d['competitive_windows']),(0,0))
        self.assertEqual(d['setup_fault'],dict(actor='rapfi',phase='count3-1',command='ABOUT',received_bytes=0,wall_ns=800))
        g['peak_turn_ns']=800
        with self.assertRaisesRegex(ValueError,'aggregates'):self.shape((e,m,r))
        g['peak_turn_ns']=0;z[1]['step']['wire']['raw_bytes']=9;f.write_text(''.join(json.dumps(q)+'\n' for q in z))
        with self.assertRaisesRegex(ValueError,'byte count'):self.shape((e,m,r))
    def test_distinguish_coordinate_first_byte_last_byte_and_deadline(self):
        w=wire((13,2),600);self.assertEqual(v.read_coordinate(w),(13,2))
        for op,val in [('coordinate_read_ns',625),('coordinate','13,3'),('finish_ns',3_000_000_601)]:
            bad=copy.deepcopy(w);bad[op]=val
            with self.assertRaises(ValueError):v.read_coordinate(bad)
        wrong=copy.deepcopy(w);wrong['rx'][-1][1]=base64.b64encode(b'2').decode()
        wrong['raw_bytes']-=1
        with self.assertRaisesRegex(ValueError,'incomplete'):v.read_coordinate(wrong)
    def test_registered_public_or_empty_original_eleven_identical(self):
        got=card.verify(ROOT/'benchmarks')
        self.assertEqual(len(got['profiles']),11+len(card.MARGIN_NATIVE))
        for r in got['profiles'][11:]:self.assertEqual((r['profile'],r['nominal_ms'],r['hard_ms'],r['complete_20s_qualifier']),(v.PROFILE,2300,3000,False))
        g,=got['profiles'][11:]; first,unstarted=g['attempts'];self.assertEqual((first['plies'],first['result'],unstarted['result']),(0,'unscored','unstarted'))
        d=g['fixture_details'][0];self.assertTrue(d['setup_only'])
        self.assertEqual((d['base_plies'],d['competitive_plies'],d['competitive_intents'],d['competitive_windows']),(0,0,0,0))
        self.assertIsNone(d['peak_turn_ns']);self.assertIsNone(d['failed_turn_ns']);self.assertIsNone(d['unadmitted_ply'])
        self.assertEqual(d['setup_fault'],dict(actor='rapfi',phase='count3-1',command='ABOUT',received_bytes=0,wall_ns=29558324128))
        got['profiles']=got['profiles'][:11]
        sha=hashlib.sha256((json.dumps(got,ensure_ascii=False,indent=2)+'\n').encode('utf-8')).hexdigest()
        self.assertEqual(sha,'280fc6d62ff4fcf5a19b7bfeef769bade7eabab001339e56436ef54da2b1a33f')
if __name__=='__main__':unittest.main()
