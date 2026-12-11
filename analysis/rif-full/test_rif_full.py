"""Fake OS subprocesses only; no stock/candidate launches or saved openings."""
import copy,json,os,sys,tempfile,unittest
from pathlib import Path
import rif_full as f
r=f.r
stock='name="Rapfi", version="0.43.01 (fake transcript)"'
class FakeModel:
    def __init__(self,static):self.blocks=[];self.static=static;self.n=0
    def ask(self,cmds,k,end):
        lines=[];ans=stock if k=='about' else 'OK'
        if r.WARM in cmds:
            ans='6,7';lines=sorted(r.EXPECTED)
        elif 'TRACESEARCH' in cmds:
            v=self.static;lines=[f'MESSAGE Static Eval[Black]: {v} (WDL 50.00, SF 200.00)',f'MESSAGE Evaluator Eval[Black]: {v} WR: 0.5 LR: 0.4 DR: 0.1']
        elif k=='xy':
            b=next(x for x in cmds if x.startswith(('YXBOARD\n','BOARD\n')))
            h=[tuple(map(int,line.split(',')[:2])) for line in b.splitlines()[1:-1]]
            mask=next((x for x in cmds if x.startswith('YXBLOCK\n')),None)
            if mask:
                banned={tuple(map(int,line.split(','))) for line in mask.splitlines()[1:-1]}
                roots=[(x,y) for y in range(15) for x in range(15) if (x,y) not in banned]
            elif 'YXNBEST 2' in cmds:roots=[(0,0),(1,3)]
            else:roots=[next(p for p in [(1,13),(4,12),(0,9)] if p not in h)]
            lines=['MESSAGE Transposition table cleared.'];ans='%d,%d'%roots[0]
            for i,p in enumerate(roots):
                q=next(q for q in [(3,12),(5,12),(2,11)] if q not in [*h,p]);n=len(roots)
                lines+=['INFO PV '+str(i),'INFO NUMPV '+str(n),'INFO DEPTH 3','INFO SELDEPTH 3','INFO NODES 5','INFO TOTALNODES 10','INFO TOTALTIME 2','INFO SPEED 2000','INFO EVAL '+str(15-8*i),'INFO WINRATE 0.50','INFO BESTLINE %d,%d %d,%d'%(*p,*q),'INFO PV DONE']
            lines+=['MESSAGE Depth 3-3 | Eval 1 | Time 2ms | fake']
        self.blocks.append(dict(cmd=cmds,expect=k,answer=ans,lines=lines))
        return lines,ans
def candidate(s):
    stage=s.stage;h=tuple(r.c.cell((x,y)) for x,y,k in s.board)
    b=f.norm(r.oracle.expected(stage,h,tuple(map(r.c.cell,s.proposals))))
    if stage=='triplet':
        q=min(b,key=lambda r:(abs(r[1]),r[0]))[0];a=[112,*divmod(q,225)]
    elif stage=='swap3':a=[int(min(q[1] for q in b)>0)]
    elif stage=='place4':a=[min(b,key=lambda r:(r[1],r[0]))[0]]
    elif stage=='propose':a=[q[0] for q in sorted(b,key=lambda r:(-r[1],r[0]))[:2]]
    else:q=min(b,key=lambda r:(r[1],r[0]));a=[q[0],q[2]]
    count={'triplet':(314808,274560),'swap3':(12108,10560),'place4':(12108,10560),'propose':(1981,1760),'choose':(440,440)}[stage]
    return dict(action=a,branches=b,static_evals=count[0],sixth_leaves=count[1])
def peers(d,seat,static,fail):
    s=r.Opening('rif');io=FakeModel(static);r.generic_setup(io,None);responses={}
    while s.stage!='complete':
        if s.actor==seat:
            req=r.c.profile_input(s);a=candidate(s);responses[req]=a;r.c.dispatch(s,s.actor,a)
        else:v=r.external(s,io,None);r.apply(s,s.actor,v)
    paths={}
    for name in ('opening','candidate','rapfi'):
        pp=d/name;pp.mkdir();p=pp/name;p.write_text('#!'+sys.executable+'\n'+Path(__file__).with_name('fake_peer.py').read_text());p.chmod(0o700)
        (pp/'fake.json').write_text(json.dumps(dict(blocks=io.blocks,candidate=responses,fail=fail)));paths[name]=p
    return paths
class Checks(unittest.TestCase):
    def setUp(self):self.before=os.sched_getaffinity(0);os.sched_setaffinity(0,{2})
    def tearDown(self):os.sched_setaffinity(0,self.before)
    def fixture(self,seat,score,fail=''):
        with tempfile.TemporaryDirectory() as d:
            paths=peers(Path(d),seat,score,fail);slot=dict(i=1,candidate_seat=seat,id='synthetic');rows=[]
            if fail:
                with self.assertRaises(ValueError):f.run_game(slot,paths,rows.append,2)
                self.assertFalse(any(z['t']=='admitted' for z in rows));return
            v=f.run_game(slot,paths,rows.append,2);rows=f.norm(rows);self.assertEqual(f.audit_complete(rows,slot,2),v)
            self.assertEqual(v['winner'],1);return rows,slot,v
    def test_real_pipes_swapped_and_unswapped(self):
        a=self.fixture('A',55);b=self.fixture('A',-55);c=self.fixture('B',55)
        self.assertEqual({a[2]['candidate_color'],b[2]['candidate_color']},{1,2})
        self.assertEqual(a[2]['plies'],15)
        z,s,v=a
        for t,key,replacement in [('handoff','black','X'),('turn-begin','command','BEGIN'),('admitted','result','draw'),('phase-result','ns',501_000_000),('spawn','affinity',[3]),('exit','rc',1)]:
            bad=copy.deepcopy(z);next(x for x in bad if x['t']==t)[key]=replacement
            with self.assertRaises(ValueError):f.audit_complete(bad,s,2)
    def test_timeout_and_occupied_do_not_score(self):
        self.fixture('A',55,'late');self.fixture('B',-55,'occupied')
    def test_other_renju_terminals(self):
        for color,n,expected,winning_ray in [(1,6,('overline',2),False),(2,6,('win',2),True)]:
            g=[[0]*15 for _ in range(15)];h=[]
            for x in (1,2,3,5,6):g[7][x]=color;h.append((x,7,color))
            self.assertEqual(f.place(g,4,7,color),expected);self.assertEqual(f.winray(h+[(4,7,color)],4,7,color),winning_ray)
        g=[[0]*15 for _ in range(15)]
        for x,y in [(5,7),(6,7),(8,7),(7,5),(7,6),(7,8)]:g[y][x]=1
        self.assertEqual(f.place(g,7,7,1),('double_four',2))
    def test_staged_is_not_started(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fresh';s=f.stage(p);self.assertEqual(len({x['id'] for x in f.get(p/'manifest.json')['slots']}),2)
            self.assertEqual([z['status'] for z in f.audit(p,s)['slots']],['unstarted','unstarted'])
            with self.assertRaises(FileExistsError):f.stage(p)
if __name__=='__main__':unittest.main()
