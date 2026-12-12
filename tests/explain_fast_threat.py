#!/usr/bin/env python3
"""Post-hoc explanation only: prove any easier fork behind a pre-search decline.

Never change case counts, solver answers, or the preregistered target. A
successful witness for a different move is not a prescribed target hit.
"""
import json
from pathlib import Path
import sys


def win(own, p, standard):
    for dx, dy in ((0, 1), (1, 0), (1, -1), (1, 1)):
        total = 1
        for sign in (-1, 1):
            x, y = p
            while (x + dx * sign, y + dy * sign) in own:
                x += dx * sign
                y += dy * sign
                total += 1
        if total == 5 or (not standard and total >= 5):
            return True
    return False


def require(ok):
    if not ok:
        raise RuntimeError('unexplained initial-guard decline')


def explain(path):
    records = json.loads((path / 'stream.json').read_text())['cases']
    rows = [json.loads(line) for line in (path / 'cases.jsonl').read_text().splitlines()]
    grid = {(x, y) for y in range(15) for x in range(15)}
    report = []
    for row in rows:
        if row['mode'] != 'target' or row['bound'] or row['probes'] > 225:
            continue
        game = records[row['id']]
        moves = [tuple(p) for p in game['history']]
        own = set(moves[len(moves) % 2::2])
        other = set(moves[1 - (len(moves) % 2)::2])
        empty = grid - set(moves)
        standard = bool(row['rule'])
        require(not any(win(own, p, standard) or win(other, p, standard) for p in empty))
        i = row['probes'] - 1
        pivot = (i % 15, i // 15)
        require(pivot in empty and row['candidates'] == 0 and not row['stopped'])
        empty.remove(pivot)
        endpoints = sorted(p for p in empty if win(own | {pivot}, p, standard))
        require(len(endpoints) >= 2)
        require(not any(win(other, p, standard) for p in empty))
        report.append(dict(id=row['id'], rule=row['rule'], direct_fork=pivot,
                           endpoints=endpoints, guaranteed_plies=3))
    return report


if __name__ == '__main__':
    print(json.dumps(explain(Path(sys.argv[1])), indent=2))
