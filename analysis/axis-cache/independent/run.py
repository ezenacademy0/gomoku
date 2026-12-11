"""Independent single-core gate; run once. 
 taskset -c 1 python3 -B run.py /path/to/axis-cache /repo/tools out.json
 All measurements, including failures, are saved; do not repeat to improve estimates.
"""
from pathlib import Path
import hashlib,json,os,resource,time,subprocess,statistics as st,sys,selectors,re
HERE=Path(__file__).resolve().parent;W=Path(sys.argv[1]).resolve();sys.path.insert(0,sys.argv[2])
import renju_referee
F=HERE/'frozen.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cpu():
    x=resource.getrusage(resource.RUSAGE_CHILDREN);return x.ru_utime+x.ru_stime
def run(args,**kw):return subprocess.run(args,capture_output=True,check=True,timeout=20,**kw)
def read(p):
    try:return Path(p).read_text().strip()
    except OSError:return None
def env():
    return dict(utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),cpu=sorted(os.sched_getaffinity(0)),load=read('/proc/loadavg'),
                frequency_khz=read('/sys/devices/system/cpu/cpu1/cpufreq/scaling_cur_freq'),
                temperature_millidegrees={str(p):read(p) for q in ('/sys/class/thermal','/sys/class/hwmon') for p in Path(q).glob('*/temp*') if p.name=='temp' or p.name.endswith('_input')},
                clock='CLOCK_THREAD_CPUTIME_ID; wall CLOCK_MONOTONIC')
def inputs(rows):return ''.join(' '.join(map(str,[r['rule'],r['case'],r['ply']]+sum(r['moves'],[])))+'\n' for r in rows)
def protocol(row,mode):
    exe=W/mode/'pbrain-gomoku'; p=subprocess.Popen([exe],cwd=exe.parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
    c=1+row['ply']%2;z=dict(id=row['id'],engine=mode,clock_ms=200)
    def ask(q,msec):
        with selectors.DefaultSelector() as se:
            se.register(p.stdout,selectors.EVENT_READ);t=time.monotonic_ns();p.stdin.write((q+'\n').encode());p.stdin.flush()
            if not se.select(max(0,msec/1000-(time.monotonic_ns()-t)*1e-9)):raise TimeoutError('deadline')
            v=p.stdout.readline().decode().strip();dt=time.monotonic_ns()-t
            if not v or dt>msec*1000000:raise TimeoutError('eof/deadline')
            return v,dt
    try:
        assert ask('START 15',2000)[0]=='OK'
        r=row['rule']
        assert 'name=' in ask(f'INFO rule {[0,1,4,9][r]}\nINFO thread_num 1\nINFO timeout_turn 200\nABOUT',2000)[0]
        cmd='BOARD\n'+''.join(f'{x},{y},{1 if 1+j%2==c else 2}\n' for j,(x,y) in enumerate(row['moves']))+'DONE'
        response,dt=ask(cmd,200);assert re.fullmatch('[0-9]+,[0-9]+',response)
        x,y=map(int,response.split(','));assert 0<=x<15 and 0<=y<15 and [x,y] not in row['moves']
        if r==2:
            b=[[0]*15 for _ in range(15)]
            for j,(i,k) in enumerate(row['moves']):b[k][i]=1+j%2
            assert renju_referee.classify(b,x,y,c) in ('legal','win')
        status=read(f'/proc/{p.pid}/status') or '';mem=re.search(r'VmHWM:\s+(\d+)\s+kB',status)
        z.update(ok=True,elapsed_ns=dt,xy=[x,y],rss_kb=int(mem[1]) if mem else None)
        p.stdin.write(b'END\n');p.stdin.flush();assert p.wait(2)==0
    except (AssertionError,TimeoutError,OSError,ValueError,subprocess.TimeoutExpired) as e:z.update(ok=False,error=repr(e))
    finally:
        if p.poll() is None:p.kill();p.wait()
        z['exitcode']=p.returncode
        for f in (p.stdout,p.stdin,p.stderr):f.close()
    return z
def main():
    dest=Path(sys.argv[3]);assert not dest.exists() and os.sched_getaffinity(0)=={1}
    D=json.loads(F.read_bytes());assert sha(F)=='c2a02ab93f2b3e1ed0b66853a6abebd80191574c80e0c6ed95f20cda52ac009f'
    assert sha(HERE/'bench.cpp')=='3788197c76a90d8dbdeb97ed0f04165eddfb9631f745efeca831cbb3bed6157a'
    P=['stock','variant'];hashes={}
    for m,h,g in zip(P,['08b0e60ff6d64ad0563c8591865109be678831afdd5c4c0c103636704e4c0259','627a723a7c1bf87f20910237785f933636827e0d2146062315e1a22b3177eea4'],['9a99f0e4e59ead72fcc276213eb65511cbfa4e9f37795271c772ee7a7e663a2f','b8ee6adc38c8d6274f6d1f8ffe76e941122a9434f9d3511b6804e7132acd2350']):
        assert sha(W/m/'pbrain-gomoku')==h and sha(HERE/('measure-'+m))==g
        hashes[m]={'production':h,'measure':g}
    old,new=[W/m/'src' for m in P];files={f.name for f in old.iterdir() if f.is_file()};assert files=={f.name for f in new.iterdir() if f.is_file()}
    changed=sorted(f for f in files if sha(old/f)!=sha(new/f));assert changed==['ray_codes.hpp','search.cpp']
    patch=b''
    for f in changed:
        a=subprocess.run(['diff','-u','--label','a/src/'+f,'--label','b/src/'+f,old/f,new/f],capture_output=True)
        assert a.returncode==1;patch+=a.stdout
    # GNU diff and the published patch can choose a different identical brace as context.
    # Apply each *published* hunk to checked stock bytes in memory, compare complete variant bytes.
    published=(W/'portable/axis_cache.patch').read_bytes();ss=published.decode().splitlines(True)
    while ss:
        f=ss.pop(0).strip().removeprefix('--- a/src/');assert ss.pop(0).strip()=='+++ b/src/'+f
        src=(old/f).read_text().splitlines(True);res=[];i=0
        while ss and not ss[0].startswith('--- '):
            h=re.match(r'@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@',ss.pop(0));assert h
            startline=int(h[1])-1;res.extend(src[i:startline]);i=startline
            while ss and not ss[0].startswith(('@@','--- ')):
                x=ss.pop(0);ch,x=x[0],x[1:];assert ch in ' +-'
                if ch in ' -':assert x==src[i];i+=1
                if ch in ' +':res.append(x)
        res.extend(src[i:]);assert ''.join(res).encode()==(new/f).read_bytes()
    patch=published
    R=dict(preregister=sha(HERE/'preregister.md'),fixture=sha(F),binaries=hashes,source_diffs=changed,patch_sha256=hashlib.sha256(patch).hexdigest(),source_hashes={m:{f:sha(W/m/'src'/f) for f in files} for m in P},
           before=env(),structures={},panels=[],clock_probe=[],fixed_ok=True)
    start=cpu();inp=inputs(D)
    for m in P:R['structures'][m]=run([HERE/('measure-'+m),'verify'],input=inp,text=True).stdout.splitlines()
    assert R['structures']['stock']==R['structures']['variant'] and len(R['structures']['stock'])==16
    expect={};summ=[];nontrivial=set()
    for p,order in enumerate((['stock','variant','variant','stock'],['variant','stock','stock','variant'])):
        block=[];tim={m:{} for m in P};wall={m:{} for m in P}
        for m in order:
            if cpu()-start>49:raise TimeoutError('aggregate budget EXCEEDED')
            d=D if p==0 else D[::-1]
            lines=run([HERE/('measure-'+m),'fixed'],input=inputs(d),text=True).stdout.splitlines();assert len(lines)==16
            rr=[]
            for row,l in zip(d,lines):
                r,k,t,w,depth,score,x,y,n,rss=map(int,l.split());id=row['id'];assert r==row['rule'] and k==row['case'];work=(depth,score,x,y,n)
                if id not in expect:expect[id]=work
                R['fixed_ok']&=expect[id]==work
                if depth>=2 and n>24:nontrivial.add(id)
                tim[m][id]=tim[m].get(id,0)+t;wall[m][id]=wall[m].get(id,0)+w
                rr.append(dict(id=id,thread_cpu_ns=t,wall_ns=w,depth=depth,score=score,xy=[x,y],nodes=n,rss_kb=rss))
            block.append(dict(engine=m,after=env(),rows=rr))
        def ratios(t):
            ar={row['id']:t['stock'][row['id']]/t['variant'][row['id']] for row in D}
            rules={r:sum(t['stock'][row['id']] for row in D if row['rule']==r)/sum(t['variant'][row['id']] for row in D if row['rule']==r) for r in range(4)}
            return dict(individual=ar,median=st.median(ar.values()),pooled=sum(t['stock'].values())/sum(t['variant'].values()),rules=rules)
        q=dict(p=p,blocks=block,cpu=ratios(tim),wall=ratios(wall))
        R['panels'].append(q);print('panel',p,'cpu',q['cpu']['median'],q['cpu']['rules'],'pooled',q['cpu']['pooled'],flush=True)
    R['nontrivial']=sorted(nontrivial)
    R['passed_replication_fixed']=R['fixed_ok'] and len(nontrivial)==16 and all(p['cpu']['median']>1.1 and min(p['cpu']['rules'].values())>1 for p in R['panels'])
    print('fixed CPU used',cpu()-start,flush=True)
    for i,row in enumerate(D):
        for m in (P if i%2==0 else P[::-1]):
            if cpu()-start>54:R['clock_probe'].append(dict(id=row['id'],engine=m,uncompleted='budget'));continue
            R['clock_probe'].append(protocol(row,m))
    R['total_child_cpu_sec']=cpu()-start;R['after']=env()
    print('exact',R['fixed_ok'],'nontrivial',len(nontrivial),'primary',R['passed_replication_fixed'],'clock',sum(x.get('ok',False) for x in R['clock_probe']),'of',len(R['clock_probe']),'CPU',R['total_child_cpu_sec'])
    with dest.open('x') as f:json.dump(R,f,indent=2);f.write('\n')
if __name__=='__main__':main()
