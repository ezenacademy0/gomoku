"""Read-only forensic replay of a stopped INTERNAL matchup. No new search or games."""
import argparse,collections,hashlib,itertools,json,sys
from pathlib import Path
sys.dont_write_bytecode=True
import policy_only_screen as s
from development_ladder import obj,rawrows,need

S='69ec97c9c6bbd4ec0a9ccb7f9083f8980f1df2f68844076f3ecfe78630b3dc5f'
# The nine ints are the numeric stderr lines for the rejected white response.
# Reconstruct the ENTIRE stream from these and the preceding portable telemetry,
# then check its committed SHA. Do not trust this tuple without the digest.
FAIL=(0,0,0,0,5857,0,10,-99999997,0)
def winning(board,xy,c):
    if xy in board:return False
    x,y=xy
    for dx,dy in ((0,1),(1,0),(1,1),(1,-1)):
        length=1
        for k in (-1,1):
            a,b=x+k*dx,y+k*dy
            while board.get((a,b))==c:length+=1;a+=k*dx;b+=k*dy
        if length==5:return True
    return False

def trace(g):
    board={};line=[]
    for j,v in enumerate(g['opening']+g['moves']):
        xy=tuple(v[:2]);c=1+j%2
        need(not line and xy not in board and all(type(n) is int and 0<=n<15 for n in xy),'post-terminal or invalid move')
        w=winning(board,xy,c);board[xy]=c
        if w:line=[c,j+1]
    return board,line

def verify(e):
    with s.profile():
        s.checked(e,S);out=s.d.audit(e,S)
    need(out['status']=='STOPPED' and out['gate']=='NO_DECISION' and out['wins_A']==1 and out['scored']==1
         and out['completed_pair_points_A']==[] and out['not_started']==list(range(3,9)),'wrong reported outcome')
    first,second=(rawrows(e/n) for n in ('game-01.jsonl','game-02.jsonl'))
    g1,g2=first[-1]['game'],second[-1]['game'];board,line=trace(g1)
    need(line==[1,17] and g1['candidate_color']==1,'game 1 exact-five geometry')
    board,line=trace(g2);need(not line and len(board)==13 and g2['candidate_color']==2,'game 2 accepted prefix')
    k=next(i for i,r in enumerate(second) if r['t']=='policy_failure')
    q,a=second[k-2:k]
    need(q['cmd']=='TURN 9,9' and q['side']==a['side']=='A' and a['reply']=='6,6' and
         a['ns']==18331746 and second[k]['reason']=='unexplained inactive policy on searched move','rejected reply changed')
    v=[];seal=None
    for r in second:
        if r.get('side')!='A':continue
        if r['t']=='policy_init':v.append('POLICYLAB standard_loaded 1')
        if r['t'] in ('policy_calibration','policy_decision','policy_failure'):
            n=FAIL if r['t']=='policy_failure' else r['stats']
            v.extend(['PSTAT '+' '.join(map(str,n[:4])),'NNSTAT '+' '.join(map(str,n[4:]))])
        if r['t']=='stderr_seal':seal=r['sha256']
    need(hashlib.sha256(('\n'.join(v)+'\n').encode()).hexdigest()==seal,'rejected search telemetry does not match sealed stderr')
    # Prove a forced loss by Black's second turn (four plies starting with White), on the board BEFORE
    # the rejected reply, without asking either engine. The first white move
    # cannot be an immediate win; same for the black forks below.
    grid=list(itertools.product(range(15),repeat=2))
    need(not any(winning(board,p,c) for c in (1,2) for p in grid),'an immediate win existed')
    counts=collections.Counter();forks=((9,6),(9,10),(6,6),(10,10))
    for w in grid:
        if w in board:continue
        board[w]=2;witness=None
        for b in forks:
            if b in board:continue
            board[b]=1
            if sum(winning(board,p,1) for p in grid)>=2 and not any(winning(board,p,2) for p in grid):witness=b
            del board[b]
            if witness:break
        del board[w];need(witness,'unknown/unrefuted white reply: '+str(w));counts[witness]+=1
    need(sum(counts.values())==212,'not every legal White reply was covered')
    return dict(scope=S,scored=1,candidate_black_exact_five_ply=17,void=dict(color='White',accepted_plies=13,rejected_ply=14,
        reply=a['reply'],reply_ns=a['ns'],rejected_move_was_not_played=True,root_maps=FAIL[0],reply_maps=FAIL[1],nodes=FAIL[4],
        nn_leaf_visits=FAIL[5],completed_depth=FAIL[6],host_score=FAIL[7],policy_active=bool(FAIL[8]),stderr_sha256=seal),
        independent_board_proof={'legal_white_replies':212,'defenses_refuted_by_a_black_fork':sum(counts.values()),
        'witness_frequencies':{f'{x},{y}':n for (x,y),n in counts.items()}},
        unstarted=out['not_started'],gate=out['gate'],rapfi_opponent=False,
        limit='A searched with policy disabled. All-refuted positions can intentionally bypass policy, but no runtime branch-reason flag was recorded. This explains plausibility, not actual cause. The game remains unscored.')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('evidence',type=Path);a=ap.parse_args()
    try:print(json.dumps(verify(a.evidence),indent=2))
    except (ValueError,KeyError,OSError,TypeError,IndexError,StopIteration) as ex:sys.exit('UNVERIFIED: '+str(ex))
