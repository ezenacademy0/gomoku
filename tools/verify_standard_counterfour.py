#!/usr/bin/env python3
"""Prove a Standard Gomoku win, optionally compare Rapfi's multi-PV score for that move."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from threading import Timer

# 0-based, Black first. This synthetic position is not a match opening.
MOVES = ((7, 7), (8, 7), (9, 6), (10, 8), (8, 6), (3, 7), (4, 7), (6, 11),
         (6, 5), (1, 12), (7, 8), (12, 8), (8, 3), (12, 5), (8, 9), (13, 5),
         (10, 7), (14, 10), (9, 8), (13, 9))
MOVE = (7, 6)
CELLS = {(x, y) for x in range(15) for y in range(15)}
DIRS = ((1, 0), (0, 1), (1, 1), (1, -1))
WINDOWS = []
for x, y in sorted(CELLS):
    for dx, dy in DIRS:
        if (x + 4 * dx, y + 4 * dy) in CELLS:
            WINDOWS.append(({(x + i * dx, y + i * dy) for i in range(5)},
                            {(x - dx, y - dy), (x + 5 * dx, y + 5 * dy)}))


def require(ok, *info):
    if not ok:
        raise AssertionError(info)


def exact_five_gaps(us, them):
    """A Standard win must have no same-colour stone immediately outside the segment."""
    wins, pairs = set(), {}
    for row, ends in WINDOWS:
        if ends & us or row & them:
            continue
        gaps = row - us
        require(gaps, 'game already won', row)
        if len(gaps) == 1:
            wins.update(gaps)
        elif len(gaps) == 2:
            a, b = gaps
            pairs.setdefault(a, set()).add(b)
            pairs.setdefault(b, set()).add(a)
    return wins, pairs


def prove():
    black, white = set(), set()
    for i, p in enumerate(MOVES):
        require(p in CELLS - black - white)
        side, other = (white, black) if i % 2 else (black, white)
        side.add(p)
        exact_five_gaps(side, other)
    require(MOVE in CELLS - black - white)
    black.add(MOVE)
    bw, bf = exact_five_gaps(black, white)
    ww, wf = exact_five_gaps(white, black)
    require(not bw and not ww)
    require(len(bf) == 8 and all(len(v) == 2 for v in bf.values()))
    require(wf == {(11, 7): {(10, 6)}, (10, 6): {(11, 7)}})
    checked = [0, 0]

    def replies(b, w, level):
        # White to move. An immediate white five would invalidate this proof.
        require(not exact_five_gaps(w, b)[0])
        for p in CELLS - b - w:
            checked[level] += 1
            w2 = w | {p}
            w_wins, _ = exact_five_gaps(w2, b)
            b_wins, b_pairs = exact_five_gaps(b, w2)
            if b_wins:
                continue
            if not w_wins:
                # A move with two distinct exact-five continuations wins: White
                # can occupy only one and cannot make a five in the meantime.
                require(any(len(ends) >= 2 for ends in b_pairs.values()), 'no fork', p)
            else:
                require(level == 0 and len(w_wins) == 1, 'unanswerable', p, w_wins)
                b2 = b | w_wins
                require(not exact_five_gaps(w2, b2)[0])
                if len(exact_five_gaps(b2, w2)[0]) < 2:
                    replies(b2, w2, level + 1)

    replies(black, white, 0)
    require(checked == [204, 202], checked)
    return {'winning_black_move': MOVE, 'win_within_plies': 7, 'white_replies': checked,
            'black_forks_after_move': len(bf), 'unique_win_claimed': False}


def transform(p, i):
    x, y = p
    if i >= 4:
        x = 14 - x
    for _ in range(i % 4):
        x, y = 14 - y, x
    return x, y


def analyze(binary, config, i):
    args = [str(Path(binary).resolve())]
    cwd = Path(args[0]).parent
    if config:
        args += ['--config', str(Path(config).resolve())]
        cwd = Path(config).resolve().parent
    moves = [transform(p, i) for p in MOVES]
    x, y = transform(MOVE, i)
    target = chr(x + 65) + str(y + 1)
    request = ('START 15\nINFO RULE 1\nINFO THREAD_NUM 1\nINFO MAX_DEPTH 12\n'
               'INFO TIMEOUT_TURN 20000\nYXBOARD\n'
               + ''.join(f'{x},{y},{1 + n % 2}\n' for n, (x, y) in enumerate(moves))
               + 'DONE\nYXNBEST 11\n')
    proc = subprocess.Popen(args, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding='utf-8')
    watchdog = Timer(35, proc.kill)
    watchdog.start()
    try:
        proc.stdin.write(request)
        proc.stdin.flush()
        score, best = None, None
        for reply in proc.stdout:
            require(not reply.startswith(('ERROR', 'UNKNOWN')), reply)
            m = re.match(r'MESSAGE \(\d+\) (\S+) \| 12-\d+ \| (\w+)', reply)
            if m and m[2] == target:
                score = m[1]
            if re.fullmatch(r'\d+,\d+\s*', reply):
                best = tuple(map(int, reply.strip().split(',')))
                break
        require(score is not None and best is not None, target, score, best)
        proc.stdin.write('END\n')
        proc.stdin.flush()
        require(proc.wait(timeout=10) == 0, 'Rapfi exit')
        return {'target': target, 'score': score, 'chosen_move': best}
    finally:
        watchdog.cancel()
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        proc.stdin.close()
        proc.stdout.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base')
    parser.add_argument('--candidate')
    parser.add_argument('--config')
    args = parser.parse_args()
    result = {'proof': prove()}
    for k in ('base', 'candidate'):
        if binary := getattr(args, k):
            result[k] = [analyze(binary, args.config, i) for i in range(8)]
    print(json.dumps(result, indent=2))
    if args.candidate:
        require(all(r['score'] in ('+M3', '+M5', '+M7') for r in result['candidate']),
                'not all search scores recognized the win')


if __name__ == '__main__':
    main()
