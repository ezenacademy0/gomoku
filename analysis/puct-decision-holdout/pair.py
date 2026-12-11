"""One authorized paired diagnostic, not matches. Strict newline deadline; no retries or substitution.
taskset -c 1 python3 -B pair.py frozen.json /path/pbrain /path/policy.so /path/value.so /path/weights result.json
"""
import argparse,hashlib,json,os,re,selectors,subprocess,time
from pathlib import Path
from verify_gate import H,check,board,ends
HS=('a64cc0d2333381e863ce5fa146d2ac39b74c6dc9ab746a22e00acf9b1eb682df','4bdaeb593f0cbe7bdc18ba007a1fff5e4bb574a6f39b5ccc847aec474013a567','f27aab091c95e9a72a6400b24c37aed7c615004485517330a3340743b78b68cd','84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
NEUTRAL=[[7,7],[8,6],[9,8],[6,9],[5,6],[9,5],[6,4],[5,8]]
def cmdboard(ms):
    stm=len(ms)%2
    return 'BOARD\n'+''.join(f'{x},{y},{1 if i%2==stm else 2}\n' for i,(x,y) in enumerate(ms))+'DONE'
def run_one(z,opt,exe,plib,vlib,wdir):
    env={k:v for k,v in os.environ.items() if not(k.startswith('GOMOKU_') or k.startswith('PUCT_'))}
    env.update(GOMOKU_PUCT=str(opt),PUCT_PLIB=str(plib),PUCT_VLIB=str(vlib),PUCT_WDIR=str(wdir))
    p=subprocess.Popen([exe],cwd=exe.parent,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
    z0=dict(id=z['id'],arm=opt,stage='start');out=b''
    def ask(s,ms):
        nonlocal out
        with selectors.DefaultSelector() as se:
            se.register(p.stdout,selectors.EVENT_READ)
            t=time.monotonic_ns();p.stdin.write((s+'\n').encode());p.stdin.flush();stop=t+ms*1000000
            while b'\n' not in out:
                if not se.select(max(0.,(stop-time.monotonic_ns())*1e-9)):raise TimeoutError('hard response deadline')
                b=os.read(p.stdout.fileno(),2048)
                if not b:raise RuntimeError('eof')
                out+=b
            ln,out=out.split(b'\n',1);dt=time.monotonic_ns()-t
            if dt>ms*1000000:raise TimeoutError('late response')
            return ln.decode().strip(),dt
    def configure():assert 'name=' in ask('INFO rule 1\nINFO timeout_turn 200\nINFO thread_num 1\nABOUT',1000)[0]
    def pos(hist,tag):
        z0['stage']=tag;cmd=cmdboard(hist);z0[tag+'_board_sha']=hashlib.sha256(cmd.encode()).hexdigest()
        s,dt=ask(cmd,200)
        if not re.fullmatch(r'\d+,\d+',s):raise RuntimeError(s)
        x,y=map(int,s.split(','))
        if not(0<=x<15 and 0<=y<15 and [x,y]not in hist):raise ValueError('illegal')
        z0[tag+'_xy']=[x,y];z0[tag+'_ns']=dt;return 15*y+x
    try:
        assert ask('START 15',1000)[0]=='OK';configure()
        pos(NEUTRAL,'warm');z0['stage']='restart';assert ask('RESTART',1000)[0]=='OK';configure()
        r=z['board'];m=pos(r['history'],'scored');labels={row[0]:row[1]for row in r['actions']}
        z0['witness_type']=labels[m];z0['grade']='W' if labels[m]=='QW' else labels[m]
        p.stdin.write(b'END\n');p.stdin.flush();assert p.wait(2)==0;z0['stage']='complete'
    except (TimeoutError,RuntimeError,ValueError,AssertionError,subprocess.TimeoutExpired,OSError) as ex:z0['failure']=repr(ex)
    finally:
        if p.poll() is None:p.kill();p.wait()
        z0['exit']=p.returncode;z0['stderr']=p.stderr.read().decode(errors='replace')
        z0['diagnostics']=[dict(x.split('=',1) for x in line.split()[1:] if '=' in x) for line in z0['stderr'].splitlines() if line.startswith('PUCT1 ')]
        if opt==1 and z0['stage']=='complete':
            if len(z0['diagnostics'])!=2 or any(d.get('fallback')!='0' for d in z0['diagnostics']):z0['failure']='unexpected fallback/incomplete trace'
            else:
                for tag,dd in zip(('warm','scored'),z0['diagnostics']):
                    assert [int(dd['x']),int(dd['y'])]==z0[tag+'_xy']
                    if dd['reason'] in ('tree','tree_proof') and not (int(dd['maps'])>0 and int(dd['values'])>0):z0['failure']='tree without proven NN activation'
        if opt==0 and z0['diagnostics']:z0['failure']='unexpected opt-in in control'
        for f in (p.stdin,p.stdout,p.stderr):f.close()
    return z0
def main():
    ap=argparse.ArgumentParser()
    for k in ('data','exe','plib','vlib','wdir','dest'):ap.add_argument(k,type=Path)
    a=ap.parse_args();assert not a.dest.exists() and os.sched_getaffinity(0)=={1}
    files=[a.exe,a.plib,a.vlib,a.wdir/'mix9svqstandard_bs15.bin.lz4']
    assert [sha(f) for f in files]==list(HS)
    home=Path(__file__).resolve().parent
    assert sha(home/'PROTOCOL.md')=='6dccab5a083dff45ec126b3f53205c580e46d007cb84669a87a22c6e03a72cf8'
    lengths=check(a.data);bk,bw=board(NEUTRAL);assert not ends(bk,bw) and not ends(bw,bk)
    z=json.loads(a.data.read_bytes());out=dict(frozen=H,hashes=list(HS),clock_ms=200,prereg_addendum=sha(home/'PROTOCOL.md'),cpu=sorted(os.sched_getaffinity(0)),neutral=NEUTRAL,oracle_rows=lengths,rows=[])
    for i,slot in enumerate(z['slots']):
        if not slot['board']:continue
        for o in (i%2,1-i%2):
            row=run_one(slot,o,*[h.resolve()for h in (a.exe,a.plib,a.vlib,a.wdir)])
            out['rows'].append(row);print(slot['id'],o,row.get('grade'),row.get('scored_xy'),row.get('failure'),[(d.get('reason'),d.get('maps'),d.get('values')) for d in row['diagnostics']],flush=True)
    with a.dest.open('x') as f:json.dump(out,f,indent=2);f.write('\n')
if __name__=='__main__':main()
