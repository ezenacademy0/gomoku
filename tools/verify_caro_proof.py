#!/usr/bin/env python3
"""Independent certificate checker for bounded 15x15 Caro forcing lines.

No C++ or v1 imports and no threat/parry generator. Each branch omitted by
the producer is replayed as a legal defender turn with a new full-board
winning-cell calculation. Coordinates in a certificate are x + 15*y.
"""
import argparse
import json
from pathlib import Path

N, S, MAX_PLY = 15, 17, 9
P = tuple(1 << ((p // N)*S + p % N) for p in range(N*N))
ALL = sum(P)
INDEX = {b:p for p, b in enumerate(P)}
AXES = (1, S, S+1, S-1)
STARTS = {d: ALL & (ALL >> d) & (ALL >> (2*d)) & (ALL >> (3*d)) & (ALL >> (4*d))
          for d in AXES}


def check(condition, why):
    if not condition:
        raise ValueError(why)


def bit(p):
    check(type(p) is int and 0 <= p < len(P), "point outside the board")
    return P[p]


def as_id(xy):
    check(type(xy) is list and len(xy) == 2 and
          all(type(i) is int and 0 <= i < N for i in xy), "invalid xy")
    return xy[0] + N*xy[1]


def bits(mask):
    while mask:
        p = mask & -mask
        yield p
        mask ^= p


def winning(own, enemy):
    """Compute every legal immediate win in parallel, using padded bitplanes."""
    result = 0
    for d in AXES:
        # Align each possible exact five to its first square. Require no
        # friendly extension and do not mistake an edge for an enemy cap.
        live = STARTS[d] & ~((own << d) | (own >> (5*d))
                             | ((enemy << d) & (enemy >> (5*d))))
        b, c, e, f = own >> d, own >> (2*d), own >> (3*d), own >> (4*d)
        ab, ef = own & b, e & f
        result |= ((live & b & c & ef) |
                   ((live & own & c & ef) << d) |
                   ((live & ab & ef) << (2*d)) |
                   ((live & ab & c & f) << (3*d)) |
                   ((live & ab & c & e) << (4*d)))
    return result & ALL & ~(own | enemy)


def position(moves):
    check(type(moves) is list and len(moves) < len(P), "bad or full history")
    own = enemy = 0
    for xy in moves:
        p = bit(as_id(xy))
        check(not p & (own | enemy), "repeated point")
        check(not p & winning(own, enemy), "terminal history")
        own, enemy = enemy, own | p
    return own, enemy


def verify(moves, tree, *, max_plies=MAX_PLY):
    """Accept only an actual forcing tree. Return its worst-case ply bound."""
    check(type(max_plies) is int and 1 <= max_plies <= MAX_PLY, "bad ply bound")
    stats = dict(nodes=0, replies=0, immediate_replies=0, continued_replies=0)

    def visit(own, enemy, node, left):
        check(left >= 1, "certificate depth exceeded")
        check(type(node) is list and len(node) == 2, "bad attack node")
        attack, branches = node
        stone = bit(attack)
        check(not stone & (own | enemy), "illegal attack")
        check(type(branches) is list and len(branches) <= 2, "bad continuation list")
        stats["nodes"] += 1
        if stone & winning(own, enemy):
            check(not branches, "continued past win")
            return 1
        check(left >= 3, "nonterminal attack at horizon")
        us = own | stone
        replies = ALL & ~(us | enemy)
        check(replies and winning(us, enemy), "no immediate threat")
        check(not winning(enemy, us), "defender can win now")
        follow = {}
        for item in branches:
            check(type(item) is list and len(item) == 2, "bad defense entry")
            k, child = item
            reply = bit(k)
            check(reply & replies and reply not in follow, "illegal or duplicate defense")
            follow[reply] = child

        worst = 3
        for reply in bits(replies):
            stats["replies"] += 1
            them = enemy | reply
            if winning(us, them):
                check(reply not in follow, "extra non-parry continuation")
                stats["immediate_replies"] += 1
            else:
                check(reply in follow, f"missing legal defense {INDEX[reply]}")
                stats["continued_replies"] += 1
                worst = max(worst, 2 + visit(us, them, follow[reply], left - 2))
        return worst

    length = visit(*position(moves), tree, max_plies)
    return {**stats, "plies":length, "point":tree[0]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON object with moves and proof")
    record = json.loads(parser.parse_args().input.read_text())
    print(json.dumps(verify(record["moves"], record["proof"]), indent=2))
