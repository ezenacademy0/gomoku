"""Rebuild independent, sanitized human-Freestyle holdout. No third-party Python needed."""
import argparse, collections, datetime as dt, gzip, hashlib, json, re
from pathlib import Path
N=15
HASHES={'aug':('2026-08','a8bae64137a70f3ad1ce7dfa532fbd9f96efb644d655e9f7c3e7942bfc644302',11),'sep':('2026-09','ff1b4e52567990651530fbe43aabf092b7149cf8da34b2e078a2042bbb44e61d',292),'oct':('2026-10','25580455a306a6d77e185bf3392a0a8c67b3a4027fc010a0cc789017b2a8dd5e',265),'nov':('2026-11','cb0ebc1b662df463652bf499fe63a284cc434afa2c4fad1b27b9af457d82aca3',144)}
ALL_WINS=tuple(sum(1<<(y*N+x+i*(dy*N+dx)) for i in range(5)) for y in range(N) for x in range(N) for dx,dy in ((1,0),(0,1),(1,1),(-1,1)) if 0<=x+4*dx<N and 0<=y+4*dy<N)
WIN_AT=tuple(tuple(w for w in ALL_WINS if w&(1<<m)) for m in range(225))
def trans(m,t):
    x,y=m%N,m//N
    if t>=4:x=N-1-x
    for i in range(t%4): x,y=N-1-y,x
    return N*y+x
T=[[trans(m,t) for m in range(225)] for t in range(8)]
def canon_seq(m):return min(bytes(tab[i] for i in m) for tab in T)
def canon_board(m):
    return min((sum(1<<tab[i] for i in m[::2]),sum(1<<tab[i] for i in m[1::2])) for tab in T)
def board_bits(m):return tuple(sum(1<<i for i in m[k::2]) for k in range(2))
def one_away(b,w):
    return any(not (v&w) and (v&b).bit_count()==4 for v in ALL_WINS) or any(not (v&b) and (v&w).bit_count()==4 for v in ALL_WINS)
def single(d,k):
    vals=d.get(k,[])
    if len(vals)!=1: raise ValueError('property_'+k)
    return vals[0]
def get_nodes(line):
    token=re.compile(r'\[(?:\\.|[^\]\\])*\]|[A-Z]+|[();]')
    stream=list(token.finditer(line))
    if ''.join(t.group() for t in stream)!=line: raise ValueError('extra SGF')
    a=[t.group() for t in stream]
    if a[:2]!=['(',';'] or a[-1]!=')':raise ValueError('bad SGF')
    nodes=[]; i=1
    while i<len(a)-1:
        if a[i]!=';':raise ValueError('not a node')
        node={};i+=1
        while i<len(a)-1 and a[i]!=';':
            key=a[i];i+=1
            if not key.isalpha() or key in node:raise ValueError('bad key')
            vals=[]
            while a[i].startswith('['):
                vals.append(re.sub(r'\\(.)',r'\1',a[i][1:-1]));i+=1
            if not vals:raise ValueError('empty values')
            node[key]=vals
        nodes.append(node)
    return nodes
def parse(s,month,strict=False):
    n=get_nodes(s); meta=n[0]
    if single(meta,'XR')!='FREESTYLE':return
    for k,v in {'SZ':'15','GM':'4','FF':'4','CP':'CC0-1.0','XGP':'gomoku-party-sgf-2'}.items():
        if single(meta,k)!=v: raise ValueError(k+'_mismatch')
    if set(meta)&{'AB','AW','AE','PL','XCP','HI','HA'}:raise ValueError('setup')
    stamp=single(meta,'XET')
    stamp_dt=dt.datetime.fromisoformat(stamp.replace('Z','+00:00'))
    if not stamp.endswith('Z') or stamp[:7]!=month:raise ValueError('month mismatch')
    gn=single(meta,'GN')
    if not re.fullmatch(r'[a-fA-F0-9-]{36}',gn):raise ValueError('GN')
    if int(single(meta,'XMC'))!=len(n)-1 or len(n)-1<5:raise ValueError('bad move count')
    m=[];bits=[0,0];won=False
    for i,node in enumerate(n[1:]):
        k='BW'[i%2]
        if set(node)!={k}:raise ValueError('bad side or non-placement')
        sq=single(node,k)
        if not re.fullmatch(r'[a-o]{2}',sq):raise ValueError('bad coordinate')
        idx=ord(sq[0])-97+15*(ord(sq[1])-97); bit=1<<idx
        if bit&(bits[0]|bits[1]):raise ValueError('occupied')
        if won: raise ValueError('plays_after_five')
        bits[i%2]|=bit;m.append(idx);won=any(bits[i%2]&w==w for w in WIN_AT[idx])
    er=single(meta,'XER'); res=single(meta,'RE')
    expected={'FIVE_IN_ROW':{'BW'[(len(m)-1)%2]+'+'},'DRAW':{'0'},'RESIGNATION':{'B+R','W+R'},'TIMEOUT':{'B+T','W+T'}}
    if er not in expected or res not in expected[er] or won!=(er=='FIVE_IN_ROW'):raise ValueError('result_vs_replay')
    if strict and er=='DRAW' and len(m)!=225:raise ValueError('nonfull_draw')
    return (stamp_dt,gn,m,er)
def sha(v):return hashlib.sha256(v).hexdigest()
def run(paths,out,strict=False):
    stats={}; per={}; seen_id=set();seen_history=set();seen_open_seq=set();seen_open_board=set();seen_pos=set();kept_families={};kept_positions={};dev_all_positions=set();dev_all_families=set()
    for monthtag,path in zip(HASHES,paths):
        month,checksum,expected_count=HASHES[monthtag];raw=Path(path).read_bytes()
        if sha(raw)!=checksum:raise ValueError('archive sha mismatch')
        c=collections.Counter();c['archive_bytes']=len(raw); records=[]
        for l in gzip.decompress(raw).decode().splitlines():
            c['all_sgf']+=1
            try: i=parse(l,month,strict)
            except ValueError as err:
                c['quarantined_'+str(err)]+=1
                continue
            if i:records.append(i)
        c['replayed_freestyle']=len(records)
        assert len(records)+sum(v for k,v in c.items() if k.startswith('quarantined_'))==expected_count
        rows=[];fps=set();bps=set()
        for stamp,gn,m,end in sorted(records):
            gn_hash=sha(gn.encode())[:24]; hist=canon_seq(m); has8=len(m)>=8
            oseq=canon_seq(m[:8]) if has8 else None; ob=canon_board(m[:8]) if has8 else None
            isdup=gn in seen_id or hist in seen_history or has8 and (oseq in seen_open_seq or ob in seen_open_board)
            if gn in seen_id:c['duplicate_id']+=1
            elif hist in seen_history:c['duplicate_trajectory']+=1
            elif has8 and oseq in seen_open_seq:c['duplicate_open8_ordered']+=1
            elif has8 and ob in seen_open_board:c['duplicate_open8_colored']+=1
            else:c['unique_games']+=1
            seen_id.add(gn);seen_history.add(hist)
            if has8:seen_open_seq.add(oseq);seen_open_board.add(ob)
            game_n=0
            for p in range(8,min(len(m),25)):
                key=canon_board(m[:p]);posdup=key in seen_pos;seen_pos.add(key)
                if monthtag!='nov':dev_all_positions.add(key)
                if isdup:continue
                c['turns_before_pos_or_tactic_exclusions']+=1
                if posdup:c['duplicate_positions']+=1;continue
                b,w=board_bits(m[:p])
                if one_away(b,w):c['either_side_immediate']+=1;continue
                if monthtag=='nov':assert key not in dev_all_positions and ob not in dev_all_families
                rows.append({'id':gn_hash+':'+str(p),'game':gn_hash,'moves':m[:p],'next':m[p],'side':'BW'[p%2]}); game_n+=1;bps.add(key)
                c['scored_'+'BW'[p%2]]+=1
            if monthtag!='nov' and has8:dev_all_families.add(ob)
            if game_n: fps.add(ob);c['contributing_games']+=1;c['end_reason_'+end]+=1
        stats[monthtag]=dict(c);per[monthtag]=rows;kept_families[monthtag]=fps;kept_positions[monthtag]=bps
    def overlap(sets):return {a+'-'+b:len(sets[a]&sets[b]) for a in HASHES for b in HASHES if list(HASHES).index(a)<list(HASHES).index(b)}
    js=lambda o:json.dumps(o,sort_keys=True,separators=(',',':')).encode()+b'\n'
    suffix='-gate' if strict else ''
    nov=js(per['nov']); (out/f'holdout{suffix}.json').write_bytes(nov)
    if strict:
        xy=lambda p:[p%15,p//15]
        predictor_input=[{'id':r['id'],'game':r['game'],'moves':[xy(p) for p in r['moves']],'label':xy(r['next'])} for r in per['nov']]
        (out/'scoring-input.json').write_bytes(js(predictor_input))
    report={'stats':stats,'opening8_retained_overlap':overlap(kept_families),'position_retained_overlap':overlap(kept_positions),'November_vs_all_development_opening8_or_scored_position_collisions':0,'november_rows_sha256':sha(nov),'scope':'Human next move; one-ply immediate wins or threats excluded, not all tactical forcing sequences. All-Freestyle. No score seen.'}
    assert all(not i for i in report['opening8_retained_overlap'].values()) and all(not i for i in report['position_retained_overlap'].values())
    (out/f'audit{suffix}.json').write_bytes(js(report));print(json.dumps(report,sort_keys=True))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archives',nargs=4);p.add_argument('--out',type=Path,default=Path('.'));p.add_argument('--score-gate',action='store_true');a=p.parse_args();run(a.archives,a.out,a.score_gate)
