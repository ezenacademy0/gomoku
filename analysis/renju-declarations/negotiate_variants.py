"""One actual candidate-vs-itself opening for each of Yamaguchi and Soosyrv-8."""
import json,os,select,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'analysis/rif-policy'))
import negotiated_rif as classic
from renju_openings import Opening
cell,point,need=classic.cell,classic.point,classic.need
RULES=('yamaguchi','soosyrv8');MS=500;LIMIT=650000
def quest(s):
 return ' '.join(map(str,[s.rule,s.stage,s.black,s.count or 0,len(s.board),*[cell((x,y)) for x,y,c in s.board],len(s.proposals),*map(cell,s.proposals)]))
def expected_action(s,r):
 soo=s.rule=='soosyrv8';k=s.stage
 if k=='triplet':
  need(len(r)==(26 if soo else 26*12),'class/count frontier incomplete')
  p,n,val=min(r,key=lambda t:(abs(t[2]),t[0],t[1]));return [112,*divmod(p,225)]+([] if soo else [n])
 if k in ('swap3','place4'):
  need(len(r)==(6*8 if soo else 6),'fourth/count frontier incomplete')
  p,n,val=min(r,key=lambda t:(abs(t[2]) if soo else t[2],t[0],t[1]))
  if k=='swap3':return [int((abs(val) if soo else val)>0)]
  return [p]+([n] if soo else [])
 if k in ('swap4','propose'):
  need(len(r)>=s.count,'not enough distinct proposed classes');order=sorted(r,key=lambda t:(-t[2],t[0]))
  if k=='swap4':return [int(order[s.count-1][2]<0)]
  return [t[0] for t in order[:s.count]]
 need(k=='choose' and len(r)==s.count and {q[0] for q in r}==set(map(cell,s.proposals)),'incomplete actual offers');p,w,_=min(r,key=lambda t:(t[2],t[0]));return [p,w]
def commit(s,actor,out):
 need(isinstance(out,dict) and set(out)=={'action','rows','leaves','evals'} and actor==s.actor,'missing decision or wrong actor')
 need(0<out['leaves']<=out['evals']<=LIMIT,'work incomplete/over cap')
 rr=out['rows'];need(all(len(t)==3 and all(type(x)is int for x in t) for t in rr) and len({(t[0],t[1]) for t in rr})==len(rr),'invalid or duplicate row entries')
 a=out['action'];need(a==expected_action(s,rr),'wrong actor POV/action');k=s.stage;soo=s.rule=='soosyrv8'
 if k=='triplet':s.triplet(actor,list(map(point,a[:3])),None if soo else a[3])
 elif k in ('swap3','swap4'):s.swap(actor,bool(a[0]))
 elif k=='place4':s.fourth(actor,point(a[0]),a[1] if soo else None)
 elif k=='propose':s.offer(actor,list(map(point,a)))
 else:s.select(actor,*map(point,a))
 classic.checked_history(s)
def receive(p,request,end):
 p.stdin.write((request+'\n').encode());buf=b''
 while not buf.endswith(b'\n'):
  need(len(buf)<64000 and select.select([p.stdout],[],[],max(0,(end-time.monotonic_ns())/1e9))[0],'deadline or partial output')
  chunk=os.read(p.stdout.fileno(),8192);need(chunk,'actor EOF');buf+=chunk
 need(buf.count(b'\n')==1,'unsolicited extra record');return json.loads(buf)
def run(rule,exe):
 s=Opening(rule);procs={};out={'rule':rule,'policy':'candidate-window-declaration-v1','actors':['A','B'],'budget_ms':MS,'work_cap':LIMIT,'cpu':2,'binary':classic.sha(exe),'source':classic.sha(Path(__file__).with_name('variant_actor.cpp')),'pinned_geometry':'7766c8449a99313e84c5524f3da0c667571b75d9457fa64a29928460c3136d7e','status':'incomplete','phases':[]}
 try:
  os.sched_setaffinity(0,{2});need(os.sched_getaffinity(0)=={2},'wrong CPU')
  for a in ('A','B'):procs[a]=subprocess.Popen([str(Path(exe).resolve()),a],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
  while s.stage!='complete':
   t=time.monotonic_ns();end=t+MS*1000000;req=quest(s);a=s.actor;stage=s.stage;ans=receive(procs[a],req,end);commit(s,a,ans)
   elapsed=time.monotonic_ns()-t;need(elapsed<=MS*1000000,'shared decision exceeded deadline')
   out['phases'].append(dict(request=req,stage=stage,actor=a,result=ans,ns=elapsed))
  for p in procs.values():p.stdin.write(b'END\n')
  codes={a:p.wait(timeout=2) for a,p in procs.items()};need(all(v==0 for v in codes.values()),'unclean actor exit')
  out.update(status='complete',events=s.events,exit_codes=codes,board=s.board,black=s.black,white=s.white,declared=s.count,next_to_move=s.black)
 except Exception as error:out['error']=str(error)
 finally:
  for p in procs.values():
   if p.poll() is None:p.kill();p.wait()
   p.stdin.close();p.stdout.close()
 return out
if __name__=='__main__':
 r=[run(rule,sys.argv[1]) for rule in RULES];print(json.dumps(r,indent=2));sys.exit(any(z['status']!='complete' for z in r))
