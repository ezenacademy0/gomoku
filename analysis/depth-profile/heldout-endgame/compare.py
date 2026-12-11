"""Cold 20-second PBrain Standard C++ endgame comparison: no games, engine selection, or replacement.
 python3 -B compare.py frozen.json /path/pbrain-opt new-results.json
 Test either opt-in profile against a control using the identical frozen production binary.
"""
import argparse,hashlib,json,os,re,resource,selectors,subprocess,time
from pathlib import Path
CORPUS='28ee326d1dbd8f0a01c0b43ecbfaf1f002abdc8a189d65c829f28eb1accb7b0e'
ENGINE='bcf3b8d8c8ee8673cfc246bece4fa9b1e33d8b8aad4a273571975dccc3fd799a'
CLOCK=20000
def one(z,mode,exe):
    env=os.environ.copy()
    for k in list(env):
        if k.startswith('GOMOKU_'):del env[k]
    p=subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0,env=env)
    def send(s):p.stdin.write((s+'\n').encode());p.stdin.flush()
    def ask(cmd,t):
        with selectors.DefaultSelector() as sel:
            sel.register(p.stdout,selectors.EVENT_READ);start=time.monotonic_ns()
            send(cmd)
            if not sel.select(max(0,t/1000-(time.monotonic_ns()-start)*1e-9)):raise TimeoutError('deadline')
            v=p.stdout.readline();dt=time.monotonic_ns()-start
            if not v or dt>t*1000000:raise TimeoutError('eof/deadline')
            return v.decode().rstrip('\r\n'),dt
    row=dict(vacant=z['vacant'],deep_search=mode,clock_ms=CLOCK)
    try:
        if ask('START 15',2000)[0]!='OK':raise RuntimeError('START')
        for cmd in ('INFO rule 1','INFO thread_num 1','INFO timeout_turn 20000','INFO deep_search '+str(mode)):send(cmd)
        expected='SEARCH_PROFILE v1 deep_search=%d ceiling=%d thread_num=1 team_limit=1'%(mode,16 if mode else 10)
        prof=ask('YXSEARCHPROFILE',2000)[0]
        if expected!=prof:raise RuntimeError('wrong exact profile '+prof)
        c=z['to_play'];hist=z['legal_history_rowmajor']
        cmd='BOARD\n'+'\n'.join('%d,%d,%d'%(i%15,i//15,1 if 1+j%2==c else 2) for j,i in enumerate(hist))+'\nDONE'
        v,dt=ask(cmd,CLOCK)
        if not re.fullmatch(r'\d+,\d+',v):raise RuntimeError(v)
        xy=list(map(int,v.split(',')));rows=[a for a in z['moves'] if a['xy']==xy]
        if len(rows)!=1:raise RuntimeError('illegal move')
        move=rows[0];rank=dict(W=2,D=1,L=0);best=max(rank[m['wdl']] for m in z['moves'])
        row.update(profile=prof,elapsed_ns=dt,move=move,wdl_optimal=rank[move['wdl']]==best,input_sha256=hashlib.sha256(cmd.encode()).hexdigest())
        send('END');p.wait(2)
        if p.returncode!=0:raise RuntimeError('nonzero exit')
    except (TimeoutError,ValueError,RuntimeError,subprocess.TimeoutExpired) as ex:
        row['error']=str(ex)
    finally:
        if p.poll() is None:p.kill();p.wait()
        row['exit']=p.returncode;row['stderr']=p.stderr.read().decode()
        for f in (p.stdin,p.stdout,p.stderr):f.close()
    return row
def cpu():
    r=resource.getrusage(resource.RUSAGE_CHILDREN);return r.ru_utime+r.ru_stime
def main():
    ap=argparse.ArgumentParser();ap.add_argument('data',type=Path);ap.add_argument('binary',type=Path);ap.add_argument('output',type=Path);a=ap.parse_args()
    for f,h in ((a.data,CORPUS),(a.binary,ENGINE)):
        if hashlib.sha256(f.read_bytes()).hexdigest()!=h:raise ValueError('unregistered fixture/binary')
    d=json.loads(a.data.read_bytes());ll={z['vacant']:z for z in d['strata'] if z['accepted']}
    result=dict(oracle_sha256=CORPUS,binary_sha256=ENGINE,affinity=sorted(os.sched_getaffinity(0)),rules='Standard, exact unrestricted five',clock_ms=CLOCK,rows=[])
    start=cpu()
    for j,n in enumerate((13,14,11,12)):
        if n not in ll:continue
        for mode in (j%2,1-j%2):
            if cpu()-start+20>47:result['rows'].append(dict(vacant=n,deep_search=mode,uncompleted='aggregate budget'));continue
            row=one(ll[n],mode,a.binary.resolve())
            result['rows'].append(row);print(json.dumps(row,sort_keys=True),flush=True)
    result['child_cpu_seconds']=cpu()-start
    with a.output.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
if __name__=='__main__':main()
