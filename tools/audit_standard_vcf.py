"""Independent bounded continuous-four audit; no engine, external packages, or subprocesses.
Output coordinates: zero-based x,y. 'unknown' is NOT a minimax draw or win.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

N = 15
DIRECTIONS = ((1,0), (0,1), (1,1), (1,-1))
FULL = (1 << (N*N)) - 1


def cell(x,y):
    return 1 << (y*N+x) if 0 <= x < N and 0 <= y < N else 0


def members(bits):
    while bits:
        b = bits & -bits
        yield b
        bits ^= b


def xy(b):
    i = b.bit_length()-1
    return [i%N,i//N]


def from_xy(p):
    if not isinstance(p,(list,tuple)) or len(p)!=2 or any(type(i) is not int for i in p):
        raise ValueError("not an integer coordinate pair")
    b=cell(*p)
    if not b:
        raise ValueError("out of board")
    return b


def windows():
    for y in range(N):
        for x in range(N):
            for dx,dy in DIRECTIONS:
                if not cell(x+4*dx,y+4*dy):
                    continue
                mask=sum(cell(x+i*dx,y+i*dy) for i in range(5))
                guard=cell(x-dx,y-dy) | cell(x+5*dx,y+5*dy)
                yield mask,guard


WINDOWS=tuple(windows())


def threats(a,d):
    """All current one-move wins and moves making a four *through* that move."""
    wins,attacks=0,{}
    for w,g in WINDOWS:
        if d&w or a&g:
            continue
        unfilled=w & ~a
        count=unfilled.bit_count()
        if count==1:
            wins |= unfilled
        elif count==2:
            first=unfilled & -unfilled
            second=first^unfilled
            attacks[first]=attacks.get(first,0)|second
            attacks[second]=attacks.get(second,0)|first
    return wins, attacks


def direct(a,d):
    wins=0
    for w,g in WINDOWS:
        if not (d&w or a&g):
            missing=w & ~a
            if missing.bit_count()==1:
                wins |= missing
    return wins


def solve(a,d,turns):
    """Return a forcing certificate or None. Horizon includes final exact five."""
    w,options=threats(a,d)
    if w:
        return [(next(members(w)),(0,))]
    if turns<2:
        return None
    danger=direct(d,a)
    for move,targets in sorted(options.items(),key=lambda kv:(-kv[1].bit_count(),kv[0])):
        if danger & ~move:
            continue  # defender wins immediately rather than blocking
        replies=tuple(members(targets))
        if len(replies)>1:
            return [(move,replies)]
        if turns>2:
            line=solve(a|move,d|replies[0],turns-1)
            if line is not None:
                return [(move,replies)]+line
    return None


def shortest(a,d,turns):
    for horizon in range(1, turns+1):
        line=solve(a,d,horizon)
        if line is not None:
            return line
    return None


# Deliberately separate slow geometric oracle for verifying published certificates:
# no 5-window lookup, threat ranking, depth bound, or candidate code is reused.
def ray_win(stones, last):
    x,y=xy(last)
    for dx,dy in DIRECTIONS:
        span=1
        for s in (-1,1):
            n=1
            while stones & cell(x+n*s*dx,y+n*s*dy):
                span+=1
                n+=1
        if span==5:
            return True
    return False


def ray_wins(a,d):
    return sum(m for m in members(FULL & ~(a|d)) if ray_win(a|m,m))


def verify(a,d,line):
    for i,(move,replies) in enumerate(line):
        if (a|d)&move:
            raise ValueError("witness reuses a stone")
        a |= move
        if ray_win(a,move):
            if replies!=(0,) or i+1!=len(line):
                raise ValueError("witness continued after a win")
            return
        if ray_wins(d,a):
            raise ValueError("defender has an immediate exact-five counter")
        targets=tuple(members(ray_wins(a,d)))
        if targets!=replies or not targets:
            raise ValueError("advertised winning ends differ from ray oracle")
        if len(targets)>1:
            if i+1!=len(line):
                raise ValueError("extra witness after decisive fork")
            return
        d |= targets[0]
    raise ValueError("incomplete certificate")


def encode(line):
    return [{"play":xy(m),"win_cells":([] if rs==(0,) else [xy(r) for r in rs]),
             "type":("exact_five" if rs==(0,) else "fork" if len(rs)>1 else "forced_block")}
            for m,rs in line]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_games(path):
    records=list(map(json.loads,Path(path).read_text().splitlines()))
    hdr=records[0]
    if hdr.get("rule")!="standard" or hdr.get("size")!=15:
        raise ValueError("requires a 15x15 Standard input")
    games=[]
    for r in records[1:]:
        if r["type"]!="game" or r["status"]!="won":
            raise ValueError("unexpected record; use only completed won games for this loss audit")
        opening=[list(p) for p in r['opening']]
        moves=[list(row[:2]) for row in r["moves"]]
        games.append({"id":r['id'],"candidate_color":r['candidate_color'],"winner":r['winner'],
                      "opening":opening,"moves":moves})
    return games


def analyze_game(game,turns):
    prefix=len(game['opening'])
    moves=game['opening']+game['moves']
    stones=[0,0,0]
    states=[]
    for idx,p in enumerate(moves):
        side=1+idx%2
        m=from_xy(p)
        if m&(stones[1]|stones[2]):
            raise ValueError("duplicate stone")
        if idx>=prefix and side==game['candidate_color']:
            states.append((idx+1,m,stones[side],stones[3-side]))
        stones[side]|=m
        if ray_win(stones[side],m)!=(idx==len(moves)-1 and side==game['winner']):
            raise ValueError("record contains missing terminal or win before final move")
    if game['winner']!=side:
        raise ValueError("winner mismatch")

    # Discard forced one-cell parries for the EARLY decision selection. A prior
    # exact-five threat or known loss still gets reported as such if no earlier
    # decision is found. Never use a different engine's evaluation as labels.
    early=None
    missed=None
    first_forced=None
    for ply,played,own,opp in states:
        own_now=direct(own,opp)
        opp_now=direct(opp,own)
        if missed is None:
            win=shortest(own,opp,turns)
            if win and win[0][0]!=played and not ray_win(own|played,played):
                # Different first move != missed forced WIN automatically. For
                # a decisive contrast, prove the actual move allowed a loss too.
                loss=shortest(opp,own|played,turns)
                if loss:
                    verify(own,opp,win);verify(opp,own|played,loss)
                    missed={"ply":ply,"played":xy(played),"alternative_forced_win":encode(win),
                            "played_allows_forced_loss":encode(loss)}
        if early is not None:
            if missed is not None:break
            continue
        if opp_now or own_now or ray_win(own|played,played):
            continue
        loss=shortest(opp,own|played,turns)
        if not loss:
            continue
        verify(opp,own|played,loss)
        if first_forced is None: first_forced={"ply":ply,"played":xy(played),"line":encode(loss)}
        # Try line-interfering alternatives plus own forcing counterchecks.
        # 'no VCF' is bounded and not a safety claim about other strategies.
        _, counters=threats(own,opp)
        probes=[loss[0][0]]
        for mv,rs in loss:
            probes.extend([mv,*[r for r in rs if r]])
        probes.extend(sorted(counters))
        for alt in dict.fromkeys(probes):
            if alt==played or alt&(own|opp):
                continue
            if ray_win(own|alt,alt):
                continue
            if not solve(opp,own|alt,turns):
                early={"ply":ply,"played":xy(played),"forcing_line_after_played":encode(loss),
                       "alternative":xy(alt),"alternative_label":f"no opponent continuous-four certificate within {turns} attacker turns; otherwise unknown"}
                break
    universal=None
    bait=None
    if first_forced:
        p=first_forced["ply"]
        _,m,own,opp=next(row for row in states if row[0]==p)
        escapes=[]
        cases=[]
        hist=Counter()
        for reply in members(FULL & ~(own|opp)):
            if ray_win(own|reply,reply):
                escapes.append(xy(reply))
                continue
            proof=solve(opp,own|reply,turns)
            if proof is None:
                escapes.append(xy(reply))
                continue
            verify(opp,own|reply,proof)
            cases.append([xy(reply),encode(proof)])
            hist[len(proof)]+=1
        matrix_sha=hashlib.sha256(json.dumps(cases,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        universal={"before_ply":p,"legal_replies":len(cases)+len(escapes),
                   "checked_loss_certificates":len(cases),"bounded_escapes":escapes,
                   "proof_branch_counts_by_list_length":dict(hist),"branch_matrix_sha256":matrix_sha}
        if not escapes and p>=3 and p-2>prefix:
            _,prev,own0,opp0=next(row for row in states if row[0]==p-2)
            forced=from_xy(moves[p-2])
            if (not ray_wins(own0,opp0) and not ray_wins(opp0,own0) and
                    not ray_wins(opp0,own0|prev) and ray_wins(own0|prev,opp0)==forced):
                # Independent second-order check: swapping the two squares can
                # create a reversed four. A negative direct VCF search alone
                # cannot resolve this compound attack.
                alt_board=own0|forced
                reverse=ray_wins(alt_board,opp0)
                reverse_meta=None
                if not ray_win(alt_board,forced) and reverse.bit_count()==1 and not ray_wins(opp0,alt_board):
                    after=opp0|reverse
                    legal=list(members(FULL & ~(after|alt_board)))
                    solved=0
                    for candidate_reply in legal:
                        if ray_win(alt_board|candidate_reply,candidate_reply):
                            continue
                        proof=solve(after,alt_board|candidate_reply,turns)
                        if proof:
                            verify(after,alt_board|candidate_reply,proof)
                            solved+=1
                    reverse_meta={"forced_block":xy(reverse),"legal_replies":len(legal),
                                  "verified_losses":solved}
                reverse_loss=reverse_meta and reverse_meta["legal_replies"]>0 and (
                    reverse_meta["verified_losses"]==reverse_meta["legal_replies"])
                bait={"candidate_ply":p-2,"played_four":xy(prev),"only_reply_to_own_four":xy(forced),
                      "after_that_block_every_candidate_move_loses_to_verified_line":True,
                      "occupy_reply_square_instead":xy(forced),
                      "opponent_continuous_four_certificate_found_after_alternative":bool(solve(opp0,own0|forced,turns)),
                      "alternative_compound_sweep":reverse_meta,
                      "alternative_minimax_value":"loss_proved" if reverse_loss else "unknown"}
    return {"id":game["id"],"final_ply":len(moves),"candidate_color":game["candidate_color"],
            "winner":game["winner"],"earliest_counterexample":early,
            "first_forced_loss_after_non_obligatory_candidate_move":first_forced,
            "proved_win_alternative_and_actual_loss":missed,
            "all_reply_sweep":universal,"earlier_four_bait":bait}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jsonl")
    parser.add_argument("--turns",type=int,default=7,choices=range(2,8))
    args=parser.parse_args()
    games=load_games(args.jsonl)
    print(json.dumps({"normalized_game_set_sha256":hashlib.sha256(json.dumps(games,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"rule":"standard","size":15,
         "attacker_turn_horizon":args.turns,"scope":"line-forcing exact-five wins only; absence means unknown outside horizon or non-forcing strategy",
         "games":[analyze_game(g,args.turns) for g in games]},indent=2))


if __name__=="__main__":
    main()
