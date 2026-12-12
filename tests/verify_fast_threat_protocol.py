#!/usr/bin/env python3
"""A/B entry probe, with all active candidate claims independently replayed.

Cert-2 is the Standard comparator; Lab 1 is the Freestyle comparator. Neither
the frozen target nor the solver oracle is passed to PBrain. All games are
single board requests. Different moves may have independent valid proofs.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from subprocess import Popen, PIPE, STDOUT, run
from threading import Timer

from fast_threat_stream import generate, index, inspect, require

PROOF = re.compile(r'MESSAGE Quiet proof \| (Standard|Freestyle) \| Within ([57]) '
                   r'\| Defenses (\d+) \| Candidates (\d+) \| Probes (\d+) \| Time (\d+)ms')
MOVE = re.compile(r'(\d+),(\d+)')
VERSION = {'fast': 'FastThreat-1SF', 'cert2': 'Cert-2', 'lab': '', 'standard': 'FastThreat-1S',
           'off': 'FastThreat-1 disabled'}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def query(engine, expected, config, case, rule, depth=39, extra=''):
    history = case['history']
    n = len(history)
    request = (f'START 15\nINFO RULE {rule}\nINFO THREAD_NUM 1\nINFO TIMEOUT_TURN 350\n'
               f'INFO MAX_DEPTH {depth}\nINFO HASH_SIZE 131072\nINFO STRENGTH 100\n'
               'INFO PONDERING 0\nINFO USEDATABASE 0\n' + extra + 'ABOUT\nBOARD\n'
               + ''.join(f'{x},{y},{1 + (i+n)%2}\n' for i, (x, y) in enumerate(history)) + 'DONE\n')
    proc = Popen([str(engine.resolve()), '--config', str(config.resolve())],
                 cwd=config.resolve().parent, stdin=PIPE, stdout=PIPE, stderr=STDOUT,
                 text=True, encoding='utf-8')
    watchdog = Timer(8, proc.kill)
    watchdog.start()
    result = {}
    identity = None
    try:
        proc.stdin.write(request)
        proc.stdin.flush()
        for raw in proc.stdout:
            line = raw.strip()
            require(not line.startswith(('ERROR', 'UNKNOWN', 'MESSAGE Unknown')), line)
            if line.startswith('name='):
                identity = line
            if line.startswith('MESSAGE Quiet proof'):
                m = PROOF.fullmatch(line)
                require(m is not None and 'proof' not in result, 'bad proof message')
                name, bound, replies, candidates, probes, ms = m.groups()
                require(expected == 'fast' and name == ('Standard' if rule else 'Freestyle'),
                        'wrong proof rule or build')
                require(int(replies) == 225 - n - 1, 'incomplete defense count')
                require(1 <= int(candidates) <= 24 and 0 < int(probes) <= 65536, 'budget mismatch')
                result['proof'] = dict(bound=int(bound), defenses=int(replies),
                                       candidates=int(candidates), probes=int(probes), ms=int(ms))
            if line.startswith('MESSAGE Standard proof'):
                require(expected == 'cert2' and rule == 1, 'wrong comparator marker')
                result['cert2_diagnostic'] = line
            if m := MOVE.fullmatch(line):
                p = list(map(int, m.groups()))
                require(p not in history and all(0 <= x < 15 for x in p), 'illegal move')
                result.update(move=p, target_chosen=p == case['target'])
                break
        suffix = ('Gomoku-Lab 1 ' + VERSION[expected]).rstrip() + '"'
        require(identity and suffix in identity and 'move' in result, 'engine identity or reply')
        proc.stdin.write('END\n')
        proc.stdin.flush()
        require(proc.wait(timeout=4) == 0, 'engine exit')
        return result
    finally:
        watchdog.cancel()
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        proc.stdin.close()
        proc.stdout.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ('fast', 'lab', 'cert2', 'config', 'manifest', 'checker'):
        ap.add_argument('--' + name, type=Path, required=True)
    ap.add_argument('--off', type=Path)
    ap.add_argument('--standard', type=Path)
    args = ap.parse_args()
    data = json.loads(args.manifest.read_text())
    require(data == json.loads(json.dumps(generate())), 'fixture drift')
    for case in data['cases']:
        inspect(case)
    trials, claims, controls = [], [], []
    for i, case in enumerate(data['cases']):
        for rule in (1, 0):
            comparator = 'cert2' if rule else 'lab'
            order = ['fast', comparator] if (i + rule) % 2 else [comparator, 'fast']
            row = dict(id=i, rule=rule, family=case['family'], side=case['side'], order=order,
                       target_certified=(rule == 0 or case['family'] != 'overline'))
            for tag in order:
                row[tag] = query(getattr(args, tag), tag, args.config, case, rule)
            a = row['fast']
            if 'proof' in a:
                claims.append(' '.join(map(str, [i, rule, index(a['move']), len(case['history']),
                                                *map(index, case['history']), a['proof']['bound']])))
            trials.append(row)
    replay = []
    if claims:
        out = run([str(args.checker.resolve()), '--claims'], input='\n'.join(claims) + '\n',
                  capture_output=True, text=True, encoding='utf-8', timeout=60)
        require(out.returncode == 0, 'independent checker failed: ' + out.stderr[-1000:])
        replay = [json.loads(line) for line in out.stdout.splitlines()]
        require(len(replay) == len(claims), 'missing replay results')
        expected = {(r['id'],r['rule']): r['fast'] for r in trials if 'proof' in r['fast']}
        for r in replay:
            a = expected.pop((r['id'], r['rule']))
            require(r['move'] == index(a['move']) and r['bound'] == a['proof']['bound']
                    and r['defenses'] == a['proof']['defenses'], 'bad certificate replay')
        require(not expected, 'unverified claims')

    # Control boards are fixed by manifest order before execution.
    for i, rule in ((0, 1), (36, 0)):
        case = data['cases'][i]
        x, y = case['target']
        scenarios = [('depth', 'fast', 6, ''), ('nodes', 'fast', 39, 'INFO MAX_NODE 3000\n'),
                     ('limit', 'fast', 39, f"INFO MAX_MOVES {len(case['history']) + 6}\n"),
                     ('blocked', 'fast', 39, f'YXBLOCK\n{x},{y}\nDONE\n')]
        if args.off:
            scenarios.append(('disabled', 'off', 39, ''))
        if args.standard and rule == 0:
            scenarios.append(('freestyle_off', 'standard', 39, ''))
        for key, tag, depth, extra in scenarios:
            response = query(getattr(args, tag), tag, args.config, case, rule, depth, extra)
            require('proof' not in response, 'guard bypass')
            require(key != 'blocked' or not response['target_chosen'], 'blocked move selected')
            controls.append(dict(id=i, rule=rule, kind=key, result=response))
    coverage = Counter((r['rule'], r['side']) for r in trials if 'proof' in r['fast'])
    print(json.dumps(dict(hashes={k: digest(p) for k, p in vars(args).items() if p},
                          time_ms=350, threads=1, max_depth=39, hash_kib=131072,
                          nonvacuous=all(coverage[rule, side] for rule in (0, 1)
                                         for side in ('black', 'white')),
                          trials=trials, controls=controls, independent_replay=replay), indent=2))


if __name__ == '__main__':
    main()
