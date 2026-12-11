from pathlib import Path
import os,re,json,subprocess,tempfile,selectors,time,random,hashlib,collections,sys
D=Path(__file__).resolve().parent;B=Path(os.environ.get('GOMOKU_HUMAN_ENGINE', D/'pbrain-human'))
recorded='6c756081b4ae91e6a3f24d7e3f516442ed69de25b95bd969ac65d549184dc35c'
actual=hashlib.sha256(B.read_bytes()).hexdigest();print('engine SHA256',actual,'(original frozen ELF)' if actual==recorded else '(local reconstruction, not original ELF)')
def five(b,i,c):
 x,y=i%15,i//15
 for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
  v=1
  for sign in (-1,1):
   a=x+dx*sign;z=y+dy*sign
   while 0<=a<15 and 0<=z<15 and b[15*z+a]==c:
    v+=1;a+=dx*sign;z+=dy*sign
  if v>=5:return True
 return False

def new():
 rows=[]
 for i in range(18):
  r=random.Random(0x8bc3731+i*46127);n=8+i%17
  while True:
   cen=(r.randint(4,10),r.randint(4,10));q=[(x,y)for x in range(15)for y in range(15)if max(abs(x-cen[0]),abs(y-cen[1]))<=5];r.shuffle(q);q=q[:n];b=[0]*225
   for j,(x,y) in enumerate(q):b[15*y+x]=1+j%2
   if not any(five(b,j,c) for j,a in enumerate(b) for c in ([a] if a else [1,2])):break
  rows.append(dict(id=i,game=str(i),moves=q))
 return rows
def call(lines,env=None,exe=B):
 p=subprocess.run([exe],input='\n'.join(lines)+'\nEND\n',text=True,capture_output=True,env=dict(os.environ,GOMOKU_HUMAN_STATS='1',**(env or {})),timeout=8,check=True)
 return p.stdout.splitlines(),p.stderr.splitlines()
def cmd(m,absolute=True):
 c=1+len(m)%2;return [('YXHISTORYBOARD'if absolute else 'BOARD'),*[f'{x},{y},{1+i%2 if absolute else (1 if 1+i%2==c else 2)}'for i,(x,y)in enumerate(m)],'DONE']
def timed(boards,mode):
 with tempfile.TemporaryFile()as f,subprocess.Popen([B],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=f,env=dict(os.environ,GOMOKU_HUMAN_STATS='1'))as p:
  def req(m,ms=250):
   t=time.perf_counter_ns();p.stdin.write(('\n'.join(m)+'\n').encode());p.stdin.flush()
   with selectors.DefaultSelector()as s:
    s.register(p.stdout,selectors.EVENT_READ)
    if not s.select(ms/1000):p.kill();raise TimeoutError('timed out')
    x=p.stdout.readline().decode().strip()
   dt=(time.perf_counter_ns()-t)/1e6;assert dt<=ms;return x,dt
  assert 'name='in req(['ABOUT'],3000)[0];out=[]
  for b in boards:
   m=b['moves'];assert req(['START 15'],3000)[0]=='OK'
   assert req(['INFO rule 0',f'INFO human_order {mode}','INFO thread_num 1','INFO timeout_turn 250','YXHUMANORDERINFO'])[0]==f'HUMAN_ORDER v1 requested={mode} trusted=1 stones=0'
   ans,dt=req(cmd(m));a=tuple(map(int,ans.split(',')));assert 0<=a[0]<15 and 0<=a[1]<15 and a not in m
   out.append(dict(id=b['id'],move=a,ms=dt))
  p.stdin.write(b'END\n');p.stdin.flush();p.wait(2);f.seek(0)
  ls=f.read().decode().splitlines();sessions=[s for s in ls if s.startswith('HUMANSESSION')];tr=[s for s in ls if s.startswith('HUMAN1')]
  assert len(sessions)==len(boards)and all(s.endswith('active='+str(mode))for s in sessions)and len(tr)==len(boards)*mode
  if mode:
   for a,s in zip(out,tr):a['telemetry']={k:(v if k=='gate'else int(v)) for k,v in [q.split('=')for q in s.split()[1:]]}
  return out
def main():
 rows=new();(D/'cost-fixtures.json').write_text(json.dumps(rows))
 init=['START 15','INFO rule 0','INFO human_order 1','INFO timeout_turn 80']
 b=rows[0]['moves'];c=1+len(b)%2;rel=cmd(b,False)
 out,logs=call([*init,'BOARD',*reversed(rel[1:-1]),'DONE','YXHUMANORDERINFO'])
 assert out[0]=='OK' and out[-1]=='HUMAN_ORDER v1 requested=1 trusted=0 stones=0' and not any(s.startswith('HUMAN1')for s in logs)
 bad=['YXHISTORYBOARD','1,1,2','2,2,1','DONE'];out,logs=call([*init,*bad,'YXHUMANORDERINFO']);assert out[1].startswith('ERROR')and out[-1].endswith('trusted=1 stones=0')
 # Restore declared 7-stone chronology then test inherited real incremental TURN; no match or opponent.
 ob=rows[2]['moves'][:7];q,_=call([*init,*cmd(ob)]);first=tuple(map(int,q[-1].split(',')));opp=next((x,y)for x in range(15)for y in range(15)if(x,y) not in ob+[first]);out,logs=call([*init,*cmd(ob),f'TURN {opp[0]},{opp[1]}','YXHUMANORDERINFO'])
 assert any('trusted=1 size=9 active=1'in s for s in logs) and out[-1].endswith('trusted=1 stones=10')
 # Actual immediate own five (Freestyle) and unique must-block both override model.
 win=[(5,7),(4,7),(6,7),(1,2),(7,7),(3,3),(8,7),(0,9)];block=win[1:2]+win[:1]+[win[k]for k in (3,2,5,4,7,6)]
 for m,gate in [(win,'immediate_win'),(block,'forced_block')]:
  o,l=call([*init,*cmd(m)]);assert o[-1]=='9,7' and any('gate='+gate in s for s in l)
 for rule in (1,4,9):
  o,_=call([*init,f'INFO rule {rule}',*cmd(b)]);assert o[-1].startswith('ERROR chronological command requires ordinary Freestyle')
 o,l=call([*init,'INFO human_order 1 bad',*cmd(b)]);assert not any(s.startswith('HUMAN1')for s in l)
 costs=[timed(rows,k)for k in (0,1)];(D/'cost.json').write_text(json.dumps(costs,indent=1))
 print('18 boards, differences',sum(a['move']!=b['move']for a,b in zip(*costs)), 'max wall',*[max(r['ms']for r in t)for t in costs]);print(collections.Counter(r['telemetry']['gate']for r in costs[1]),'extra counts',collections.Counter(r['telemetry']['extra']for r in costs[1]),'chosen extras',sum(r['telemetry']['chosen_extra']for r in costs[1]))
if __name__=='__main__':main()
