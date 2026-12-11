"""Single-core fixed-work and hard-clock cache comparison. No games."""
from pathlib import Path
import argparse,hashlib,json,os,statistics,subprocess,sys,time
D=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('repo',type=Path);p.add_argument('--work',type=Path,default=Path.cwd());p.add_argument('--scope',type=Path,default=D/'scope.json');a=p.parse_args();a.work=a.work.resolve()
 sys.path.insert(0,str(a.repo.resolve()/'tools'));from match import Brain,MatchError,req
 def run(k,mode):
    return subprocess.run([a.work/k/'bench',mode],text=True,capture_output=True,timeout=100,check=True).stdout.strip().splitlines()
 def study(k,mode):
    z=[]
    for l in run(k,mode):
        r,j,cpu,wall,n,d,s,x,y,sig=map(int,l.split())
        z.append({'r':r,'j':j,'cpu':cpu,'wall':wall,'n':n,'d':d,'s':s,'m':[x,y],'sig':str(sig)})
    assert len(z)==12;return z
 modes=('stock','variant')
 R={'scope':sha(a.scope),'binaries':{k:{f:sha(a.work/k/f) for f in ('pbrain-gomoku','bench')} for k in modes},'cpu':list(os.sched_getaffinity(0)),'structures':{k:run(k,'struct') for k in modes},'layout':run('stock','layout'),'panels':[],'wire':[]}
 assert R['scope']=='0cd26dac5d4163bca0ce9e172f87bd6ce4bd40a3c0f661276289aeaca4a81df4' and R['binaries']['stock']['pbrain-gomoku']=='08b0e60ff6d64ad0563c8591865109be678831afdd5c4c0c103636704e4c0259' and R['structures']['stock']==R['structures']['variant'] and R['layout']==run('variant','layout')
 for panel in (0,1):
    pp={'fixed':[]}
    for rep in range(4):
        f={}
        for k in modes[::1 if (rep+panel)%2==0 else -1]:f[k]=study(k,'fixed')
        for x,y in zip(f['stock'],f['variant']):assert all(x[t]==y[t] for t in ('n','d','s','m','sig'))
        pp['fixed'].append(f)
    for mode in ('kernel','wall'):
        f={}
        for k in modes[::1 if panel%2==0 else -1]:f[k]=study(k,mode)
        if mode=='kernel':assert [x['sig'] for x in f['stock']]==[x['sig'] for x in f['variant']]
        pp[mode]=f
    R['panels'].append(pp)
 bs={}
 try:
    for k in modes:
        exe=a.work/k/'pbrain-gomoku';b=bs[k]=Brain([str(exe)],str(exe.parent));assert req(b,'START 15',3000)[0]=='OK'
        b.send('INFO timeout_turn 200');b.send('INFO thread_num 1');assert req(b,'BEGIN',3000)[0]=='7,7'
    for i,line in enumerate(R['layout']):
        r,j,c,*moves=line.split();r,j,c=map(int,(r,j,c));q={'r':r,'j':j}
        for k in modes[::1 if i%2==0 else -1]:
            b=bs[k];assert req(b,'RESTART',2000)[0]=='OK';b.send(f'INFO rule {[0,1,4,9][r]}')
            msg='\n'.join(['BOARD']+[f"{m},{1 if 1+t%2==c else 2}" for t,m in enumerate(moves)]+['DONE'])
            try:
                x,t=req(b,msg,200);point=tuple(map(int,x.split(',')));assert all(0<=v<15 for v in point) and x not in moves
                q[k]={'move':point,'ns':t,'status':'on-time'}
            except MatchError as e:
                q[k]={'status':'hard-timeout','reason':str(e)}
                # Never use a late move as a valid result. A fresh process avoids
                # a delayed line being misread as a response on the next board.
                b.close();exe=a.work/k/'pbrain-gomoku';b=bs[k]=Brain([str(exe)],str(exe.parent));assert req(b,'START 15',3000)[0]=='OK'
                b.send('INFO timeout_turn 200');b.send('INFO thread_num 1');assert req(b,'BEGIN',3000)[0]=='7,7'
        R['wire'].append(q)
 finally:
    for b in bs.values():b.close()
 print(json.dumps(R,indent=2))
if __name__=='__main__':main()
