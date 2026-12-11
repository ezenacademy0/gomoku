"""Decision consistency, not strength. Tests every 5-stone ordering in seven
families, two valid three-stone orderings, and all Gomocup negotiation rights."""
import argparse,collections,hashlib,itertools,json,os,sys,time
from pathlib import Path
D=Path(__file__).absolute().parent
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
def pair(a,b):
 dx,dy=abs(a[0]-b[0]),abs(a[1]-b[1]);return max(dx,dy)<=2 and (not dx or not dy or dx==dy)
def role(s,raw):
 if raw=='SWAP':return 'Black'
 fields=raw.split()
 assert len(fields)==1 and tuple(map(int,fields[0].split(','))) not in set(map(tuple,s));x,y=map(int,fields[0].split(','));assert 0<=x<15 and 0<=y<15;return 'White'
def main():
 p=argparse.ArgumentParser();p.add_argument('repo',type=Path);p.add_argument('stock',type=Path);p.add_argument('fix',type=Path);p.add_argument('--scope',type=Path,default=D/'scope.json');a=p.parse_args()
 sys.path.insert(0,str(a.repo.resolve()/'tools'))
 from match import Brain,req
 import swap2
 ids={k:sha(getattr(a,k)) for k in ('stock','fix')}; assert ids['stock']=='3993a25bde01bf9092e8f8b4f64ca0528d20ec6121de6e97c3d40c8c47c237c4'
 scope=json.loads(a.scope.read_text());rows=[(r['family'],r['stones']) for r in scope['boards'] if r['variant']=='original']
 rows+= [('none-close',[(2,2),(5,6),(12,2),(8,9),(8,10)]),('all-close',[(6,6),(9,4),(7,6),(3,12),(8,6)])]
 bs={};rep={'binaries':ids,'nominal_ms':40,'safety_wall_ms':500,'rows':[],'note':'500ms harness wall (40ms nominal). This is a deterministic-role test, NOT a 40ms timing qualification.'}
 try:
    for k in ids:
        path=getattr(a,k).resolve();b=bs[k]=Brain([str(path)],str(path.parent))
        assert req(b,'START 15',1500)[0]=='OK';b.send('INFO rule 1');b.send('INFO timeout_turn 40');b.send('INFO thread_num 1');assert req(b,'BEGIN',1500)[0]=='7,7'
    for name,pts in rows:
        B,W=list(map(tuple,pts[::2])),list(map(tuple,pts[1::2]));pairs=sum(pair(*ab) for ab in itertools.combinations(B,2))
        h=[];rep['rows'].append(dict(name=name,phase=len(pts),aligned_pairs=pairs,history=h))
        for P in itertools.permutations(B):
          for Q in itertools.permutations(W):
            seq=list(itertools.chain.from_iterable(zip(P,Q)))+[P[-1]]; item={'seq':seq};h.append(item)
            for k,b in bs.items():
                assert req(b,'RESTART',500)[0]=='OK'
                raw,t=req(b,swap2.command_text(seq),500);out=role(seq,raw)
                ref=pair(*P[:2]) if len(seq)==3 or k=='stock' else pairs>=2
                assert out==('Black' if ref else 'White')
                # Nonacting seat emits only this known test input, not a match.
                def ask(seat,stones):
                    if not stones:return ' '.join(f'{x},{y}' for x,y in seq[:3])
                    if len(stones)==3 and len(seq)==5:return ' '.join(f'{x},{y}' for x,y in seq[3:])
                    assert len(stones)==len(seq) and (seat=='proposer' if len(seq)==5 else seat=='responder');return raw
                o=swap2.negotiate(ask,opener='proposer',opponent='responder');actor='proposer' if len(seq)==5 else 'responder'
                assert (o.black==actor)==(out=='Black') and (o.white==actor)==(out=='White')
                assert len(o.stones)==len(seq)+(out=='White');assert req(b,'BEGIN',500)[0]=='ERROR BOARD required after Swap2'
                item[k]=dict(action=raw,actor=actor,role=out,black=o.black,white=o.white,ms=t/1e6)
        dif=sum(v['stock']['role']!=v['fix']['role'] for v in h)
        assert dif==(4 if len(pts)==5 and pairs in (1,2) else 0)
    # After a role decision is reserved until BOARD, no illicit turn; after fresh
    # BOARD the actual Black/White ownership is authoritative and legal. Test both.
    b=bs['fix'];wire=swap2.command_text(())
    assert req(b,'RESTART',500)[0]=='OK'; assert req(b,wire,500)[0]=='7,7 8,7 6,8'
    assert req(b,swap2.command_text([(7,7),(8,7),(7,7)]),500)[0].startswith('ERROR')
    assert req(b,'TURN 1,1',500)[0]=='ERROR BOARD required after Swap2'
    rr=req(b,'BOARD\n7,7,2\n8,7,1\n6,8,2\nDONE',500)[0]
    assert role([(7,7),(8,7),(6,8)],rr)=='White'
    assert req(b,'RESTART',500)[0]=='OK';assert req(b,wire,500)[0]=='7,7 8,7 6,8'
    rr=req(b,'BOARD\n7,7,1\n8,7,2\n6,8,1\n10,7,2\nDONE',500)[0]
    assert rr!='SWAP' and tuple(map(int,rr.split(','))) not in {(7,7),(8,7),(6,8),(10,7)}
 finally:
    for b in bs.values():b.close()
 print(json.dumps(rep,indent=2))
if __name__=='__main__':main()
