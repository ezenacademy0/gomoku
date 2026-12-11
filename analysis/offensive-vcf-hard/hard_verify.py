"""Recheck exact minimality on frozen data; all legal roots must fail one less attack turn."""
import hashlib,pathlib,subprocess
from hard_compare import HERE,PRE,xy,verify,targets
p=HERE/'hard-fixtures.txt'; assert hashlib.sha256(p.read_bytes()).hexdigest()==PRE
for line in p.read_text().splitlines():
    tag,_,depth,_,board,*cert=line.split(); limit=int(depth);seq=[xy(int(v)) for v in cert]
    a={xy(i) for i,s in enumerate(board) if s=='1'};d={xy(i) for i,s in enumerate(board) if s=='2'}
    assert len(board)==225 and len(a)==len(d) and not targets(a,d,1)
    if limit<0:
        assert len(targets(d,a,1))>=2
        print(tag,'defender has',len(targets(d,a,1)),'distinct immediate wins');continue
    assert len(seq)==limit and verify(a,d,seq)
    roots=[i for i,c in enumerate(board) if c=='0']
    data=''.join(f'{board} {q} {limit-1}\n' for q in roots)
    out=subprocess.run([str(HERE/'hard-oracle'),'classify'],input=data,text=True,capture_output=True,check=True).stdout.splitlines()
    assert len(out)==len(roots) and all(z=='no-VCF-within-bound' for z in out),(tag,out)
    print(tag,'independent ray replay succeeds at',limit,'attacking turns; all',len(roots),'legal roots exhaustively fail at',limit-1)
