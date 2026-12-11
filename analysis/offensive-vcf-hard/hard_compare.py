"""Reproduce the fixed hard exact-five root/continuation diagnostic; not games."""
import hashlib, json, pathlib, subprocess, sys, time
for base in pathlib.Path(__file__).resolve().parents:
    if (base/'tests'/'offensive_vcf_protocol.py').is_file():
        sys.path.insert(0,str(base/'tests'));break
from offensive_vcf_protocol import targets

HERE=pathlib.Path(__file__).resolve().parent
PRE='dea64b6afffee1dd435edfc9bb39d9bf67a0925c45856c1d426f4e41fff6731e'
def digit(p):return p[0]+15*p[1]
def xy(i):return i%15,i//15
def board(a,d):return ''.join('1' if xy(i) in a else '2' if xy(i) in d else '0' for i in range(225))
def verify(a,d,seq):
    if not seq:return False
    for j,m in enumerate(seq):
        if m in a|d:return False
        if m in targets(a,d,1):return True
        a=a|{m}
        if targets(d,a,1):return False
        w=targets(a,d,1)
        if len(w)>=2:return j==len(seq)-1
        if len(w)!=1:return False
        d=d|w
    return False
def classify(a,d,m):
    r=subprocess.run([str(HERE/'hard-oracle'),'classify'],input=f'{board(a,d)} {digit(m)} 7\n',
            text=True,capture_output=True,check=True).stdout.split()
    if r[0]=='proven':
        seq=[xy(int(z)) for z in r[1:]];assert seq[0]==m and verify(a,d,seq)
        return r[0],seq
    return r[0],[]
def main():
    file=HERE/'hard-fixtures.txt';assert hashlib.sha256(file.read_bytes()).hexdigest()==PRE
    report={'fixture_sha256':PRE,'nominal_ms':150,'scope':'Three synthetic exact-five attacks and one negative control; no match evidence.','results':[]}
    for exe in sys.argv[1:]:
        res={'sha256':hashlib.sha256(pathlib.Path(exe).read_bytes()).hexdigest(),'cases':[]}
        with subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as proc:
            def cmd(s):proc.stdin.write(s+'\n');proc.stdin.flush()
            def ans():return proc.stdout.readline().strip()
            cmd('START 15');assert ans()=='OK'
            cmd('INFO rule 1');cmd('INFO timeout_turn 150');cmd('BEGIN');assert ans()=='7,7'
            def query(a,d):
                coords=[f'{x},{y},{field}' for st,field in ((a,1),(d,2)) for x,y in sorted(st)]
                t=time.monotonic();cmd('BOARD\n'+'\n'.join(coords)+'\nDONE')
                m=tuple(map(int,ans().split(',')));dt=1000*(time.monotonic()-t)
                assert 0<=m[0]<15 and 0<=m[1]<15 and m not in a|d
                return m,round(dt,3)
            for line in file.read_text().splitlines():
                tag,_,minn,_,chars,*ref=line.split()
                a={xy(i) for i,v in enumerate(chars) if v=='1'};d={xy(i) for i,v in enumerate(chars) if v=='2'}
                assert len(a)==len(d); trace=[]; end='unclassified depth bound'
                for i in range(7):
                    m,elapsed=query(a,d);trace.append(m)
                    if i==0:
                        label,seq=classify(a,d,m)
                        info=dict(fixture=tag,minimal_attacking_turns=int(minn),root=m,first_wall_ms=elapsed,
                                  actual_root_classification=label,verified_root_witness=seq)
                    if m in targets(a,d,1):end='actual winning finish';break
                    a=a|{m}
                    if targets(d,a,1):end='defender wins immediately';break
                    w=targets(a,d,1)
                    if len(w)==1:d=d|w;continue
                    if not w:end='chose a quiet move, no continuation proof';break
                    finishes={}
                    for r in sorted(w):
                        win,_=query(a,d|{r})
                        assert win in targets(a,d|{r},1)
                        finishes[str(r)]=win
                    info['winning_replies_after_endpoint_block']=finishes
                    end='fork with actual winning finishes';break
                info.update(actual_attack_trace=trace,actual_continuation=end)
                res['cases'].append(info)
            cmd('END')
        report['results'].append(res)
    print(json.dumps(report,indent=2))
if __name__=='__main__':
    if len(sys.argv)!=3:raise SystemExit('usage: python hard_compare.py PREVIOUS_ENGINE NEW_ENGINE')
    main()
