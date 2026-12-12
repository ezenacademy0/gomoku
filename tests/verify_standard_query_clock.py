#!/usr/bin/env python3
"""A one-query microbenchmark, not an end-to-end defensive move change."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from subprocess import PIPE, STDOUT, Popen
from threading import Timer

from verify_standard_proof import fixture, require, transform

SAMPLE = re.compile(r'MESSAGE Query sample \| Budget (\d+) \| Start (\d+) \| Cap (-?\d+) '
                    r'\| End (\d+) \| Bound (\d+) \| Accepted ([01]) \| Reply (-?\d+),(-?\d+)')


def one(binary, config, board, target, expected, ms, label):
    seq = ''.join(f'{x},{y},{1 + (len(board) + i) % 2}\n' for i, (x, y) in enumerate(board))
    req = (f'START 15\nINFO RULE 1\nINFO THREAD_NUM 1\nINFO TIMEOUT_TURN {ms}\n'
           'INFO MAX_DEPTH 39\nINFO HASH_SIZE 131072\nINFO STRENGTH 100\n'
           'INFO PONDERING 0\nINFO USEDATABASE 0\nABOUT\nBOARD\n' + seq + 'DONE\n')
    env = dict(os.environ, STANDARD_QUERY_TEST=str(target[0] + target[1] * 15))
    p = Popen([str(binary.resolve()), '--config', str(config.resolve())], env=env,
              cwd=config.resolve().parent, stdin=PIPE, stdout=PIPE, stderr=STDOUT,
              text=True, encoding='utf-8')
    watchdog = Timer(8 + ms / 1000, p.kill)
    watchdog.start()
    sample = None
    identity = move = None
    try:
        p.stdin.write(req)
        p.stdin.flush()
        for raw in p.stdout:
            line = raw.strip()
            require(not line.startswith(('ERROR', 'UNKNOWN', 'MESSAGE Unknown')), line)
            if line.startswith('name='):
                identity = line
            if m := SAMPLE.fullmatch(line):
                require(sample is None, 'duplicate instrumentation')
                budget, start, cap, end, bound, accepted, x, y = map(int, m.groups())
                require(end >= start and budget <= 200 and cap <= start + budget, 'budget altered')
                require(not accepted or (bound > 0 and end < cap), 'late acceptance')
                if bound:
                    require(bound == 30 and (x, y) == expected, 'witness mismatch', line)
                else:
                    require((x, y) == (-1, -1), 'reply touched on miss')
                sample = dict(budget_ms=budget, start_ms=start, cap_ms=cap, end_ms=end,
                              duration_ms=end-start, overrun_ms=max(0, end-max(start, cap)),
                              bound=bound, accepted=bool(accepted), reply=[x, y] if bound else None)
            if re.fullmatch(r'\d+,\d+', line):
                move = tuple(map(int, line.split(',')))
                break
        require(identity and f'Gomoku-Lab 1 Cert-{label}"' in identity, 'wrong test build', identity)
        require(move and move not in board, 'no move or illegal output')
        p.stdin.write('END\n')
        p.stdin.flush()
        require(p.wait(timeout=5) == 0, 'engine exit')
    finally:
        watchdog.cancel()
        if p.poll() is None:
            p.kill()
            p.wait()
        p.stdin.close()
        p.stdout.close()
    if ms == 3000:
        require(sample and sample['accepted'], 'missing long control', label, sample)
    return sample or dict(accepted=False, note='did not reach the depth-12 hook')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cert1', type=Path, required=True)
    ap.add_argument('--cert2', type=Path, required=True)
    ap.add_argument('--config', type=Path, required=True)
    ap.add_argument('--repeats', type=int, default=3)
    args = ap.parse_args()
    require(1 <= args.repeats <= 5, 'bad repetition count')
    source = fixture()
    binaries = (args.cert1, args.cert2)
    trials = []
    for ms in (350, 3000):
        for repeat in range(args.repeats if ms == 350 else 1):
            for t in range(8):
                moves = [transform(p, t) for p in source]
                row = dict(symmetry=t, repeat=repeat, turn_ms=ms)
                for i in ((0, 1) if (t + repeat) % 2 == 0 else (1, 0)):
                    row['cert' + str(i+1)] = one(binaries[i], args.config, moves[:-2],
                                                 moves[-2], moves[-1], ms, i+1)
                trials.append(row)
    print(json.dumps(dict(query_only=True, depth=12, threads=1, trials=trials,
                          test_builds=[hashlib.sha256(b.read_bytes()).hexdigest()
                                       for b in binaries]), indent=2))


if __name__ == '__main__':
    main()
