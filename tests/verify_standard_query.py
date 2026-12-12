#!/usr/bin/env python3
"""Verify a test-only build instrumented with standard_query_audit.inc.

Do not use that instrumented build for normal play: it ends search after
a single root iteration irrespective of the requested time limit.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
from subprocess import PIPE, STDOUT, Popen
from threading import Timer
from verify_standard_proof import fixture, require, transform

CLAIM = re.compile(r'MESSAGE Query audit \| Reject (\d+),(\d+) \| Reply (\d+),(\d+) \| Within (\d+) plies')
FINISH = re.compile(r'MESSAGE Query audit \| Restored (\d+) \| Proved (\d+) \| Time (\d+)ms')


def one(binary, config, moves, t):
    board = [transform(p, t) for p in moves[:-2]]
    req = ('START 15\nINFO RULE 1\nINFO THREAD_NUM 1\nINFO TIMEOUT_TURN 32000\n'
           'INFO MAX_DEPTH 39\nINFO HASH_SIZE 131072\nINFO STRENGTH 100\n'
           'INFO PONDERING 0\nINFO USEDATABASE 0\nABOUT\nBOARD\n'
           + ''.join(f'{x},{y},{1 + (len(board) + i) % 2}\n'
                     for i, (x, y) in enumerate(board)) + 'DONE\n')
    p = Popen([str(binary.resolve()), '--config', str(config.resolve())],
              cwd=config.resolve().parent, stdin=PIPE, stdout=PIPE, stderr=STDOUT,
              text=True, encoding='utf-8')
    watchdog = Timer(38, p.kill)
    watchdog.start()
    claims = []
    done = None
    try:
        p.stdin.write(req)
        p.stdin.flush()
        for raw in p.stdout:
            line = raw.strip()
            require(not line.startswith(('ERROR', 'UNKNOWN', 'MESSAGE Unknown')), line)
            if m := CLAIM.fullmatch(line):
                claims.append(tuple(map(int, m.groups())))
            if m := FINISH.fullmatch(line):
                require(done is None, 'multiple audit reports')
                done = tuple(map(int, m.groups()))
            if re.fullmatch(r'\d+,\d+', line):
                break
        require(done is not None, 'missing audit report, wrong build or abort', t)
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
    total, count, elapsed = done
    found = [c for c in claims if c[:2] == transform(moves[-2], t)]
    require(total == 225 - len(board) and count == len(claims) and len(found) == 1, t, total, count)
    x, y, a, b, d = found[0]
    require((a, b) == transform(moves[-1], t) and 0 < d <= 39 and d % 2 == 0, t, found)
    return dict(symmetry=t, restored=total, expired_checks=total, proofs=count, elapsed_ms=elapsed,
                witnessed_candidate=[x, y], witnessed_reply=[a, b], plies_at_most=d)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--engine', type=Path, required=True)
    ap.add_argument('--config', type=Path, required=True)
    args = ap.parse_args()
    moves = fixture()
    results = [one(args.engine, args.config, moves, t) for t in range(8)]
    print(json.dumps(dict(audit_binary_sha256=hashlib.sha256(args.engine.read_bytes()).hexdigest(),
                          query_mode='test-only, one root iteration, 1 thread',
                          results=results), indent=2))


if __name__ == '__main__':
    main()
