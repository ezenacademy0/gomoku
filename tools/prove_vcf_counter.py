#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Host-only fixed-move Renju witness; neither an engine test nor a tournament."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import renju_trace as trace

PINS = {
    "renju_trace.py":"92f79598921ff0e56797f07c33ce2064574554ffd0256f04d5ccd8c126367210",
    "renju_referee.py":"f47e0120d69bb1bb7e5adf153990842d0c329e9c0572cd17b83cc8082de40e58",
    "verify_rapfi.py":"f42158798ac64435b861d48e4afc9d01f6934f4e99afbf1fdb86aa1fc9ca6710",
}
ROOT = ((7,7),(3,7),(8,3),(8,4),(5,8),(8,5),(6,8),(8,6),(7,8),
        (0,0),(9,8),(0,3),(10,8),(0,6),(4,7),(1,12),(5,7),(13,13))
CONTROL = { (9,8):(10,13), (10,8):(14,10) }
ATTACK, COUNTER, GAP = (6,7),(8,7),(8,8)
ENDS = ((4,8),(9,8))
CELLS = tuple((x,y) for y in range(15) for x in range(15))
BLACK, WHITE = 1, 2


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def pack(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def digest(obj):
    return sha256(pack(obj)).hexdigest()


def transform(p, i):
    x,y = p
    need(type(i) is int and 0<=i<8, "invalid orientation")
    if i&1:
        x,y = y,x
    if i&2:
        x = 14-x
    if i&4:
        y = 14-y
    return x,y


def lengths(own, p):
    """Count through a hypothetical placement, without capping distant runs at five."""
    out = []
    for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
        n = 1
        for step in (1,-1):
            k = step
            while (p[0]+k*dx,p[1]+k*dy) in own:
                n += 1
                k += step
        out.append(n)
    return sorted(out)


def adjudicate(board, p, side):
    need(p in trace.windows.CELLS and p not in board[1] and p not in board[2], "bad vacancy")
    label, _ = trace.agree(board,p,side)  # span, recursive windows, padded regex
    runs = lengths(board[side],p)
    if side==WHITE:
        allowed = {"win"} if max(runs)>=5 else {"legal"}
    elif 5 in runs:
        allowed = {"win"}                # exact five before all simultaneous fouls
    elif max(runs)>5:
        allowed = {"overline"}
    else:
        allowed = {"legal","double_three","double_four"}
    need(label in allowed, "host disagrees with lengths")
    return label


def with_stone(board, p, side):
    # Called only for a placement already classified as legal and nonterminal.
    return {**board,side:board[side] | {p}}


def winners(board, side, order):
    """Immediate wins by geometry, not inferred from the number of fours."""
    values = []
    for p in order:
        if p in board[1] or p in board[2]:
            continue
        runs = lengths(board[side],p)
        if (5 in runs if side==BLACK else max(runs)>=5):
            need(adjudicate(board,p,side)=="win", "winner not accepted")
            values.append(p)
    return values


def prove(control, i):
    def t(p):
        return transform(p,i)

    root = tuple(CONTROL.get(p,p) if control else p for p in ROOT)
    attack, counter, gap = map(t,(ATTACK,COUNTER,GAP))
    order = tuple(map(t,CELLS))
    back = dict(zip(order,CELLS))
    need(len(back)==225 and len(root)==18, "bad transform or root")
    first = [list(t(p)) for p in root]+[list(attack)]
    pos = trace.Position(first)  # requires legal, nonterminal center-first prefixes
    b19 = pos.stones
    need(winners(b19,BLACK,order)==[counter], "not a unique Black threat")
    refuted = []
    for p in order:
        if p in b19[1] or p in b19[2]:
            continue
        need(adjudicate(b19,p,WHITE)=="legal", "White has a direct counterwin")
        if p!=counter:
            b = with_stone(b19,p,WHITE)
            need(adjudicate(b,counter,BLACK)=="win", "White alternate survives")
            refuted.append(p)
    need(len(refuted)==205, "missing White reply")
    b20 = with_stone(b19,counter,WHITE)
    need(winners(b20,WHITE,order)==[gap], "not a unique White threat")

    labels, black_wins, holds, doomed = {}, [], [], []
    for p in order:
        if p in b20[1] or p in b20[2]:
            continue
        label = labels[p] = adjudicate(b20,p,BLACK)
        if label=="win":
            black_wins.append(p)
        elif label=="legal":
            b = with_stone(b20,p,BLACK)
            if p!=gap:
                need(adjudicate(b,gap,WHITE)=="win", "alternate Black escape")
                doomed.append(p)
            elif not winners(b,WHITE,order):
                holds.append(p)
    need(len(labels)==205, "missing Black reply")
    need(not black_wins, "Black counterwin refutes forced defence")
    need(holds==([gap] if control else []), "defensive replies differ")
    need(labels[gap]==("legal" if control else "overline"), "key move classification")
    need(doomed and len(doomed)+len(holds)==Counter(labels.values())["legal"], "unresolved reply")

    # Prove that the control's sole block wins, not just that it has no immediate loss.
    follow = 0
    if control:
        b21 = with_stone(b20,gap,BLACK)
        ends = list(map(t,ENDS))
        need(winners(b21,BLACK,order)==ends, "control endpoints differ")
        for p in order:
            if p in b21[1] or p in b21[2]:
                continue
            need(adjudicate(b21,p,WHITE)=="legal", "control White win")
            b = with_stone(b21,p,WHITE)
            witness = ends[1] if p==ends[0] else ends[0]
            need(adjudicate(b,witness,BLACK)=="win", "control endpoint fails")
            follow += 1
        need(follow==204, "missing control reply")

    # A forbidden B21 is only a queried counterfactual, not an accepted game move.
    terminal_claims = dict(
        other_white20=dict(count=len(refuted),winner=BLACK,ply=21,move=counter),
        legal_nonblocking_black21=dict(count=len(doomed),winner=WHITE,ply=22,move=gap),
        after_legal_block21=(dict(white_replies=follow,winner=BLACK,ply=23,play=ends[0],
                                  if_occupied_play=ends[1]) if control else None))
    return dict(case="control" if control else "foul",d4=i,history19_sha256=digest(first),
                prefix18=first[:-1],b19=attack,w20=counter,b21=gap,b21_legal=labels[gap]=="legal",
                terminal_claims=terminal_claims,gap_status=labels[gap],
                gap_runs=lengths(b20[BLACK],gap),white_replies=len(refuted)+1,white_holds=[counter],
                black_replies=len(labels),black_counts=Counter(labels.values()),
                black_immediate_wins=black_wins,black_nonwinning_holds=holds,
                black_legal_losing_replies=len(doomed),control_white_replies=follow,
                black_fouls=[[p,label] for p,label in labels.items() if label not in ("win","legal")],
                normalized_black_labels_sha256=digest([[back[p],v] for p,v in labels.items()]),
                black_to_move_after_counter_distance=3 if control else -2,
                fixed_attack_distance=5 if control else -4)


def run():
    actual = {}
    for module in (trace, trace.span, trace.windows):
        p = Path(module.__file__)
        actual[p.name] = sha256(p.read_bytes()).hexdigest()
    need(actual==PINS, "referee source pin")
    rows = []
    for control in (False,True):
        family = [prove(control,i) for i in range(8)]
        need(len({r["normalized_black_labels_sha256"] for r in family})==1, "D4 classification drift")
        need(len({r["history19_sha256"] for r in family})==8, "repeated transform")
        rows += family
    return dict(format="renju-vcf-counter-host-v1",qualification=False,games=0,
                engine_invocations=0,rule="renju-ordinary-placements",referees=actual,rows=rows)


if __name__=="__main__":
    try:
        print(pack(run()).decode(),end="")
    except (ValueError,TypeError,KeyError,OSError,RecursionError) as exc:
        print("Counter witness refused:",exc,file=sys.stderr)
        sys.exit(2)
