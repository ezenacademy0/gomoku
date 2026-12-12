#!/usr/bin/env python3
"""Fixed-depth replay of a Standard diagnostic. Counts are symmetries, not games."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from threading import Timer


def require(ok, *args):
    if not ok:
        raise AssertionError(args)


def sym(p, t, inverse=False):
    x, y = p
    if not inverse and t >= 4:
        x = 14 - x
    for _ in range((-t if inverse else t) % 4):
        x, y = 14 - y, x
    if inverse and t >= 4:
        x = 14 - x
    return x, y


def fixture():
    # Consume exactly the position whose continuation is independently certified in C++.
    source = Path(__file__).with_name('verify_standard_line.cpp').read_text(encoding='utf-8')
    body = source.split('constexpr const char *Prefix =', 1)[1].split(';', 1)[0]
    names = re.findall(r'[A-O](?:1[0-5]|[1-9])', body)
    require(len(names) == len(set(names)) == 72 and names[-2:] == ['D12', 'I10'])
    return [(ord(s[0]) - 65, int(s[1:]) - 1) for s in names]


def search(binary, config, moves, depth, t):
    board = [sym(p, t) for p in moves]
    request = ('START 15\nINFO RULE 1\nINFO THREAD_NUM 1\nINFO TIMEOUT_TURN 20000\n'
               f'INFO MAX_DEPTH {depth}\nINFO HASH_SIZE 131072\nINFO STRENGTH 100\n'
               'INFO PONDERING 0\nINFO USEDATABASE 0\nBOARD\n'
               + ''.join(f'{x},{y},{1 + (len(board) + i) % 2}\n'
                         for i, (x, y) in enumerate(board)) + 'DONE\n')
    proc = subprocess.Popen([str(binary.resolve()), '--config', str(config.resolve())],
                            cwd=config.resolve().parent, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding='utf-8')
    watchdog = Timer(35, proc.kill)
    watchdog.start()
    try:
        proc.stdin.write(request)
        proc.stdin.flush()
        chosen, score = None, None
        for line in proc.stdout:
            require(not line.startswith(('ERROR', 'UNKNOWN')), line)
            match = re.match(r'MESSAGE Depth (\d+)-\d+ \| Eval (\S+)', line)
            if match and int(match[1]) == depth:
                score = match[2]
            if re.fullmatch(r'\d+,\d+\s*', line):
                x, y = sym(tuple(map(int, line.strip().split(','))), t, inverse=True)
                require(0 <= x < 15 and 0 <= y < 15 and (x, y) not in moves, x, y)
                chosen = chr(x + 65) + str(y + 1)
                break
        require(chosen and score, 'no reply at requested depth', depth, t)
        proc.stdin.write('END\n')
        proc.stdin.flush()
        require(proc.wait(timeout=10) == 0)
        return {'move': chosen, 'score': score}
    finally:
        watchdog.cancel()
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        proc.stdin.close()
        proc.stdout.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'candidate', 'config'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    moves = fixture()
    result = []
    for n, depth, target in [(70, 16, 'D12'), (70, 17, 'D12'),
                             (71, 16, 'I10'), (71, 19, 'I10')]:
        row = {'history': n, 'depth': depth, 'target': target}
        for name in ('base', 'candidate'):
            xs = [search(getattr(args, name), args.config, moves[:n], depth, t) for t in range(8)]
            row[name] = {'count': sum(r['move'] == target for r in xs), 'symmetries': xs}
        result.append(row)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
