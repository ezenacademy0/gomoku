#!/usr/bin/env python3
"""Independent proof and optional Rapfi PBrain regression; no network or third-party packages.

RIF sections 3 and 9: https://www.renju.net/rifrules/ . This checks ordinary
Renju placements, not a negotiated opening. Coordinates are zero-based (x, y).
The finite strategy intentionally over-approximates Black's defensive replies.
"""
import argparse
import json
import re
import subprocess
from pathlib import Path
from threading import Timer

SIDE = 15
EMPTY_BOARD = frozenset((x, y) for x in range(SIDE) for y in range(SIDE))
AXES = ((1, 0), (0, 1), (1, 1), (1, -1))
MOVES = ((7, 7), (10, 5), (6, 7), (8, 5), (10, 7), (8, 6), (10, 8),
         (9, 6), (10, 9), (0, 0), (4, 7), (10, 10), (11, 5), (2, 13), (12, 4))
WIN = (8, 7)
# Same final stones. Let the horizontal attack occur only after White has
# blocked the original vertical one: no fallback reconstruction needed.
FRESH = MOVES[:10] + (MOVES[12], MOVES[11], MOVES[14], MOVES[13], MOVES[10])


def require(condition, *why):
    if not condition:
        raise AssertionError(why)


def step(p, direction, k):
    return p[0] + direction[0]*k, p[1] + direction[1]*k


def span(stones, p, direction):
    lo, hi = -1, 1
    while step(p, direction, lo) in stones:
        lo -= 1
    while step(p, direction, hi) in stones:
        hi += 1
    return frozenset(step(p, direction, i) for i in range(lo+1, hi))


def longest(stones, p):
    return max(len(span(stones, p, d)) for d in AXES)


def nearby(stones, enemy, p, d, radius):
    for k in range(-radius, radius+1):
        q = step(p, d, k)
        if q in EMPTY_BOARD and q not in stones and q not in enemy:
            yield q


def black_patterns(black, white, p):
    """Return fours and an upper bound on real threes made by p.

    A single straight four has two endpoints, but only one set of four
    supporting stones. A three must be able to grow into a straight four.
    Ignoring extension fouls here can only *overcount* threes; a count below
    two certifies legality without recursively testing hypothetical moves.
    """
    stones = black | {p}
    fours, threes = set(), set()
    for d in AXES:
        for q in nearby(stones, white, p, d, 4):
            future = stones | {q}
            line = span(future, q, d)
            if p not in line:
                continue
            if len(line) == 5:
                fours.add(line-{q})
            elif len(line) == 4:
                ends = {step(z, d, k) for z in line for k in (-1, 1)} - line
                if len(ends) == 2 and all(e in EMPTY_BOARD - future - white
                                          and len(span(future | {e}, e, d)) == 5
                                          for e in ends):
                    threes.add(line-{q})
    return fours, threes


def black_move(black, white, p):
    """Sufficient legality certificate for the specific non-winning moves here."""
    require(p in EMPTY_BOARD - black - white, p)
    require(longest(black | {p}, p) < 5, 'earlier win or overline', p)
    fours, threes = black_patterns(black, white, p)
    require(len(fours) <= 1 and len(threes) <= 1, 'not certified legal', p, fours, threes)
    return black | {p}


def start(moves):
    black = white = frozenset()
    for i, p in enumerate(moves):
        require(p in EMPTY_BOARD - black - white, p)
        if i % 2 == 0:
            black = black_move(black, white, p)
        else:
            require(longest(white | {p}, p) < 5, 'early white win', p)
            white = white | {p}
    return black, white


def wins(stones, other, *, exact=False):
    # Every winning placement has four adjacent or near-adjacent stones on
    # its completed row. Scanning all empty cells keeps this independent of Rapfi.
    return {p for p in EMPTY_BOARD - stones - other
            if any((len(span(stones | {p}, p, d)) == 5 if exact
                    else len(span(stones | {p}, p, d)) >= 5) for d in AXES)}


def new_wins(stones, other, p):
    """All winning extensions on any line through the last placement p."""
    out = set()
    for d in AXES:
        for q in nearby(stones, other, p, d, 4):
            line = span(stones | {q}, q, d)
            if p in line and len(line) >= 5:
                out.add(q)
    return out


def prove():
    black, white = start(MOVES)
    require((black, white) == start(FRESH))
    require(not wins(black, white) and not wins(white, black))
    require(len(black_patterns(black, white, WIN)[0]) == 2, 'not a black double-four')
    # Prove loss after every other first White move, not just the moves
    # Rapfi happened to return. No White counter-win can preempt the threats.
    losing = 0
    for w in EMPTY_BOARD - black - white - {WIN}:
        us = white | {w}
        require(not new_wins(us, black, w), 'white counter-check', w)
        if w in {(3, 7), (5, 7)}:
            them = black_move(black, us, (9, 7))
            require(WIN in wins(them, us, exact=True))
            # Every other White reply loses to immediate exact five at WIN.
            us |= {WIN}
            require(not new_wins(us, them, WIN), 'white counter-check after block', w)
            them = black_move(them, us, (10, 6))
            endpoints = {(8, 8), (13, 3)}
        else:
            them = black_move(black, us, (5, 7))
            endpoints = {(3, 7), WIN}
        for e in endpoints:
            require(e in EMPTY_BOARD - us - them and
                    any(len(span(them | {e}, e, d)) == 5 for d in AXES), w, e)
        losing += 1
    # Prove White's win even if Black could play forbidden points, and even
    # if a Black overline were a win. For each possible Black reply, White
    # has a straight four (or must first parry a one-time horizontal threat).
    parries = {(3, 7): (5, 7), (5, 7): (3, 7)}
    counters = ((8, 4), (8, 8), (11, 4), (7, 8))
    replies = [0, 0]

    def white_strategy(them, us, stage):
        require(not wins(them, us))
        for b in EMPTY_BOARD - them - us:
            replies[stage] += 1
            after = them | {b}
            threats = new_wins(after, us, b)
            if threats:
                require(stage == 0 and b in parries and threats == {parries[b]}, b, threats)
                white_strategy(after, us | {parries[b]}, 1)
            else:
                require(any(w not in after and w not in us and
                            len(new_wins(us | {w}, after, w)) >= 2 for w in counters),
                        'fork missing', b, stage)
    white_strategy(black, white | {WIN}, 0)
    require(losing == 209 and replies == [209, 414], losing, replies)
    return {'unique_white_win': WIN, 'win_within_plies': 7, 'other_first_moves_lost': losing,
            'black_replies_checked': replies, 'stone_count': len(MOVES)}


def transform(p, i):
    x, y = p
    if i >= 4:
        x = SIDE-1-x
    for _ in range(i%4):
        x, y = SIDE-1-y, x
    return x, y


def check_engine(path, config):
    args = [str(Path(path).resolve())]
    cwd = str(Path(path).resolve().parent)
    if config:
        args += ['--config', str(Path(config).resolve())]
        cwd = str(Path(config).resolve().parent)
    results = {}
    for order, moves in [('stale', MOVES), ('fresh', FRESH)]:
        chosen = []
        for i in range(8):
            board = [transform(p, i) for p in moves]
            req = ('START 15\nINFO RULE 4\nINFO THREAD_NUM 1\nINFO MAX_DEPTH 12\n'
                   'INFO TIMEOUT_TURN 20000\nBOARD\n'
                   + ''.join(f'{x},{y},{2-j%2}\n' for j, (x, y) in enumerate(board))
                   + 'DONE\n')
            # A fresh instance per fixture avoids TT/history leakage.
            proc = subprocess.Popen(args, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, encoding='utf-8')
            watchdog = Timer(35, proc.kill)
            watchdog.start()
            try:
                proc.stdin.write(req)
                proc.stdin.flush()
                for reply in proc.stdout:
                    require(not reply.startswith(('ERROR', 'UNKNOWN')), reply)
                    if re.fullmatch(r'\d+,\d+\s*', reply):
                        chosen.append(tuple(map(int, reply.strip().split(','))))
                        break
                else:
                    raise RuntimeError('Rapfi exited without a move')
                proc.stdin.write('END\n')
                proc.stdin.flush()
                require(proc.wait(timeout=10) == 0, 'Rapfi exit')
            finally:
                watchdog.cancel()
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                proc.stdin.close()
                proc.stdout.close()
        results[order] = {'moves': chosen,
                          'correct': sum(p == transform(WIN, i) for i, p in enumerate(chosen))}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base')
    parser.add_argument('--candidate')
    parser.add_argument('--config')
    args = parser.parse_args()
    result = {'proof': prove()}
    for key in ('base', 'candidate'):
        if getattr(args, key):
            result[key] = check_engine(getattr(args, key), args.config)
    print(json.dumps(result, indent=2))
    if args.candidate:
        require(all(v['correct'] == 8 for v in result['candidate'].values()),
                'candidate missed a known win')


if __name__ == '__main__':
    main()
