"""Terminal RIF selection experiment ONLY. Run at the gomoku repository root."""
import json,sys,re,os,time,selectors,subprocess,hashlib
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tools'))
from renju_openings import Opening
from renju_referee import classify
from renju_placement_diagnostic import OFFICIAL,ENGINE,EXPECTED,WARM
BOARD4=((7,7),(7,8),(8,7),(6,6)); OFFERS=((8,6),(9,8)); DEPTH=3
def need(ok,msg):
 if not ok:raise ValueError(msg)
def xy(s):
 need(re.fullmatch(r'(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])',s),'malformed or out-of-bounds coordinate')
 return tuple(map(int,s.split(',')))
def score(s):
 if re.fullmatch(r'-?(?:0|[1-9]\d{0,4})',s):
  v=int(s);need(abs(v)<29500,'reserved value');return v
 if re.fullmatch(r'[+-]M(?:0|[1-9]\d{0,2})',s):
  n=int(s[2:]);need(n<=500,'invalid mate distance');return (1 if s[0]=='+' else -1)*(30000-n)
 raise ValueError('unsupported score, mate wildcard or sentinel')
def board_ok(seq):
 board=[[0]*15 for _ in range(15)]
 for i,p in enumerate(seq):
  x,y=p;c=1+i%2;r=classify(board,x,y,c)
  need(r=='legal' or r=='win' and i==len(seq)-1,'illegal, occupied or post-terminal continuation')
  board[y][x]=c
 return board
def fixture(swap=True):
 s=Opening('rif');s.triplet('A',BOARD4[:3]);s.swap('B',swap);s.fourth(s.white,BOARD4[3]);s.offer(s.black,OFFERS)
 for q in OFFERS:board_ok(BOARD4+(q,))
 return s
def packboard(coords,side,op):
 return '\n'.join([op]+[f'{x},{y},{1 if 1+i%2==side else 2}' for i,(x,y) in enumerate(coords)]+['DONE'])
FIELDS={'NUMPV','DEPTH','SELDEPTH','NODES','TOTALNODES','TOTALTIME','SPEED','EVAL','WINRATE','BESTLINE'}
def read_pvs(lines,base,allowed,count,turn,depth=DEPTH):
 # Strict intentionally: start=max_depth to require one fully completed iteration.
 need(turn in (1,2) and turn==1+len(base)%2,'root POV/turn mismatch')
 moves={};msgdepth=[];groups=[];active=None
 for line in lines:
  if line.startswith('MESSAGE Depth '):
   mt=re.match(r'^MESSAGE Depth (\d+)-(\d+) \| Eval ',line);need(mt,'unrecognized depth completion');msgdepth.append(int(mt[1]))
  if not line.startswith('INFO '):continue
  words=line.split(' ',2);need(len(words)==3,'bad info line');_,key,val=words
  if key=='PV' and val=='DONE':
   need(active and set(active)==FIELDS|{'slot'},'incomplete PV fields')
   groups.append(active);active=None;continue
  if key=='PV':
   need(active is None and re.fullmatch(r'[01]',val) and int(val)==len(groups),'duplicate/out-of-sequence/partial slots')
   active={'slot':int(val)};continue
  need(active is not None and key in FIELDS and key not in active,'unexpected or repeated field')
  active[key]=val
 need(active is None and len(groups)==count and msgdepth==[depth],'missing/unfinished/unequal depth group')
 for g in groups:
  need(g['NUMPV']==str(count) and g['DEPTH']==str(depth),'insufficient root coverage or unequal depth')
  need(int(g['SELDEPTH'])>=1 and int(g['NODES'])>0 and int(g['TOTALNODES'])>=int(g['NODES']),'unsearched PV')
  pv=tuple(map(xy,g['BESTLINE'].split()));need(len(pv)>=2 and (allowed is None or pv[0] in allowed) and pv[0] not in moves,'missing, repeated or out-of-set PV')
  board_ok(tuple(base)+pv)
  native=score(g['EVAL']);moves[pv[0]]=dict(pv=pv,raw=g['EVAL'],native_score=native,black_score=native if turn==1 else -native,nodes=int(g['NODES']),selective_depth=int(g['SELDEPTH']))
 need(allowed is None or set(moves)==set(allowed),'offered set not covered')
 return moves
def choose(s,records,final):
 need(s.stage=='choose' and set(records)==set(s.proposals) and len(records)==2,'invalid participant or alternatives')
 pair=sorted(records,key=lambda p:records[p]['black_score'])
 need(records[pair[0]]['black_score']<records[pair[1]]['black_score'],'indistinguishable alternatives')
 need(final==pair[1],'black recommendation disagrees with completed comparable scores')
 return pair[0]
class Proc:
 def __init__(self,exe):
  self.p=subprocess.Popen([str(exe)],cwd=exe.parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0)
  self.sel=selectors.DefaultSelector();self.sel.register(self.p.stdout,selectors.EVENT_READ);self.buf=b'';self.events=[]
 def send(self,cmd):
  self.events.append(['send',cmd]);self.p.stdin.write((cmd+'\n').encode())
 def receive(self,deadline,accept):
  lines=[]
  while time.monotonic_ns()<deadline:
   if b'\n' not in self.buf:
    need(self.sel.select(max(0,(deadline-time.monotonic_ns())/1e9)),'deadline waiting for engine')
    raw=os.read(self.p.stdout.fileno(),8192);need(raw,'premature stdout EOF');self.buf+=raw;need(len(self.buf)<65536,'excessive output');continue
   row,self.buf=self.buf.split(b'\n',1);s=row.decode().strip()
   self.events.append(['recv',s]);need(not re.search(r'\b(ERROR|UNKNOWN|failed|fallback)\b',s,re.I),'engine rejected command or degraded')
   if accept(s):return lines,s
   need(s.startswith(('MESSAGE ','INFO ')),'unexpected protocol response');lines.append(s)
  raise ValueError('deadline exceeded')
 def end(self):
  self.send('END');ret=self.p.wait(timeout=2);need(ret==0,'nonzero exit')
def run(dist):
 s=fixture();d=Path(dist).resolve();need(all(hashlib.sha256((d/n).read_bytes()).hexdigest()==h for n,h in OFFICIAL.items()),'unrecognized assets')
 os.sched_setaffinity(0,{2});need(os.sched_getaffinity(0)=={2},'CPU affinity')
 proc=Proc(d/ENGINE);res={'cpu':2,'shared_budget_ms':500,'root_depth':DEPTH,'scope':'One diagnostic, not a tournament or native negotiated RIF. Actor A is White after fixed swap. Per-PV node counts need not be equal.','official':OFFICIAL,'status':'incomplete','fixture':{'four':BOARD4,'offers':OFFERS,'white':s.white,'black':s.black}}
 coord=lambda l:bool(re.fullmatch(r'\d+,\d+',l))
 try:
  deadline=time.monotonic_ns()+15_000_000_000;proc.send('START 15');proc.receive(deadline,lambda l:l=='OK')
  for cmd in ('INFO rule 4','INFO strength 100','INFO thread_num 1','INFO pondering 0','INFO timeout_turn 200','INFO timeout_match 0'):proc.send(cmd)
  proc.send(WARM);_,warm=proc.receive(deadline,coord);need(warm in ('6,7','11,7'),'warmup')
  proc.send('RESTART');proc.receive(deadline,lambda l:l=='OK')
  proc.send('YXHASHCLEAR');proc.send('ABOUT');proc.receive(deadline,lambda l:'name=' in l.lower())
  need(EXPECTED<={l for t,l in proc.events if t=='recv'},'model selection or initial hash unclear')
  start=time.monotonic_ns();deadline=start+500_000_000
  # Everything specific to the actual four stones, including mask, falls inside the clock.
  mask=['YXBLOCK']+[f'{x},{y}' for y in range(15) for x in range(15) if (x,y) not in s.proposals]+['DONE']
  for cmd in ('INFO caution_factor 5','INFO show_detail 2',f'INFO max_depth {DEPTH}',f'INFO start_depth {DEPTH}','INFO timeout_turn 200',packboard(BOARD4,1,'YXBOARD'),'\n'.join(mask),'YXNBEST 2'):proc.send(cmd)
  ls,ret=proc.receive(deadline,coord);roots=read_pvs(ls,BOARD4,s.proposals,2,1);choice=choose(s,roots,xy(ret))
  res.update(fifth_black_pov=[{'point':p,**v} for p,v in roots.items()],rapfi_black_best=xy(ret),white_selects_black_fifth=choice)
  # YXNBEST actually placed its Black best, which is NOT White's selected offer.
  # Discard that state, clear root mask and hash, reload the chosen five from scratch.
  rem=(deadline-time.monotonic_ns())//1_000_000;need(rem>30,'no time remaining for actual sixth')
  for cmd in ('YXBLOCKRESET','INFO caution_factor 3','YXHASHCLEAR',f'INFO timeout_turn {min(220,rem-20)}',packboard(BOARD4+(choice,),2,'BOARD')):proc.send(cmd)
  ls,w=proc.receive(deadline,coord);need('MESSAGE Transposition table cleared.' in ls,'clear not confirmed')
  whitepv=read_pvs(ls,BOARD4+(choice,),None,1,2);w=xy(w);need(set(whitepv)=={w},'W6 lacks matching searched root')
  s.select(s.white,choice,w);need(s.stage=='complete','wrong participant or state')
  elapsed=time.monotonic_ns()-start;need(elapsed<=500_000_000,'shared deadline exceeded')
  res.update(white_sixth=w,white_search=whitepv[w],events=s.events,shared_elapsed_ns=elapsed)
  proc.end();res['status']='complete'
 except Exception as e:
  res['reason']=str(e)
  if 'start' in locals():res['shared_elapsed_ns']=time.monotonic_ns()-start
 finally:
  if proc.p.poll() is None:
   try:proc.end()
   except Exception:proc.p.kill();proc.p.wait()
  res['exit_code']=proc.p.returncode;res['transcript']=proc.events
 return res
if __name__=='__main__':
 r=run(sys.argv[1]);print(json.dumps(r,indent=2));sys.exit(r['status']!='complete')
