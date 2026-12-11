"""CPU 2, candidate-policy vs itself, opening-only. No Rapfi and no game score."""
import hashlib,json,os,re,select,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tools'))
from renju_openings import Opening
from renju_referee import classify
MS=500;CAP=340000
def need(ok,err):
 if not ok:raise ValueError(err)
def point(k):
 need(type(k) is int and 0<=k<225,'invalid board cell');return (k%15,k//15)
def cell(p):return p[1]*15+p[0]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def profile_input(s):
 hist=[cell((x,y)) for x,y,c in s.board]
 return ' '.join(map(str,[s.stage,s.black,len(hist),*hist,len(s.proposals),*map(cell,s.proposals)]))
def checked_history(state):
 board=[[0]*15 for _ in range(15)]
 for i,(x,y,c) in enumerate(state.board):
  need(c==i%2+1 and classify(board,x,y,c)=='legal','illegal or terminal RIF history');board[y][x]=c
 for x,y in state.proposals:
  if state.stage=='choose':need(classify(board,x,y,1)=='legal','illegal offered black stone')
def dispatch(s,actor,answer):
 need(isinstance(answer,dict) and 'error' not in answer,'actor returned no complete decision')
 need(s.actor==actor and set(answer)=={'action','branches','static_evals','sixth_leaves'},'actor or output format')
 need(all(type(answer[k]) is int and 0<answer[k]<=CAP for k in ('static_evals','sixth_leaves')),'work cap')
 a,branches=answer['action'],answer['branches'];stage=s.stage
 expected={'triplet':26,'swap3':6,'place4':6,'propose':8,'choose':2}[stage]
 need(len(branches)==expected and all(len(r)==3 and all(type(k) is int for k in r) for r in branches) and len({r[0] for r in branches})==expected,'partial/duplicate branches')
 need(len(a)=={'triplet':3,'swap3':1,'place4':1,'propose':2,'choose':2}[stage] and all(type(x)is int for x in a),'incomplete action')
 if stage=='triplet':
  q=sorted(branches,key=lambda r:(abs(r[1]),r[0]))[0];need(a==[112,*divmod(q[0],225)],'triplet not maximin against color selection')
  s.triplet(actor,list(map(point,a)))
 elif stage=='swap3':
  need(a==[int(min(r[1] for r in branches)>0)],'wrong POV for swap');s.swap(actor,bool(a[0]))
 elif stage=='place4':
  need(a==[min(branches,key=lambda r:(r[1],r[0]))[0]],'wrong POV for fourth');s.fourth(actor,point(a[0]))
 elif stage=='propose':
  top=sorted(branches,key=lambda r:(-r[1],r[0]))[:2];need(a==[r[0] for r in top],'wrong maximin pair')
  s.offer(actor,list(map(point,a)))
 else:
  need({r[0] for r in branches}==set(map(cell,s.proposals)),'missing offered root');q=min(branches,key=lambda r:(r[1],r[0]))
  need(a==[q[0],q[2]],'wrong minimization or stale sixth');s.select(actor,*map(point,a))
 checked_history(s)
def play(exe):
 os.sched_setaffinity(0,{2});need(os.sched_getaffinity(0)=={2},'wrong CPU')
 s=Opening('rif');actors={};rows=[];report={'policy':'candidate-rif-window-v1','budget_ms_per_decision':MS,'score_units':'Black minus White unblocked five-window potential; not win probability','max_static_evals':CAP,'binary_sha256':sha(exe),'source_sha256':sha(Path(__file__).with_name('rif_actor.cpp')),'incumbent_placement_engine_invoked':False,'cpu':2,'phases':rows,'status':'incomplete'}
 try:
  for actor in ('A','B'):
   actors[actor]=subprocess.Popen([str(Path(exe).resolve()),actor],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
  while s.stage!='complete':
   t=time.monotonic_ns();cap=t+MS*1000000;actor=s.actor;p=actors[actor];stage=s.stage;req=profile_input(s)
   need(p.poll() is None,'actor exited');p.stdin.write((req+'\n').encode());need(select.select([p.stdout],[],[],max(0,(cap-time.monotonic_ns())/1e9))[0],'response timeout')
   # Read with the same deadline even if a broken actor writes only a partial line.
   raw=b''
   while not raw.endswith(b'\n'):
    need(len(raw)<32768 and select.select([p.stdout],[],[],max(0,(cap-time.monotonic_ns())/1e9))[0],'incomplete response')
    buf=os.read(p.stdout.fileno(),4096);need(buf,'actor EOF');raw+=buf
   need(raw.count(b'\n')==1,'unsolicited decision');response=json.loads(raw)
   dispatch(s,actor,response);elapsed=time.monotonic_ns()-t;need(elapsed<=MS*1000000,'shared action deadline exceeded')
   rows.append(dict(stage=stage,actor=actor,request=req,output=response,elapsed_ns=elapsed))
  for p in actors.values():p.stdin.write(b'END\n')
  exits={a:p.wait(timeout=2) for a,p in actors.items()};need(all(x==0 for x in exits.values()),'unclean actor exit')
  report.update(status='complete',exit_codes=exits,events=s.events,board=s.board,black=s.black,white=s.white,next_to_move=s.black)
 except Exception as e:report['reason']=str(e)
 finally:
  for p in actors.values():
   if p.poll() is None:p.kill();p.wait()
   p.stdin.close();p.stdout.close()
 return report
if __name__=='__main__':
 z=play(sys.argv[1]);print(json.dumps(z,indent=2));sys.exit(z['status']!='complete')
