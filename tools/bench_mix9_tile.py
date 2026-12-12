#!/usr/bin/env python3
"""Pair two native Rapfi pbrain builds on fixed-depth NNUE searches.

Run with one available CPU, e.g. taskset -c 4 python3 bench_mix9_tile.py BASE TEST RUNTIME
The runtime must contain the matching config.toml, classical model and NNUE weights.
The candidate must differ from BASE only by the tile patch, not a search change.
"""
import argparse
import hashlib
import json
import os
import platform
import random
import re
import statistics
import subprocess
import sys
import threading
from pathlib import Path

# The first 3 positions are development screens. The remaining 8 were not used to
# select this patch. Positions 1..10 are from upstream Rapfi/command/benchmark.cpp,
# encoded as zero-based x=(letter - 'a'), y=(number - 1) for this test.
POSITIONS = [
    (1, 15, 'h8g8i9j10h6h9'),
    (1, 15, 'h8h7j6i7f7'),
    (1, 15, 'f6i9h8'),
    (1, 15, 'b3k10g2f6'),
    (0, 15, 'h8g7f6g8g9'),
    (0, 15, 'h2h5h4f6'),
    (0, 20, 'e2f2h3g3g6h5f9'),
    (0, 20, 'f5e3b7h5g3g4i6e4h4d4f2i5f4f6e5d6d7e7f8'),
    (4, 15, 'h8i9j10i8i7g9'),
    (4, 15, 'h8h9j9j8f8i7g7i9h6e9f6k7l6i10i6f9g9g11h10i11i8'),
    (4, 15, 'h8h9h6i10i6i9g9g8j11i7'),
]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def search(executable, runtime, position, depth):
    rule, size, seq = position
    stones = re.findall(r'([a-z])([0-9]+)', seq)
    coords = [f'{ord(x)-97},{int(y)-1},{1+((i+len(stones))%2)}'
              for i, (x, y) in enumerate(stones)]
    commands = [
        'ABOUT', f'START {size}', f'INFO RULE {rule}', 'INFO THREAD_NUM 1',
        'INFO TIMEOUT_TURN 0', 'INFO TIMEOUT_MATCH 0', f'INFO MAX_DEPTH {depth}',
        'INFO MAX_NODE 0', 'INFO SHOW_DETAIL 2', 'INFO STRENGTH 100',
        'INFO PONDERING 0', 'BOARD', *coords, 'DONE',
    ]
    # Never queue END behind BOARD: in this protocol END stops a live search.
    with subprocess.Popen([executable, '--config', 'config.toml'], cwd=runtime,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True) as proc:
        watchdog = threading.Timer(120.0, proc.kill)
        watchdog.start()
        try:
            proc.stdin.write('\n'.join(commands) + '\n')
            proc.stdin.flush()
            lines = []
            for output in proc.stdout:
                line = output.strip()
                lines.append(line)
                if re.fullmatch(r'\d+,\d+', line):
                    move = line
                    break
            else:
                raise ValueError(lines)
            tail, _ = proc.communicate('END\n', timeout=10)
            lines.extend(tail.splitlines())
        finally:
            watchdog.cancel()
            watchdog.join()
            if proc.poll() is None:
                proc.kill()
    if (proc.returncode or any(re.search(r'ERROR|UNKNOWN|failed|disabled|internal config', s, re.I)
                               for s in lines)
            or not any('mix9svq nnue: weight loaded' in s for s in lines)):
        raise RuntimeError(lines)

    def last(key):
        prefix = 'INFO ' + key + ' '
        values = [s[len(prefix):] for s in lines if s.startswith(prefix)]
        if not values:
            raise RuntimeError(lines)
        return values[-1]

    if int(last('DEPTH')) != depth:
        raise RuntimeError(f'incomplete depth: {lines[-12:]}')
    trace = '\n'.join(s for s in lines
                      if re.match(r'INFO (DEPTH|SELDEPTH|TOTALNODES|NODES|EVAL|WINRATE|BESTLINE) ', s))
    return {
        'move': move, 'depth': int(last('DEPTH')), 'nodes': int(last('TOTALNODES')),
        'ms': int(last('TOTALTIME')), 'eval': last('EVAL'),
        'trace_sha256': hashlib.sha256(trace.encode()).hexdigest(),
    }


def summarize(rows):
    a = [r['base_ms'] for r in rows]
    b = [r['tile_ms'] for r in rows]
    if min(a + b) <= 0:
        raise RuntimeError('Timing below 1 ms; increase depth')
    return {'pairs': len(rows), 'nodes_per_build': sum(r['nodes'] for r in rows),
            'base_ms': sum(a), 'tile_ms': sum(b),
            'speedup': round(sum(a) / sum(b), 5),
            'median_pair_speedup': round(statistics.median(x / y for x, y in zip(a, b)), 5),
            'faster_pairs': sum(y < x for x, y in zip(a, b))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ['baseline', 'candidate', 'runtime']:
        parser.add_argument(arg, type=Path)
    parser.add_argument('--depth', type=int, default=17)
    parser.add_argument('--rounds', type=int, default=6)
    args = parser.parse_args()
    if (args.rounds < 2 or args.rounds % 2 or not 2 <= args.depth < 100):
        parser.error('use even --rounds >= 2 and --depth between 2 and 99')
    runtime = args.runtime.resolve()
    engines = {'base': args.baseline.resolve(), 'tile': args.candidate.resolve()}
    hashes = {label: sha(path) for label, path in engines.items()}
    if hashes['base'] == hashes['tile']:
        parser.error('identical binaries: check inputs')
    report = {
        'scope': 'Single-thread fixed-depth diagnostic; not a competitive game.',
        'depth': args.depth, 'rounds': args.rounds, 'platform': platform.machine(),
        'affinity': sorted(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else None,
        'sha256': hashes,
        'runtime_sha256': {p.name: sha(p) for p in sorted(runtime.iterdir())
                           if p.name == 'config.toml' or p.name == 'model210901.bin'
                           or p.name.startswith('mix9') and p.name.endswith('.bin.lz4')},
        'positions': POSITIONS, 'seed': 82317,
    }
    rng = random.Random(report['seed'])
    first = [rng.getrandbits(1) for _ in POSITIONS]
    reference = {}
    rows = []
    for n in range(args.rounds):
        order = list(range(len(POSITIONS)))
        rng.shuffle(order)
        for i in order:
            sequence = ['base', 'tile'] if (first[i] + n) % 2 == 0 else ['tile', 'base']
            row = {'round': n, 'index': i, 'first': sequence[0]}
            for label in sequence:
                result = search(engines[label], runtime, POSITIONS[i], args.depth)
                row[label + '_ms'] = result.pop('ms')
                if reference.setdefault(i, result) != result:
                    raise RuntimeError(f'trace mismatch: {label=} {i=} {reference[i]=} {result=}')
            row['nodes'] = result['nodes']
            rows.append(row)
        print('round', n, summarize(rows), file=sys.stderr, flush=True)
    report['trace_per_position'] = reference
    report['pairs'] = rows
    report['summary'] = {
        'all': summarize(rows),
        'development': summarize([r for r in rows if r['index'] < 3]),
        'validation': summarize([r for r in rows if r['index'] >= 3]),
    }
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
