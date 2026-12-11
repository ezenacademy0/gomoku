"""Positive and tiny-clock probes; stdin is explicit BOARD diagrams, never a match."""
import json,os,time,subprocess,sys,selectors,resource
from pathlib import Path
import hashlib
exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);assert os.sched_getaffinity(0)=={4,5,6}
F=[(7,7),(9,8),(6,8),(7,5),(5,6),(10,6),(8,9),(6,4)];W=[(7,7),(0,0),(8,7),(0,2),(9,7),(0,4),(10,7),(0,6)]
M=[(1,2),(8,8),(3,2),(8,9),(4,3),(8,10),(5,5),(8,11),(8,7),(9,9)]
def req(p,fd,cmd):
 t=time.monotonic_ns();p.stdin.write((cmd+'\n').encode());p.stdin.flush()
 assert fd.select(3),'no request response';ans=p.stdout.readline().decode().strip();assert ans and 'ERROR' not in ans,ans
 return ans,(time.monotonic_ns()-t)//1000
def serialpos(v):return 'BOARD\n'+''.join(f'{x},{y},{1+i%2}\n' for i,(x,y) in enumerate(v))+'DONE'
r=[]
for nt in (None,1,2,3,999,0):
 p=subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE);sel=selectors.DefaultSelector();sel.register(p.stdout,selectors.EVENT_READ)
 try:
  assert req(p,sel,'START 15')[0]=='OK'
  if nt is not None:p.stdin.write(f'INFO thread_num {nt}\n'.encode())
  p.stdin.write(b'INFO rule 1\nINFO timeout_turn 1500\n');p.stdin.flush()
  assert req(p,sel,serialpos(W))[0] in ('6,7','11,7') # cold preflight, outside clock
  for ms in ((20,50,120,200,600) if len(sys.argv)<4 else tuple(map(int,sys.argv[3].split(',')))):
   for case,b in enumerate((F,W,M,[(7,7),(9,7),(6,9),(8,5),(5,8),(10,5)],[(7,7),(10,8),(7,9),(8,6),(5,5),(6,5),(10,10),(11,7),(9,11),(6,10),(4,8),(7,11)])):
    p.stdin.write(f'INFO timeout_turn {ms}\n'.encode());p.stdin.flush()
    ans,us=req(p,sel,serialpos(b));x,y=map(int,ans.split(','))
    assert (x,y) not in b and 0<=x<15 and 0<=y<15
    if case==1:assert ans in ('6,7','11,7')
    if case==2:assert ans=='8,12'
    r.append({'requested':nt,'ms':ms,'case':case,'response':ans,'wall_us':us})
  p.stdin.write(b'END\n');p.stdin.flush();assert p.wait(timeout=2)==0
 finally:
  if p.poll() is None:p.kill();p.wait()
  sel.close();p.stdin.close();p.stdout.close();p.stderr.close()
over=[v for v in r if v['wall_us']>v['ms']*1000]
print(len(r),'single protocol positions; overtime count:',len(over),'overruns:',over)
with out.open('x') as fp:json.dump({'binary_sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'observed_overruns':over,'rows':r},fp,separators=(',',':'))
