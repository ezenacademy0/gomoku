#!/usr/bin/env python3
"""Generate an engine-blind quiet-threat diagnostic stream from a new grammar.

No recorded board, prior case or engine is an input. Four families each use
12 distinct boards, with alternating side and sparse/dense strata. Counts
are 16..29 or 42..47 to separate them from the prior 30..39-stone fixtures.
"""
from pathlib import Path
import argparse
import json
import random

SIZE = 15
GRID = frozenset((x, y) for x in range(SIZE) for y in range(SIZE))
AXES = ((1, 0), (0, 1), (1, 1), (1, -1))
SEED = 0x703785A913B
FAMILIES = ('cross', 'fork', 'split', 'overline')


def step(p, d, n):
    return p[0] + d[0] * n, p[1] + d[1] * n


def index(p):
    return p[1] * SIZE + p[0]


def require(ok, message):
    if not ok:
        raise ValueError(message)


SEGMENTS = tuple(frozenset(step(p, d, k) for k in range(5))
                 for p in sorted(GRID) for d in AXES if step(p, d, 4) in GRID)
THROUGH = {p: tuple(s for s in SEGMENTS if p in s) for p in GRID}


def wins(stones, p, exact):
    for d in AXES:
        length = 1
        for sign in (-1, 1):
            q = step(p, d, sign)
            while q in stones:
                length += 1
                q = step(q, d, sign)
        if length == 5 or (not exact and length > 5):
            return True
    return False


def key(record):
    seq = list(map(tuple, record['history']))
    def transform(p, k):
        x, y = p
        if k >= 4:
            x = SIZE - 1 - x
        for _ in range(k % 4):
            x, y = SIZE - 1 - y, x
        return x, y
    return min(tuple(tuple(sorted(transform(p, k) for p in seq[c::2]))
                     for c in (first, 1-first)) for first in (0, 1) for k in range(8))


def segment(anchor, axis, length, at):
    return [step(anchor, axis, i - at) for i in range(length)]


def straight(rng, pivot, axis):
    """A straight four with two distinct empty ends after the fork stone."""
    pivot_at, fork_at = rng.sample(range(1, 5), 2)
    cells = segment(pivot, axis, 6, pivot_at)
    return set(cells[1:5]) - {pivot, cells[fork_at]}, (cells[fork_at], cells[0], cells[5])


def split(rng, attack, axis):
    """Two nonparallel exact-five threats meeting at a single future fork."""
    a, f, e1 = rng.sample(range(5), 3)
    first = segment(attack, axis, 5, a)
    fork = first[f]
    axis2 = rng.choice([d for d in AXES if d != axis])
    f2, e2 = rng.sample(range(5), 2)
    second = segment(fork, axis2, 5, f2)
    own = set(first + second) - {attack, fork, first[e1], second[e2]}
    return own, (fork, first[e1], second[e2])


def arm(rng, root, axis, family):
    if family == 'direct':
        return straight(rng, root, axis)
    length = 6 if family == 'overline' else 5
    if length == 6:
        # Both gaps are internal. Filling the second produces an overline,
        # not an exact-five threat; verify this separately below.
        ai, qi = rng.sample(range(1, 5), 2)
        ri = rng.choice([i for i in range(6) if i not in (ai, qi)])
    else:
        ri = rng.choice((1, 2, 3))
        ai, qi = rng.sample([i for i in range(5) if i != ri], 2)
    row = segment(root, axis, length, ri)
    attack, block = row[ai], row[qi]
    own = set(row) - {root, attack, block}
    other = rng.choice([d for d in AXES if d != axis])
    extra, end = (split if family == 'split' else straight)(rng, attack, other)
    return own | extra, (attack, block, *end)


def inspect(record, replay=False):
    history = list(map(tuple, record['history']))
    side = len(history) % 2
    ours, enemy = set(history[side::2]), set(history[1-side::2])
    root = tuple(record['target'])
    plans = [list(map(tuple, arm)) for arm in record['arms']]
    exact = record['family'] != 'overline'
    require(len(history) in (*range(16, 30), *range(42, 48)), 'bad stratum')
    require(set(history) <= GRID and len(set(history)) == len(history), 'history')
    require(record['side'] == ('white' if side else 'black'), 'side')
    require(root in GRID - set(history), 'root')
    require(len(plans) == 2 and set(plans[0]).isdisjoint(plans[1]), 'coupled plans')
    require(all(len(w & enemy) <= 2 for w in SEGMENTS), 'counter-four')
    # These strong prefix conditions rule out a hidden overline as well as
    # an exact-five termination at any earlier point in either rule.
    for stones in (ours, ours | {root}):
        require(all(len(w & stones) <= 3 or w & enemy for w in SEGMENTS), 'not quiet')
    for plan in plans:
        require(len(plan) in (3, 5) and len(set(plan)) == len(plan), 'shape')
        require(set(plan) <= GRID - ours - enemy - {root}, 'occupied')
        stones = ours | {root}
        if len(plan) == 5:
            attack, block = plan[:2]
            stones |= {attack}
            require(wins(stones, block, exact), 'not forcing')
            if not exact:
                require(not wins(stones, block, True), 'not a pure overline')
            require(all(len(w & enemy) <= 1 for w in THROUGH[block]), 'new counter-four')
        fork, x, y = plan[-3:]
        require(wins(stones | {fork}, x, exact) and wins(stones | {fork}, y, exact), 'fork')
    if not replay:
        return 0
    count = 0
    for defense in sorted(GRID - ours - enemy - {root}):
        their = enemy | {defense}
        require(all(len(w & their) < 4 for w in THROUGH[defense]), 'first check')
        plan = next(line for line in plans if defense not in line)
        actual = ours | {root}
        if len(plan) == 5:
            a, q = plan[:2]
            actual |= {a}
            require(wins(actual, q, exact), 'forced response gone')
            their |= {q}
            require(all(len(w & their) < 4 for w in THROUGH[q]), 'countercheck')
        f, x, y = plan[-3:]
        require(wins(actual | {f}, x, exact) and wins(actual | {f}, y, exact), 'missing fork')
        count += 1
    return count


def propose(rng, family, i):
    root = rng.randint(4, 10), rng.randint(4, 10)
    directions = rng.sample(AXES, 2)
    flavors = {'cross': ('cross', 'cross'), 'fork': ('direct', 'cross'),
               'split': ('split', 'cross'), 'overline': ('overline', 'overline')}[family]
    shapes = [arm(rng, root, d, t) for d, t in zip(directions, flavors)]
    own = shapes[0][0] | shapes[1][0]
    plans = [shape[1] for shape in shapes]
    reserved = {root, *plans[0], *plans[1]}
    if (len(reserved) != 1 + sum(map(len, plans)) or own & reserved
            or not (own | reserved) <= GRID):
        return None
    n = rng.randrange(21, 24) if i // 2 % 2 else rng.randrange(max(8, len(own)), 15)
    own.update(rng.sample(sorted(GRID - own - reserved), n - len(own)))
    forced = set()
    for before in (own, own | {root}):
        for w in SEGMENTS:
            have = len(w & before)
            if have == 5:
                return None
            if have == 4:
                forced |= w - before
    if forced & (own | reserved):
        return None
    blocks = {arm[1] for arm in plans if len(arm) == 5}
    available = sorted(GRID - own - forced - reserved)
    rng.shuffle(available)
    enemy = set()
    for p in sorted(forced) + available:
        if any(len(w & enemy) >= (1 if w & blocks else 2) for w in THROUGH[p]):
            if p in forced:
                return None
            continue
        enemy.add(p)
        if len(enemy) == n + i % 2:
            break
    if len(enemy) != n + i % 2 or not forced <= enemy:
        return None
    black, white = (sorted(enemy), sorted(own)) if i % 2 else (sorted(own), sorted(enemy))
    rng.shuffle(black)
    rng.shuffle(white)
    history = [point for pair in zip(black, white) for point in pair]
    if i % 2:
        history.append(black[-1])
    case = dict(family=family, side='white' if i % 2 else 'black',
                target=root, history=history, arms=plans)
    try:
        inspect(case)
    except ValueError:
        return None
    return case


def generate():
    rng = random.Random(SEED)
    cases = []
    seen = set()
    for family in FAMILIES:
        i = 0
        for _ in range(50000):
            record = propose(rng, family, i)
            if not record:
                continue
            canonical = key(record)
            if canonical in seen:
                continue
            seen.add(canonical)
            cases.append(record)
            i += 1
            if i == 12:
                break
        require(i == 12, 'insufficient independently certified positions in ' + family)
    return dict(generator='quiet-corridors-v1', seed=SEED, cases=cases)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--verify', type=Path)
    ap.add_argument('--emit', action='store_true', help='paired Standard/Freestyle C++ checker inputs')
    args = ap.parse_args()
    manifest = generate()
    if not args.verify:
        require(not args.emit, 'freeze the manifest before emitting checker inputs')
        print(json.dumps(manifest, separators=(',', ':')))
        return
    data = json.loads(args.verify.read_text())
    require(data == json.loads(json.dumps(manifest)), 'different fixture stream')
    checks = sum(inspect(c, replay=True) for c in data['cases'])
    if args.emit:
        for i, c in enumerate(data['cases']):
            for rule in (1, 0):
                count = len(c['history'])
                print(i, rule, index(c['target']), count, *map(index, c['history']))
    else:
        print('Verified', len(data['cases']), 'cases and', checks, 'initial defenses')


if __name__ == '__main__':
    main()
