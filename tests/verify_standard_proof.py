#!/usr/bin/env python3
"""Single-position Standard certificate probe. Compile/run verify_standard_line.cpp separately."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from subprocess import PIPE, STDOUT, Popen
from threading import Timer

PROOF = re.compile(r'MESSAGE Standard proof \| Win within (\d+) plies \| Nodes (\d+) \| Time (\d+)ms')
MOVE = re.compile(r'(\d+),(\d+)')


def require(test, *context):
    if not test:
        raise RuntimeError(context)


def fixture():
    src = Path(__file__).with_name('verify_standard_line.cpp').read_text(encoding='utf-8')
    body = src.split('constexpr const char *Prefix =', 1)[1].split(';', 1)[0]
    cells = re.findall(r'[A-O](?:1[0-5]|[1-9])', body)
    require(len(cells) == len(set(cells)) == 72 and cells[-2:] == ['D12', 'I10'])
    return [(ord(s[0]) - 65, int(s[1:]) - 1) for s in cells]


def transform(p, t):
    x, y = p
    if t >= 4:
        x = 14 - x
    for _ in range(t % 4):
        x, y = 14 - y, x
    return x, y


def run(binary, config, board, threads=1, ms=3000, depth=39, rule=1, options=''):
    request = (f'START 15\nINFO RULE {rule}\nINFO THREAD_NUM {threads}\n'
               f'INFO TIMEOUT_TURN {ms}\nINFO MAX_DEPTH {depth}\n'
               'INFO HASH_SIZE 131072\nINFO STRENGTH 100\n'
               'INFO PONDERING 0\nINFO USEDATABASE 0\n'
               + options + 'ABOUT\nBOARD\n'
               + ''.join(f'{x},{y},{1 + (len(board) + i) % 2}\n'
                         for i, (x, y) in enumerate(board)) + 'DONE\n')
    proc = Popen([str(binary.resolve()), '--config', str(config.resolve())],
                 cwd=config.resolve().parent, stdin=PIPE, stdout=PIPE,
                 stderr=STDOUT, text=True, encoding='utf-8')
    watchdog = Timer(8 + ms / 1000, proc.kill)
    watchdog.start()
    result = {}
    try:
        proc.stdin.write(request)
        proc.stdin.flush()
        for raw in proc.stdout:
            line = raw.strip()
            require(not line.startswith(('ERROR', 'UNKNOWN', 'MESSAGE Unknown')), line)
            if line.startswith('name='):
                result['identity'] = line
            if match := PROOF.fullmatch(line):
                require('proof' not in result, 'multiple proof claims')
                bound, nodes, elapsed = map(int, match.groups())
                require(1 <= bound <= depth and bound % 2 == 1, 'bad proof bound', bound)
                require(1 <= nodes <= 65536, 'node cap', nodes)
                result['proof'] = {'plies_at_most': bound, 'nodes': nodes, 'ms': elapsed}
            if match := MOVE.fullmatch(line):
                p = tuple(map(int, match.groups()))
                require(p not in board and all(0 <= x < 15 for x in p), 'illegal move', p)
                result['move'] = p
                break
        require('identity' in result and 'move' in result, 'incomplete response', result)
        proc.stdin.write('END\n')
        proc.stdin.flush()
        require(proc.wait(timeout=5) == 0, 'engine exit')
        return result
    finally:
        watchdog.cancel()
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        proc.stdin.close()
        proc.stdout.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', required=True, type=Path)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--baseline', type=Path, help='optional unmodified Lab 1')
    args = parser.parse_args()
    moves = fixture()
    result = {'engine_sha256': hashlib.sha256(args.engine.read_bytes()).hexdigest(),
              'certificates': [], 'safe_declines': {}}
    for t in range(8):
        board = [transform(p, t) for p in moves[:-1]]
        answer = run(args.engine, args.config, board)
        identity = answer.pop('identity')
        require('Gomoku-Lab 1 Cert-1"' in identity, identity)
        result.setdefault('identity', identity)
        require(identity == result['identity'], 'inconsistent identity')
        require(answer['move'] == transform(moves[-1], t) and 'proof' in answer, t, answer)
        result['certificates'].append(answer)

    controls = {
        'game_limit': dict(ms=500, options='INFO MAX_MOVES 73\n'),
        'node_limit': dict(ms=500, options='INFO MAX_NODE 3000\n'),
        'short_depth': dict(depth=6, ms=500),
        'freestyle': dict(rule=0, depth=8, ms=500),
        'blocked': dict(depth=10, ms=500, options='YXBLOCK\n8,9\nDONE\n'),
    }
    for key, settings in controls.items():
        answer = run(args.engine, args.config, moves[:-1], **settings)
        require('proof' not in answer, key, answer)
        if key == 'blocked':
            require(answer['move'] != moves[-1], key, answer)
        answer.pop('identity')
        if args.baseline:
            other = run(args.baseline, args.config, moves[:-1], **settings)
            require('proof' not in other, 'baseline should not have a proof')
            require(other['move'] == answer['move'], key, other, answer)
            answer['same_as_lab1'] = True
        result['safe_declines'][key] = answer
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
