#!/usr/bin/env python3
"""Test a value-head optimization with Rapfi's real pbrain entry point.

For isolated speed, use the tile-only build as the reference; for total speed,
use unmodified upstream and --reference upstream. Both use identical networks.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import statistics
import sys

from bench_mix9_tile import POSITIONS, search, sha


def positions():
    # Fresh inputs for the four-way head test. No games, opening books, or
    # evaluation scores were used to select them. All start from 4..7 stones.
    rng = random.Random(16637)
    for rule in [1, 0, 4]:
        for count in [4, 5, 6, 7]:
            size = 20 if rule == 0 and count >= 6 else 15
            x, y = size // 2, size // 2
            pool = [(x + a, y + b) for a in range(-3, 4) for b in range(-3, 4) if a or b]
            stones = [(x, y)] + rng.sample(pool, count - 1)
            yield rule, size, ''.join(chr(97 + i) + str(j + 1) for i, j in stones)


def summarize(rows):
    a = [r['ref_ms'] for r in rows]
    b = [r['candidate_ms'] for r in rows]
    if min(a + b) <= 0:
        raise RuntimeError('Timing below 1 ms; increase depth')
    return {'pairs': len(rows), 'nodes_per_build': sum(r['nodes'] for r in rows),
            'ref_ms': sum(a), 'candidate_ms': sum(b), 'speedup': round(sum(a) / sum(b), 5),
            'median_pair_speedup': round(statistics.median(x / y for x, y in zip(a, b)), 5),
            'faster_pairs': sum(y < x for x, y in zip(a, b))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ['ref', 'candidate', 'runtime']:
        parser.add_argument(arg, type=Path)
    parser.add_argument('--reference', choices=['tile', 'upstream'], default='tile')
    parser.add_argument('--depth', type=int, default=17)
    parser.add_argument('--rounds', type=int, default=8)
    parser.add_argument('--prior', action='store_true', help='repeat the earlier 11-position tile suite')
    args = parser.parse_args()
    if args.rounds < 2 or args.rounds % 2 or not 2 <= args.depth < 100:
        parser.error('use even --rounds >= 2 and --depth between 2 and 99')
    runtime = args.runtime.resolve()
    engines = {'ref': args.ref.resolve(), 'candidate': args.candidate.resolve()}
    hashes = {label: sha(path) for label, path in engines.items()}
    if hashes['ref'] == hashes['candidate']:
        parser.error('identical binaries: check inputs')
    inputs = POSITIONS if args.prior else list(positions())
    report = {
        'scope': 'Single-thread fixed-depth diagnostic; not a competitive game.',
        'reference': args.reference, 'candidate': 'tile + head4',
        'depth': args.depth, 'rounds': args.rounds, 'platform': platform.machine(),
        'affinity': sorted(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else None,
        'sha256': hashes,
        'runtime_sha256': {p.name: sha(p) for p in sorted(runtime.iterdir())
                           if p.name == 'config.toml' or p.name == 'model210901.bin'
                           or p.name.startswith('mix9') and p.name.endswith('.bin.lz4')},
        'positions': inputs, 'seed': 958347,
    }
    rng = random.Random(report['seed'])
    first = [rng.getrandbits(1) for _ in inputs]
    reference = {}
    rows = []
    for n in range(args.rounds):
        order = list(range(len(inputs)))
        rng.shuffle(order)
        for i in order:
            sequence = ['ref', 'candidate'] if (first[i] + n) % 2 == 0 else ['candidate', 'ref']
            row = {'round': n, 'index': i, 'first': sequence[0]}
            for label in sequence:
                result = search(engines[label], runtime, inputs[i], args.depth)
                row[label + '_ms'] = result.pop('ms')
                if reference.setdefault(i, result) != result:
                    raise RuntimeError(f'trace mismatch: {label=} {i=} {reference[i]=} {result=}')
            row['nodes'] = result['nodes']
            rows.append(row)
        print('round', n, summarize(rows), file=sys.stderr, flush=True)
    report['trace_per_position'] = reference
    report['pairs'] = rows
    report['summary'] = {'all': summarize(rows)}
    for rule, name in [(1, 'standard'), (0, 'freestyle'), (4, 'renju')]:
        report['summary'][name] = summarize([r for r in rows if inputs[r['index']][0] == rule])
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
