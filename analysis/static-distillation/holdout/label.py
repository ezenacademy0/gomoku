"""Independent read-only static tracing, no search/inference of any move or outcome.
python3 -B label.py frozen.json /path/to/pinned/rapfi/release labels.json
"""
import argparse,hashlib,json,os,re,resource,selectors,subprocess,time
from pathlib import Path
CORPUS='956bc0788f40d8ff487defc2e6be0dc35aa6e4376bb1027e31f5a5a3bf58ff68'
BIN='pbrain-rapfi-linux-clang-avx512vnni'
EXPECTED={BIN:'b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801','config.toml':'32b9180c91247541d399ceef62906d5ffeb48e34eb5f261612987633820d5d3c','mix9svqstandard_bs15.bin.lz4':'84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d'}
def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def control(own,c):
    straight=[[4,7],[5,7],[6,7],[7,7]]
    far=[[1,1],[12,2],[3,12],[13,12],[6,2]]
    cnt=8 if c==1 else 7 if own==1 else 9
    seq={own:straight,3-own:far}
    return [seq[1+i%2][i//2] for i in range(cnt)]
def main():
    ap=argparse.ArgumentParser();ap.add_argument('data',type=Path);ap.add_argument('root',type=Path);ap.add_argument('output',type=Path);a=ap.parse_args()
    root=a.root.resolve();assert hashfile(a.data)==CORPUS
    for name,h in EXPECTED.items():assert hashfile(root/name)==h
    xs=json.loads(a.data.read_bytes());extra=[dict(id=f'four-own{own}-stm{c}',moves=control(own,c)) for own in (1,2) for c in (1,2)]
    qs=extra+xs+[dict(xs[0],id='repeat_first')]
    def lim():resource.setrlimit(resource.RLIMIT_CPU,(8,8))
    p=subprocess.Popen([str(root/BIN)],cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0,preexec_fn=lim)
    buf=b'';sel=selectors.DefaultSelector();sel.register(p.stdout,selectors.EVENT_READ)
    def line():
        nonlocal buf
        end=time.monotonic()+4
        while b'\n' not in buf:
            if not sel.select(max(0,end-time.monotonic())):raise TimeoutError('static diagnostic')
            x=os.read(p.stdout.fileno(),4096)
            if not x:raise RuntimeError('stock exited')
            buf+=x
        q,buf=buf.split(b'\n',1);return q.decode().strip()
    def send(s):p.stdin.write((s+'\n').encode());p.stdin.flush()
    out=[];loaded=False
    try:
        send('START 15')
        while True:
            s=line()
            if s=='OK':break
            assert s.startswith('MESSAGE')
        send('INFO rule 1\nINFO thread_num 1\nINFO pondering 0')
        for z in qs:
            ms=z['moves'];c=1+len(ms)%2
            send('YXBOARD\n'+''.join(f'{x},{y},{1+i%2}\n' for i,(x,y) in enumerate(ms))+'DONE\nTRACESEARCH\nABOUT')
            row=None;empty=False
            while True:
                s=line()
                if s.startswith('name='):break
                if s.startswith(('ERROR','UNKNOWN')) or re.match(r'^\d+,\d+$',s) or 'MESSAGE Depth' in s:raise RuntimeError('not a static load')
                if 'load weight from mix9svqstandard_bs15.bin.lz4' in s:loaded=True
                if 'No TTEntry found.' in s:empty=True
                if 'Evaluator Eval[Black]' in s:
                    m=re.search(r'Black\]: (-?\d+) WR: ([.\d]+) LR: ([.\d]+) DR: ([.\d]+)',s);assert m
                    val=int(m[1]);bw,bl,d=map(float,m.groups()[1:]);assert abs(bw+bl+d-1)<.00031
                    wp,lp=(bw,bl) if c==1 else (bl,bw)
                    row=dict(id=z['id'],ply=len(ms),stm=c,black_value=val,stm_value=val if c==1 else -val,
                             stm_w=wp,stm_l=lp,draw=d,p=round(wp+d*.5,6))
            assert loaded and empty and row,'no verified model or static WDL'
            out.append(row)
        send('END');assert p.wait(2)==0
    finally:
        if p.poll() is None:p.kill();p.wait()
        sel.close()
    for row,z in zip(out[:4],extra):
        own=int(z['id'].split('own')[1][0]);c=row['stm']
        assert (row['p']>.97) if own==c else (row['p']<.03)
    assert {k:v for k,v in out[4].items() if k!='id'}=={k:v for k,v in out[-1].items() if k!='id'}
    result=dict(source_static='Stock TRACESEARCH evaluator WDL only; no move search',pinned=EXPECTED,corpus=CORPUS,
                side_controls=out[:4],restored_first=out[-1],data=out[4:-1])
    raw=(json.dumps(result,indent=2)+'\n').encode()
    if a.output.exists():assert a.output.read_bytes()==raw
    else:a.output.write_bytes(raw)
    print('SHA',hashlib.sha256(raw).hexdigest(),'boards',len(result['data']),'mild',sum(.2<=x['p']<=.8 for x in result['data']))
if __name__=='__main__':main()
