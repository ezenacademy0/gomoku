"""One optional first ordinary placement AFTER the negotiated RIF opening; not a game."""
import json,sys,os,re,time
from pathlib import Path
from negotiated_rif import need,sha,MS
from replay_rif_policy import replay
from match import Brain,req
from renju_referee import classify
EXPECTED='29a5e9a2ad8f91899d86cf6851d26b8e017f0b23ae5e1f060e046483268e4e9d'
def handoff(trace,exe):
 z=json.loads(Path(trace).read_bytes());replay(z)
 need(sha(exe)==EXPECTED,'unexpected placement engine');os.sched_setaffinity(0,{2});b=Brain([str(Path(exe).resolve())],str(Path(exe).resolve().parent))
 history=z['board'];seq=[[0]*15 for _ in range(15)]
 for x,y,c in history:seq[y][x]=c
 cmd='\n'.join(['BOARD']+[f'{x},{y},{c}' for x,y,c in history]+['DONE'])
 try:
  need(req(b,'START 15',5000)[0]=='OK','start')
  b.send('INFO rule 4');b.send('INFO timeout_turn 500');need('name=' in req(b,'ABOUT',5000)[0],'setup')
  start=time.monotonic_ns();text,_=req(b,cmd,MS)
  need(re.fullmatch(r'\d+,\d+',text),'bad move');x,y=map(int,text.split(','))
  need(classify(seq,x,y,1)=='legal','illegal B7')
  elapsed=time.monotonic_ns()-start;need(elapsed<=MS*1000000,'over budget')
  b.send('END');need(b.p.wait(timeout=1)==0,'bad exit')
 finally:b.close()
 return dict(scope='one unscored B7 from a genuine negotiated-path fixture; no opponent and no game',rule=4,
             placements_sha256=EXPECTED,opening_trace_sha256=sha(trace),next_acting_participant=z['next_to_move'],B7=[x,y],sent_board=cmd,shared_ns=elapsed,exit_code=0)
if __name__=='__main__':print(json.dumps(handoff(*sys.argv[1:3]),indent=2))
