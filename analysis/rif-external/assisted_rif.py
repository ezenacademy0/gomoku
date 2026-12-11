"""Candidate opening actor vs Rapfi + explicitly external RIF policy; opening only."""
import argparse,gzip,hashlib,json,os,re,select,subprocess,sys,time
from pathlib import Path
BASE=Path.cwd()
for d in ['tools','analysis/rif-policy','analysis/rif-terminal']:sys.path.insert(0,str(BASE/d))
import negotiated_rif as c
import replay_rif_policy as oracle
import rif_terminal as native
from renju_openings import Opening,fifth_orbit_key
from renju_placement_diagnostic import ENGINE,OFFICIAL,EXPECTED,WARM
MS=500;DEPTH=3;CPU=2
A='candidate-rif-window-v1';B='rapfi250615-rif-static-multipv-v1'
CAND='9154943e55cbe13aa4e87cdbd076f96602625e26fd753858509add8704f775e6'
TOOLS=['analysis/rif-policy/rif_actor.cpp','analysis/rif-policy/negotiated_rif.py','analysis/rif-policy/replay_rif_policy.py','analysis/rif-terminal/rif_terminal.py','tools/renju_openings.py','tools/renju_referee.py','tools/renju_placement_diagnostic.py']
need=c.need
pack=lambda x:json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def scope():
 return dict(policy=B,candidate_policy=A,candidate_sha256=CAND,assets=OFFICIAL,cpu=CPU,action_ms=MS,seats=[{'A':A,'B':B},{'A':B,'B':A}],abort='stop both fixtures on first incomplete/ambiguous/late action or bad exit; no retries',depth=DEPTH,models='same full skill setting, 1 thread, no pondering; shallow root depth; no qualification',ext_rules='triplet all 26 abs raw Black NNUE; swap iff positive; W4 unrestricted native; B5 first two full-board PVs if legally inequivalent; White min Black-PV and W6 independent unmasked BOARD; ties in choice or ambiguous depths fail',pins={t:c.sha(BASE/t) for t in TOOLS},runner_sha256=c.sha(__file__))
def static_score(ls):
 a=[re.fullmatch(r'MESSAGE Evaluator Eval\[Black\]: (-?\d+) WR: (\d+(?:\.\d+)?) LR: (\d+(?:\.\d+)?) DR: (\d+(?:\.\d+)?)',l) for l in ls if l.startswith('MESSAGE Evaluator Eval')]
 b=[re.fullmatch(r'MESSAGE Static Eval\[Black\]: (-?\d+) \(WDL (\d+(?:\.\d+)?), SF (\d+(?:\.\d+)?)\)',l) for l in ls if l.startswith('MESSAGE Static Eval')]
 need(len(a)==len(b)==1 and a[0] and b[0],'missing/ambiguous or wrong-POV static/evaluator output')
 probs=[float(a[0][n]) for n in (2,3,4)]
 need(all(0<=v<=1 for v in probs) and abs(sum(probs)-1)<.003,'invalid model probabilities')
 return native.score(a[0][1])
def generic_setup(io,deadline):
 io.ask(['START 15'],'ok',deadline)
 _,w=io.ask(['INFO rule 4','INFO strength 100','INFO thread_num 1','INFO pondering 0','INFO timeout_turn 200','INFO timeout_match 0',WARM],'xy',deadline)
 need(w in ('6,7','11,7'),'warmup')
 x,_=io.ask(['RESTART'],'ok',deadline)
 io.ask(['YXHASHCLEAR','ABOUT'],'about',deadline)
 need(EXPECTED<={l for block in io.blocks for l in block['lines']},'both weights and clean state not verified')
def search(io,deadline,hist,turn,count,allowed=None,full=False):
 if count==1:need(allowed is None and not full,'single should be unmasked')
 cmd=['YXBLOCKRESET','INFO caution_factor '+('5' if full else '3'),'YXHASHCLEAR','INFO show_detail 2',f'INFO start_depth {DEPTH}',f'INFO max_depth {DEPTH}','INFO timeout_turn 200']
 if allowed:
  mask=[f'{x},{y}' for y in range(15) for x in range(15) if (x,y) not in allowed]
  need(len(mask)==223,'root mask must leave two cells');cmd.append('\n'.join(['YXBLOCK',*mask,'DONE']))
 if count>1:cmd.extend([native.packboard(hist,turn,'YXBOARD'),f'YXNBEST {count}'])
 else:cmd.append(native.packboard(hist,turn,'BOARD'))
 ls,end=io.ask(cmd,'xy',deadline);p=native.xy(end)
 need('MESSAGE Transposition table cleared.' in ls,'no cleared-hash confirmation')
 vs=native.read_pvs(ls,hist,allowed,count,turn,DEPTH)
 need(p in vs,'returned root absent')
 if len(vs)>1:need(vs[p]['native_score']==max(e['native_score'] for e in vs.values()),'final root not highest native score')
 return vs,p
def external(s,io,deadline):
 h=tuple((x,y) for x,y,_ in s.board);k=s.stage
 if k in ('triplet','swap3'):
  initial=[((7,7),c.point(w),c.point(b)) for w,b in oracle.classes()] if k=='triplet' else [h]
  vals=[]
  for h3 in initial:
   ls,_=io.ask([native.packboard(h3,2,'YXBOARD'),'TRACESEARCH','ABOUT'],'about',deadline)
   vals.append(static_score(ls))
  if k=='triplet':
   need(len(initial)==len(vals)==26,'partial opening-class coverage')
   n=min(range(len(vals)),key=lambda i:(abs(vals[i]),initial[i][1][1]*15+initial[i][1][0],initial[i][2][1]*15+initial[i][2][0]))
   return dict(action=list(map(c.cell,initial[n])),source='all_26_stock_NNUE_Black_static_min_abs',scored=[[*map(c.cell,h3),sc] for h3,sc in zip(initial,vals)])
  return dict(action=[int(vals[0]>0)],source='stock_NNUE_Black_static_sign_positive_takes_Black',scored=vals)
 if k=='place4':
  vs,p=search(io,deadline,h,2,1);return dict(action=[c.cell(p)],source='stock_unmasked_WHITE_BOARD',pv=vs[p])
 if k=='propose':
  vs,p=search(io,deadline,h,1,2,None,True);pts=list(vs)
  need(len({fifth_orbit_key(h[::2],h[1::2],q) for q in pts})==2,'two root PVs positionally equivalent')
  # Both leaves must be genuinely ranked by searched score. Do not replace a tie.
  need(vs[pts[0]]['black_score']!=vs[pts[1]]['black_score'],'indistinguishable offered roots')
  pts.sort(key=lambda q:-vs[q]['black_score'])
  return dict(action=list(map(c.cell,pts)),source='stock_full_board_two_searched_BLACK_roots',pvs=[vs[q] for q in pts])
 if k=='choose':
  vs,p=search(io,deadline,h,1,2,s.proposals,True)
  selected=native.choose(s,vs,p);white,w=search(io,deadline,h+(selected,),2,1)
  return dict(action=[c.cell(selected),c.cell(w)],source='external_White_min_two_Black_PVs_then_stock_WHITE_BOARD',offered_pvs=[dict(cell=c.cell(q),**vs[q]) for q in vs],stock_black_best=c.cell(p),white_pv=white[w])
 raise ValueError('unexpected stage')
def apply(s,actor,ext):
 a=ext['action'];need(actor==s.actor,'wrong actor')
 if s.stage=='triplet':s.triplet(actor,list(map(c.point,a)))
 elif s.stage=='swap3':need(a in ([1],[0]),'bad swap');s.swap(actor,bool(a[0]))
 elif s.stage=='place4':s.fourth(actor,c.point(a[0]))
 elif s.stage=='propose':s.offer(actor,list(map(c.point,a)))
 elif s.stage=='choose':s.select(actor,*map(c.point,a))
 else:raise ValueError('extra turn')
 c.checked_history(s)
def accept(s,test):return (s=='OK' if test=='ok' else ('name=' in s.lower() if test=='about' else bool(re.fullmatch(r'\d+,\d+',s))))
class Live:
 def __init__(self,dist):self.b=native.Proc(dist/ENGINE);self.blocks=[]
 def ask(self,cmds,test,deadline):
  need(time.monotonic_ns()<deadline,'action cutoff')
  for cmd in cmds:self.b.send(cmd)
  ls,end=self.b.receive(deadline,lambda s:accept(s,test))
  self.blocks.append(dict(cmd=cmds,lines=ls,answer=end,expect=test));return ls,end
class Replay:
 def __init__(self,recorded):self.left=iter(recorded);self.blocks=[]
 def ask(self,cmds,test,deadline):
  block=next(self.left);need(block['cmd']==cmds and block['expect']==test and accept(block['answer'],test),'transcript mismatch')
  need(all(isinstance(s,str) and s.startswith(('MESSAGE ','INFO ')) and not re.search(r'\b(ERROR|UNKNOWN|failed|fallback)\b',s,re.I) for s in block['lines']),'engine error or bad data')
  self.blocks.append(block);return block['lines'],block['answer']
def ask_candidate(proc,request,deadline):
 proc.stdin.write((request+'\n').encode());buf=b''
 while not buf.endswith(b'\n'):
  need(len(buf)<32768 and select.select([proc.stdout],[],[],max(0,(deadline-time.monotonic_ns())/1e9))[0],'candidate incomplete/deadline')
  s=os.read(proc.stdout.fileno(),4096);need(s,'candidate exit');buf+=s
 need(buf.count(b'\n')==1,'candidate extra output');return json.loads(buf)
def run_one(seats,cand,dist):
 cseat=next(a for a,pol in seats.items() if pol==A);s=Opening('rif');j=dict(seats=seats,status='incomplete',phases=[]);io=Live(dist);p=None
 try:
  p=subprocess.Popen([str(cand),cseat],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
  generic_setup(io,time.monotonic_ns()+15_000_000_000)
  while s.stage!='complete':
   started=time.monotonic_ns();deadline=started+MS*1000000;actor=s.actor;stage=s.stage;request=c.profile_input(s)
   if actor==cseat:
    out=ask_candidate(p,request,deadline);c.dispatch(s,actor,out)
   else:out=external(s,io,deadline);apply(s,actor,out)
   ns=time.monotonic_ns()-started;need(ns<=MS*1000000,'over total action budget')
   j['phases'].append(dict(stage=stage,actor=actor,policy=seats[actor],request=request,answer=out,ns=ns))
  p.stdin.write(b'END\n');rc=p.wait(2);io.b.end();need(rc==io.b.p.returncode==0,'unclean exit')
  j.update(status='complete',events=s.events,board=s.board,next_black=s.black,exit={A:rc,B:io.b.p.returncode})
 except Exception as e:
  j['error']=str(e);j['last_events']=io.b.events[-20:]
 finally:
  if p and p.poll() is None:p.kill();p.wait()
  if io.b.p.poll() is None:io.b.p.kill();io.b.p.wait()
  if p:p.stdin.close();p.stdout.close()
  j['blocks']=io.blocks
 return j
def audit(scope_file,evidence):
 z=json.loads(gzip.decompress(Path(evidence).read_bytes()));sc=json.loads(Path(scope_file).read_bytes())
 need(sc==scope() and z['scope_sha256']==hashlib.sha256(pack(sc)).hexdigest() and z['status']=='complete' and len(z['fixtures'])==2,'scope or completion mismatch')
 summaries=[]
 for f,seats in zip(z['fixtures'],sc['seats']):
  s=Opening('rif');io=Replay(f['blocks']);generic_setup(io,None)
  need(f['seats']==seats and f['status']=='complete' and f['exit']=={A:0,B:0} and len(f['phases'])==5,'partial fixture/exit')
  for row in f['phases']:
   a=s.actor;stage=s.stage;need(row['stage']==stage and row['actor']==a and row['policy']==seats[a] and row['request']==c.profile_input(s) and 0<row['ns']<=500_000_000,'identity/history/time')
   if seats[a]==B:
    out=external(s,io,None);need(pack(row['answer'])==pack(out),'external action/scores differ');apply(s,a,out)
   else:
    h=tuple(c.cell((x,y)) for x,y,_ in s.board)
    gold=oracle.expected(stage,h,tuple(map(c.cell,s.proposals)))
    need(pack(gold)==pack(row['answer']['branches']),'candidate score coverage');c.dispatch(s,a,row['answer'])
  need(next(io.left,None) is None and s.stage=='complete' and pack(s.board)==pack(f['board']) and pack(s.events)==pack(f['events']) and s.black==f['next_black'],'wrong final state/unused evidence')
  summaries.append(dict(seats=seats,events=s.events,black=s.black,max_action_ms=max(x['ns'] for x in f['phases'])/1e6))
 return summaries
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('mode',choices=['stage','run','audit']);a.add_argument('folder',type=Path);a.add_argument('--rapfi-dir',type=Path);a.add_argument('--candidate',type=Path);a.add_argument('--scope-sha');args=a.parse_args();f=args.folder
 if args.mode=='stage':
  f.mkdir(exist_ok=False);sc=scope();(f/'scope.json').write_bytes(pack(sc));print(hashlib.sha256(pack(sc)).hexdigest())
 elif args.mode=='audit':print(json.dumps(audit(f/'scope.json',f/'evidence.json.gz'),indent=2))
 else:
  sc=scope();need((f/'scope.json').read_bytes()==pack(sc) and args.scope_sha==hashlib.sha256(pack(sc)).hexdigest(),'scope changed')
  cand=args.candidate.resolve();dist=args.rapfi_dir.resolve();os.sched_setaffinity(0,{2});need(os.sched_getaffinity(0)=={2},'CPU2 unavailable');need(c.sha(cand)==CAND and all(c.sha(dist/n)==h for n,h in OFFICIAL.items()),'unrecognized assets')
  with (f/'started.json').open('x') as out:json.dump({'scope_sha256':args.scope_sha,'started_wall_ns':time.time_ns()},out)
  z=dict(scope_sha256=args.scope_sha,fixtures=[],status='incomplete')
  for seats in sc['seats']:
   one=run_one(seats,cand,dist);z['fixtures'].append(one)
   if one['status']!='complete':break
  if len(z['fixtures'])==2 and all(fx['status']=='complete' for fx in z['fixtures']):z['status']='complete'
  (f/'evidence.json.gz').write_bytes(gzip.compress(pack(z),mtime=0));print(z['status']);sys.exit(z['status']!='complete')
