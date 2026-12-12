#!/usr/bin/env python3
"""Generate the frozen Standard opening split without running or evaluating an engine."""
from hashlib import sha256
import itertools
import json
from pathlib import Path

SEED = 'ezenacademy0/gomoku/standard-pairs/v1'
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))
REGION = tuple(itertools.product(range(4, 11), repeat=2))
NEIGHBORS = {a: frozenset(b for b in REGION if max(abs(i-j) for i, j in zip(a, b)) == 1)
             for a in REGION}
WINDOWS = {a: frozenset(tuple((a[0]+i*dx, a[1]+i*dy) for i in range(-n, 5-n))
                         for n in range(5) for dx, dy in DIRECTIONS) for a in REGION}


def propose(n):
    salt = sha256(f'{SEED}/{n}'.encode('ascii')).digest()
    moves = [(7, 7)]
    frontier = set(NEIGHBORS[moves[0]])
    for i in range(7):
        pool = sorted(frontier)
        point = pool[int.from_bytes(salt[i*4:i*4+4], 'big') % len(pool)]
        moves.append(point)
        frontier.update(NEIGHBORS[point])
        frontier.difference_update(moves)
    return moves


def signature(moves):
    """Final board modulo translations and D4, ignoring order within a color."""
    variants = []
    for flip, sx, sy in itertools.product((0, 1), (-1, 1), (-1, 1)):
        points = [(sx*p[flip], sy*p[1-flip], i % 2) for i, p in enumerate(moves)]
        x0, y0 = min(p[0] for p in points), min(p[1] for p in points)
        variants.append(tuple(sorted((x-x0, y-y0, c) for x, y, c in points)))
    return min(variants)


def features(moves):
    groups = [set(moves[c::2]) for c in (0, 1)]
    hist = [[0]*6 for _ in range(2)]
    for window in set().union(*(WINDOWS[a] for a in moves)):
        b, w = (len(stones.intersection(window)) for stones in groups)
        if not (b and w):
            hist[int(bool(w))][b+w] += 1
    return hist


def eligible(moves):
    a, b = features(moves)
    return a == b and a[2] >= 3 and sum(a[3:]) == 0


def opening_sets():
    used = set()
    index = 0
    for label, count in [('smoke', 2), ('holdout', 5)]:
        entries = []
        while len(entries) < count:
            moves = propose(index)
            index += 1
            if not eligible(moves):
                continue
            key = signature(moves)
            swap = signature(moves[1:] + moves[:1])
            if key == swap or key in used or swap in used:
                continue
            used.update((key, swap))
            entries.append({'id': f'{label}-{index-1:05d}', 'moves': [list(p) for p in moves]})
        yield label, {'rule': 'standard', 'size': 15, 'openings': entries}


def encode(data):
    return (json.dumps(data, separators=(',', ':'), sort_keys=True) + '\n').encode('ascii')


if __name__ == '__main__':
    for label, data in opening_sets():
        path = Path(__file__).resolve().parents[1] / 'openings' / f'standard-{label}.json'
        content = encode(data)
        if path.exists() and path.read_bytes() != content:
            raise SystemExit(f"Refusing to overwrite a changed split: {path}")
        path.write_bytes(content)
        print(label, sha256(content).hexdigest())
