#!/usr/bin/env python3
"""Construct exact-five witnesses independently of Rapfi and recorded games.

The first valid cases for a fixed seed are retained *without consulting any
engine*. The generator and verifier use only the Python standard library.
A certified target is not necessarily unique. Store the cases before A/B.
"""
import argparse
import json
import random
from pathlib import Path

SIZE = 15
GRID = frozenset((x, y) for y in range(SIZE) for x in range(SIZE))
AXES = ((1, 0), (0, 1), (1, 1), (1, -1))
CARDINAL = ((1, 0), (0, 1), (-1, 0), (0, -1))
SEED = 0x56466F7572


def step(p, d, k=1):
    return p[0] + k * d[0], p[1] + k * d[1]


WINDOWS = tuple(frozenset(step(p, d, i) for i in range(5))
                for p in sorted(GRID) for d in AXES if step(p, d, 4) in GRID)
THROUGH = {p: tuple(w for w in WINDOWS if p in w) for p in GRID}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def five(stones, p):
    """Count whole contiguous runs, including both exterior cells."""
    for d in AXES:
        n = 1
        for sign in (-1, 1):
            q = step(p, d, sign)
            while q in stones:
                n += 1
                q = step(q, d, sign)
        if n == 5:
            return True
    return False


def transform(p, k):
    x, y = p
    if k >= 4:
        x = SIZE - 1 - x
    for _ in range(k % 4):
        x, y = SIZE - 1 - y, x
    return x, y


def fingerprint(case):
    """Identify equivalent boards even when the two colors are interchanged."""
    seq = [tuple(p) for p in case['history']]
    color = len(seq) % 2
    return min(tuple(tuple(sorted(transform(p, k) for p in seq[s::2]))
                     for s in (color, 1-color)) for k in range(8))


def verify(case):
    """An independent <=7-ply certificate for one quiet preparatory move.

    Before the root, every five-window contains at most two defenders.
    After a single defense, they can neither win nor make a four. The two
    witness sets are disjoint, so at least one remains untouched. The attack
    then forces a block, or the attacker's next move wins immediately.
    At most one *initial* defender in any window through that block means
    no counter-four even after an arbitrary defense and the forced block.
    A fork with two exact completions then survives every last reply.
    """
    seq = [tuple(p) for p in case['history']]
    root = tuple(case['target'])
    lines = [[tuple(q) for q in line] for line in case['witnesses']]
    us, them = set(seq[len(seq) % 2::2]), set(seq[1 - (len(seq) % 2)::2])
    require(len(seq) >= 30 and len(set(seq)) == len(seq) and set(seq) <= GRID, 'illegal history')
    require(root in GRID - set(seq), 'illegal target')
    require(case['side'] == ('white' if len(seq) % 2 else 'black'), 'wrong side')
    require(len(lines) == 2 and all(len(line) == len(set(line)) == 5 for line in lines), 'shape')
    require(set(lines[0]).isdisjoint(lines[1]), 'overlapping witnesses')
    require(all(len(w & them) <= 2 for w in WINDOWS), 'possible counter-four')
    # No monochromatic five in the final prefix implies none in any earlier
    # prefix. Reject every unblocked four, even if extending it would overline.
    for own in (us, us | {root}):
        require(all(len(w & own) < 4 or w & them for w in WINDOWS), 'not a quiet setup')
    for line in lines:
        attack, block, fork, x, y = line
        require(set(line) <= GRID - us - them - {root}, 'occupied witness')
        require(all(len(w & them) <= 1 for w in THROUGH[block]), 'possible checking block')
        stones = us | {root, attack}
        require(five(stones, block), 'block not forced')
        require(five(stones | {fork}, x) and five(stones | {fork}, y), 'missed fork')
    return 7


def replay_first_defenses(case):
    """Check the actual first defense, block and both exact completions.

    Neither the engine nor its pressure mask participates. Unplayed opponent
    alternatives to an immediate block lose at the required exact-five point.
    """
    verify(case)
    seq = [tuple(p) for p in case['history']]
    root = tuple(case['target'])
    us = set(seq[len(seq) % 2::2]) | {root}
    them = set(seq[1 - (len(seq) % 2)::2])
    arms = [[tuple(q) for q in line] for line in case['witnesses']]
    checked = 0
    for defense in sorted(GRID - us - them):
        enemy = them | {defense}
        require(all(len(w & enemy) < 4 for w in THROUGH[defense]), 'checking first move')
        for line in arms:
            if defense in line:
                continue
            attack, block, fork, x, y = line
            after = us | {attack}
            require(block not in enemy and five(after, block), 'failed replay of forced block')
            enemy2 = enemy | {block}
            require(all(len(w & enemy2) < 4 for w in THROUGH[block]), 'counter-four')
            require({x, y, fork}.isdisjoint(enemy2), 'fork occupied')
            require(five(after | {fork}, x) and five(after | {fork}, y), 'no fork')
            checked += 1
            break
        else:
            raise ValueError('all witnesses blocked')
    return checked


def arm(root, axis, cross):
    """Independent combinatorial motif; no engine code or recorded coordinates."""
    a = step(root, axis, 3)
    own = {step(root, axis, 2), step(root, axis, 4), step(a, cross, -1), step(a, cross, 2)}
    line = (a, step(root, axis), step(a, cross), step(a, cross, -2), step(a, cross, 3))
    return own, line


def propose(rng, white):
    root = rng.randrange(4, 9), rng.randrange(4, 9)
    x, y = rng.choice(((1, -1), (-1, 1), (-1, -1)))
    left, line_a = arm(root, (1, 0), (0, x))
    right, line_b = arm(root, (0, 1), (y, 0))
    own = left | right
    reserved = {root, *line_a, *line_b}
    if len(own) != 8 or len(reserved) != 11 or reserved & own:
        return None

    # An additional, independently placed preparation motif keeps the board
    # tactically rich. Its squares are not used in the seven-ply certificate.
    prep = rng.randrange(2, 13), rng.randrange(2, 13)
    axis = rng.choice(CARDINAL)
    cross = (axis[1], -axis[0]) if rng.getrandbits(1) else (-axis[1], axis[0])
    extra, line_c = arm(prep, axis, cross)
    extra |= {step(prep, cross, -1), step(prep, cross, 1)}
    guard = {prep, *line_c, *(step(prep, cross, i) for i in (-3, -2, 2, 3))}
    if (not (extra | guard) <= GRID or (extra | guard) & (own | reserved)
            or extra & guard or len(extra) != 6):
        return None
    own |= extra
    reserved |= guard
    own.update(rng.sample(sorted(GRID - own - reserved), rng.randrange(1, 6)))

    # Block any accidental non-quiet line before choosing sparse defenders.
    mandatory = set()
    for before in (own, own | {root}):
        for window in WINDOWS:
            count = len(before & window)
            if count == 5:
                return None
            if count == 4:
                mandatory |= window - before
    if mandatory & (own | reserved):
        return None
    blocks = {line_a[1], line_b[1]}
    others = set()
    candidates = sorted(GRID - reserved - own - mandatory)
    rng.shuffle(candidates)
    for p in sorted(mandatory) + candidates:
        if any(len(w & others) >= (1 if w & blocks else 2) for w in THROUGH[p]):
            if p in mandatory:
                return None
            continue
        others.add(p)
        if len(others) == len(own) + int(white):
            break
    if len(others) != len(own) + int(white) or not mandatory <= others:
        return None
    first, second = (sorted(others), sorted(own)) if white else (sorted(own), sorted(others))
    rng.shuffle(first)
    rng.shuffle(second)
    history = [p for pair in zip(first, second) for p in pair]
    if white:
        history.append(first[-1])
    k = rng.randrange(8)
    case = dict(history=[transform(p, k) for p in history], target=transform(root, k),
                witnesses=[[transform(p, k) for p in line] for line in (line_a, line_b)],
                side='white' if white else 'black')
    try:
        verify(case)
    except ValueError:
        return None
    return case


def verify_loss(record):
    seq = [tuple(p) for p in record['history']]
    ends = [tuple(p) for p in record['ends']]
    us, them = set(seq[len(seq) % 2::2]), set(seq[1 - (len(seq) % 2)::2])
    require(len(set(seq)) == len(seq) and set(seq) <= GRID, 'illegal control history')
    require(all(not w <= them and not w <= us for w in WINDOWS), 'prior terminal')
    require(all(len(w & us) < 4 or w & them for w in WINDOWS), 'counter-win available')
    require(len(set(ends)) == 2 and set(ends) <= GRID - set(seq), 'bad paired endpoints')
    require(all(five(them, p) for p in ends), 'not an unavoidable immediate loss')
    return 2


def paired_loss(case):
    """Append legal move pairs until the opponent has two exact completions.

    These controls are intentionally elementary: neither implementation may
    claim a win here. They do not establish the absence of deeper false mates.
    """
    seq = case['history']
    us, them = set(seq[len(seq) % 2::2]), set(seq[1 - (len(seq) % 2)::2])
    for p in sorted(GRID):
        for d in AXES:
            lane = [step(p, d, j) for j in range(6)]
            if not set(lane) <= GRID - us or lane[0] in them or lane[5] in them:
                continue
            extra = [q for q in lane[1:5] if q not in them]
            enemy = them | set(extra)
            if (not five(enemy, lane[0]) or not five(enemy, lane[5])
                    or any(w <= enemy for w in WINDOWS)):
                continue
            friendly = set(us)
            ghosts = []
            for q in sorted(GRID - set(lane) - enemy - friendly):
                if any(len(w & friendly) >= 3 and not w & enemy for w in THROUGH[q]):
                    continue
                ghosts.append(q)
                friendly.add(q)
                if len(ghosts) == len(extra):
                    break
            if len(ghosts) != len(extra):
                continue
            out = dict(history=seq + [q for pair in zip(ghosts, extra) for q in pair],
                       ends=[lane[0], lane[5]])
            verify_loss(out)
            return out
    raise RuntimeError('cannot produce paired loss')


def generate(count=32):
    rng = random.Random(SEED)
    cases, seen = [], set()
    for _ in range(100000):
        case = propose(rng, bool(len(cases) % 2))
        if case is None:
            continue
        key = fingerprint(case)
        if key in seen:
            continue
        seen.add(key)
        case['loss'] = paired_loss(case)
        cases.append(case)
        if len(cases) == count:
            return dict(format='quiet-double-witness-v1', seed=SEED, cases=cases)
    raise RuntimeError('insufficient independently verified cases; no partial collection')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--count', type=int, default=32)
    ap.add_argument('--verify', type=Path)
    args = ap.parse_args()
    require(1 <= args.count <= 128, 'count out of range')
    manifest = generate(args.count)
    if not args.verify:
        print(json.dumps(manifest, separators=(',', ':')))
        return
    loaded = json.loads(args.verify.read_text())
    require(loaded == json.loads(json.dumps(manifest)), 'manifest does not match fixed-seed sequence')
    checks = 0
    for case in loaded['cases']:
        require(verify(case) == 7 and verify_loss(case['loss']) == 2, 'not a certificate')
        checks += replay_first_defenses(case)
    print('Verified', len(loaded['cases']), 'paired cases and', checks, 'first defenses')


if __name__ == '__main__':
    main()
