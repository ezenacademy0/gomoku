#!/usr/bin/env python3
"""RootRescue-1: predeclared public replay, never a tournament or holdout test."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess as sp
import time
from threading import Timer

VERSIONS = {
    'lab': 'Gomoku-Lab 1',
    'on': 'Gomoku-Lab 1 RootRescue-1SF',
    'off': 'Gomoku-Lab 1 RootRescue-1SF disabled',
    'audit_on': 'Gomoku-Lab 1 RootRescue-1SF audit depth 17',
    'audit_off': 'Gomoku-Lab 1 RootRescue-1SF disabled audit depth 17',
}
LAB_SHA = '6600175b328f9b3cec60ef4f399b29545da3473c939dbd1f24524647e649d52b'
GAMES = {
    'G5': ('lab1-dev-500-2t/game-005.jsonl', 5,
           '7f05996a99125e04a34bd8d32efedcec5a7bc46c6669c43553a06dbb30b39379'),
    'B5': ('lab1-standard-b-20s/game-009.jsonl', 9,
           'e1fbcd26fdd41ff682c422d5354923245a41d544d0c76606a560cdafa3c27ca4'),
}
MOVE = re.compile(r'(\d+),(\d+)')
PROOF = re.compile(r'MESSAGE Rescue proof \| Depth (\d+) \| Lost (\d+) \| Reply (\d+) '
                   r'\| Bound (\d+) \| Quiet ([0-9,-]+) \| Urgent ([0-9,-]+)')
CHANGE = re.compile(r'MESSAGE Rescue change \| Lost (\d+) \| New (\d+) \| Depth (\d+) '
                    r'\| Direct ([01])')
WORK = re.compile(r'MESSAGE Rescue work \| Checks (\d+) \| Budget (\d+) \| Charged (\d+) '
                  r'\| Searches (\d+) \| Complete (\d+) \| Extra (\d+)')


def require(test, *context):
    if not test:
        raise RuntimeError(context)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def flat(x, y):
    require(0 <= x < 15 and 0 <= y < 15, 'out of range', x, y)
    return 15 * y + x


def rotate(p, t):
    x, y = p % 15, p // 15
    if t >= 4:
        x = 14 - x
    for _ in range(t % 4):
        x, y = 14 - y, x
    return flat(x,y)


def valid(history, rule):
    grid = {}
    for i, p in enumerate(history):
        require(0 <= p < 225 and p not in grid, 'invalid history')
        grid[p] = i % 2
        for dx, dy in ((1,0),(0,1),(1,1),(1,-1)):
            n = 1
            for side in (-1,1):
                x, y = p % 15, p // 15
                while True:
                    x, y = x + side * dx, y + side * dy
                    if not (0 <= x < 15 and 0 <= y < 15 and grid.get(15*y+x) == i % 2):
                        break
                    n += 1
            if n == 5 or (rule == 0 and n > 5):
                return False
    return True


def histories(public):
    sources, histories = {}, {}
    for key, (relative, game, manifest) in GAMES.items():
        src = public/'benchmarks'/relative
        sources[relative] = sha(src)
        rows = [json.loads(s) for s in src.read_text().splitlines()]
        require(rows[0]['game'] == game and rows[0]['manifest_sha256'] == manifest,
                'wrong public input')
        targets = (70,72) if key == 'G5' else (21,33,45,57)
        prefixes, history = {}, []
        pending = False
        for row in rows:
            if row['t'] == 'intent':
                require(not pending, 'overlapping public intent')
                n = row['ply'] - 1
                parts = row['command'].splitlines()
                if parts[0] == 'BOARD':
                    require(parts[-1] == 'DONE' and len(parts) == n + 2, 'bad public board')
                    cells = [list(map(int, line.split(','))) for line in parts[1:-1]]
                    require(all(c == 1 + (i+n)%2 for i, (_,_,c) in enumerate(cells)),
                            'history colors')
                    board = [flat(x,y) for x,y,_ in cells]
                    if history:
                        require(history == board,'board replay mismatch')
                    history = board
                else:
                    require(history and parts == [f'TURN {history[-1]%15},{history[-1]//15}'],
                            'TURN mismatch')
                require(len(history) == n and row['color'] == 1+n%2,'public intent drift')
                if n in targets:
                    require(n not in prefixes and valid(history,1),'bad public position')
                    prefixes[n] = history[:]
                if n == targets[-1]:
                    break
                pending = True
            elif row['t'] == 'move':
                require(pending and row['ply'] == len(history)+1
                        and row['color'] == 1+len(history)%2,'public reply drift')
                history.append(flat(*row['xy']))
                pending = False
        require(sorted(prefixes)==list(targets), 'missing public prefix')
        histories[key] = prefixes
    require(histories['G5'][72][:-2] == histories['G5'][70]
            and histories['G5'][72][-2:] == [flat(3,11),flat(8,9)], 'reference line drift')
    return histories, sources


def schedule(public):
    h, sources = histories(public)
    g = h['G5'][70]
    pairs, excluded = [], []

    def add(group, history, ms, rule=1, depth=39, extra='', t=None, names=('lab','on'),
            blocked=-1):
        i = len(pairs)
        if not valid(history,rule):
            excluded.append(dict(group=group, count=len(history), rule=rule, reason='ended'))
            return
        reverse = i % 2
        if group == 'known-timed':
            reverse = (t + int(ms == 350)) % 2
        if group == 'public-B5':
            reverse = (len(history) // 12 + rule) % 2
        pairs.append(dict(id=i, group=group, history=history, rule=rule, depth=depth,
                          ms=ms, extra=extra, orientation=t, blocked=blocked,
                          engines=list(names[::-1] if reverse else names)))

    # Matched single-iteration probes use a special, clearly labeled build;
    # they are never pooled with ordinary-clock results.
    for t in range(8):
        add('known-iteration', [rotate(p,t) for p in g], 3000, t=t,
            names=('audit_off','audit_on'))
    for ms in (160,350):
        for t in range(8):
            add('known-timed', [rotate(p,t) for p in g], ms, t=t)
    for n in (21,33,45,57):
        for rule in (1,0):
            add('public-B5', h['B5'][n],350,rule=rule)
    for label, kwargs in (
        ('short', dict(depth=10)),
        ('restricted', dict(extra='INFO MAX_MOVES 73\n')),
        ('nodes', dict(extra='INFO MAX_NODE 3000\n')),
        ('blocked', dict(extra='YXBLOCK\n3,11\nDONE\n',blocked=flat(3,11))),
        ('disabled', dict(names=('lab','off'))),
        ('tiny-time', dict()),
    ):
        add('control-'+label,g,80 if label == 'tiny-time' else 350,**kwargs)
    return dict(cases=pairs, excluded=excluded, sources=sources)


def query(engine, cfg, case):
    n = len(case['history'])
    warm = (f"START 15\nINFO RULE {case['rule']}\nINFO THREAD_NUM 1\n"
            f"INFO TIMEOUT_TURN {case['ms']}\nINFO TIMEOUT_MATCH 0\n"
            f"INFO MAX_DEPTH {case['depth']}\nINFO HASH_SIZE 131072\n"
            "INFO PONDERING 0\nINFO USEDATABASE 0\nINFO STRENGTH 100\n"
            "YXBOARD\n7,7,1\n8,7,2\nDONE\nTRACESEARCH\nYXHASHCLEAR\nRESTART\nABOUT\n")
    request = case['extra'] + 'BOARD\n' + ''.join(
        f'{p%15},{p//15},{1+(n+i)%2}\n' for i,p in enumerate(case['history'])) + 'DONE\n'
    p = sp.Popen([str(engine.resolve()), '--config', str(cfg.resolve())],
                 cwd=cfg.resolve().parent, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.STDOUT,
                 text=True, encoding='utf-8')
    watchdog = Timer(10 + case['ms']/1000,p.kill)
    watchdog.start()
    lines = []
    try:
        p.stdin.write(warm)
        p.stdin.flush()
        for raw in p.stdout:
            line = raw.strip()
            lines.append(line)
            if line.startswith('name='):
                break
        require(lines and lines[-1].startswith('name='), 'failed startup', lines[-8:])
        marker = len(lines)
        start = time.monotonic_ns()
        p.stdin.write(request)
        p.stdin.flush()
        for raw in p.stdout:
            line = raw.strip()
            lines.append(line)
            if MOVE.fullmatch(line):
                break
        elapsed = time.monotonic_ns() - start
        require(len(lines)>marker and MOVE.fullmatch(lines[-1]), 'missing coordinate', lines[-8:])
        p.stdin.write('END\n')
        p.stdin.flush()
        require(p.wait(timeout=4) == 0, 'nonzero exit')
        return dict(lines=lines, marker=marker, elapsed_ns=elapsed)
    finally:
        watchdog.cancel()
        if p.poll() is None:
            p.kill()
            p.wait()
        p.stdin.close()
        p.stdout.close()


def hints(s):
    a = [] if s == '-' else [int(x) for x in s.split(',')]
    require(len(a) <= 450 and all(0 <= x < 225 for x in a), 'bad hint')
    return a


def parse(tag, case, receipt):
    lines = receipt['lines']
    marker = receipt['marker']
    require(0 < marker < len(lines) and VERSIONS[tag]+'"' in lines[marker-1], 'identity', tag)
    require(not any(x.startswith(('ERROR','UNKNOWN','MESSAGE Unknown')) for x in lines),
            'protocol error', tag)
    require(any('mix9svq' in x.lower() and 'load weight' in x.lower() for x in lines[:marker]),
            'missing model load', tag)
    require(0 < receipt['elapsed_ns'] <= (case['ms'] + 150) * 1000000, 'clock', case['id'], tag)
    match = MOVE.fullmatch(lines[-1])
    require(match, 'no reply')
    move = flat(*map(int,match.groups()))
    occupied = set(case['history'])
    require(move not in occupied and move != case['blocked'], 'illegal move', move)
    answers = dict(move=move, proofs=[], elapsed_ns=receipt['elapsed_ns'])
    for line in lines[marker:]:
        if not line.startswith('MESSAGE Rescue '):
            continue
        require(tag in ('on','audit_on') and not case['group'].startswith('control-'),
                'inactive proof', line)
        if line == 'MESSAGE Rescue audit | Restored depth 17':
            require(tag == 'audit_on' and 'restored' not in answers, 'bad audit marker')
            answers['restored'] = True
        elif m := PROOF.fullmatch(line):
            d,p,q,b = map(int,m.groups()[:4])
            require(12 <= d <= case['depth'] and p != q and all(
                0 <= x < 225 and x not in occupied for x in (p,q)), 'bad proof position')
            require(6 <= b <= min(40,case['depth'],225-len(occupied)) and b%2 == 0, 'bound')
            require(tag != 'audit_on' or d == 17,'wrong sampled iteration')
            answers['proofs'].append(dict(depth=d, lost=p, reply=q, bound=b,
                                          quiet=hints(m[5]), urgent=hints(m[6])))
        elif m := CHANGE.fullmatch(line):
            d = list(map(int,m.groups()))
            require('change' not in answers and d[0] != d[1] and d[1] == move, 'bad override')
            answers['change'] = dict(lost=d[0], new=d[1], depth=d[2], direct=d[3])
        elif m := WORK.fullmatch(line):
            checks,budget,charged,searches,finished,extra = map(int,m.groups())
            require('work' not in answers and 1 <= checks <= 7 and 8 <= budget <= 100
                    and charged >= checks and 0 <= finished <= searches <= 2
                    and searches <= len(answers['proofs']), 'invalid work summary', line)
            answers['work'] = dict(checks=checks, budget=budget, charged=charged,
                                   searches=searches, finished=finished, extra=extra)
        else:
            raise RuntimeError(('unparsed rescue marker',line))
    if tag == 'audit_on':
        require(answers.get('restored'), 'did not reach the sampled complete iteration')
    if answers['proofs']:
        require('work' in answers, 'missing work summary')
    if c := answers.get('change'):
        require(answers['work']['finished'] and any(
            r['lost']==c['lost'] and r['depth']==c['depth'] for r in answers['proofs']),
            'unwitnessed change')
        require(all(r['lost'] != move for r in answers['proofs']), 'known lost replacement')
    return answers


def audit(data, journal, checker):
    saved = [json.loads(x) for x in journal.read_text().splitlines()]
    require(saved[0]['schedule'] == data and saved[0]['hashes']['checker'] == sha(checker),
            'schedule or checker mismatch')
    require(saved[0]['hashes']['lab'] == LAB_SHA, 'wrong Lab 1')
    count = 1
    report = []
    replay_cache = {}
    for case in data['cases']:
        row = dict(id=case['id'],group=case['group'],rule=case['rule'], ms=case['ms'],
                   ply=len(case['history'])+1, orientation=case['orientation'])
        out = {}
        for tag in case['engines']:
            x = saved[count]
            count += 1
            require((x['id'],x['tag']) == (case['id'],tag), 'journal order')
            out[tag] = parse(tag,case,x)
        row['answers'] = out
        trial = out.get('on') or out.get('audit_on') or out.get('off')
        base = out.get('lab') or out.get('audit_off')
        if case['group'].startswith('control-'):
            row['same_move'] = trial['move'] == base['move']
        if case['orientation'] is not None:
            bad = rotate(flat(3,11),case['orientation'])
            row['lab_known_loss'] = base['move'] == bad
            row['new_known_loss'] = trial['move'] == bad
        change = trial.get('change')
        for proof in trial['proofs']:
            used = change and (change['lost'],change['depth']) == (proof['lost'],proof['depth'])
            alt = trial['move'] if used else -1
            body = [case['rule'],proof['lost'],proof['reply'],proof['bound'],len(case['history']),
                    len(proof['quiet']),len(proof['urgent']),alt,
                    *case['history'],*proof['quiet'],*proof['urgent']]
            key = tuple(body)
            if key not in replay_cache:
                request = ' '.join(map(str,[0,*body]))+'\n'
                run = sp.run([str(checker.resolve())], input=request, capture_output=True,
                             text=True, timeout=90)
                require(run.returncode == 0,'independent proof failure',case['id'],run.stderr)
                replay_cache[key] = json.loads(run.stdout)
            r = replay_cache[key]
            require(0 < r['proof'] <= proof['bound']
                    and r['first_defenses'] == 223-len(case['history']), 'replay coverage')
            proof['replay'] = r
            if used:
                require(not change['direct'] or r['direct'], 'unsupported direct disruption')
                row['same_attack_reproves'] = r['same_attack_on_alternative'] > 0
                row['different_from_losing_baseline'] = base['move'] == change['lost']
        report.append(row)
    require(count == len(saved),'unexpected extra entries')

    summary = {}
    for name in ('known-iteration','known-timed','public-B5'):
        v = [x for x in report if x['group']==name]
        summary[name] = dict(
            pairs=len(v),
            proofs=sum(len((x['answers'].get('on') or x['answers']['audit_on'])['proofs']) for x in v),
            changes=sum('same_attack_reproves' in x for x in v),
            against_same_losing_baseline=sum(x.get('different_from_losing_baseline',False) for x in v),
            old_attack_still_proves=sum(x.get('same_attack_reproves',False) for x in v),
            newly_chose_known_loss=sum(x.get('new_known_loss',False) and
                                       not x.get('lab_known_loss',False) for x in v),
            corroborated_loss_avoided=sum(x.get('different_from_losing_baseline',False) and
                not x.get('same_attack_reproves',True) and not x.get('new_known_loss',False)
                for x in v))
    adverse = any(v['old_attack_still_proves'] or v['newly_chose_known_loss']
                  for v in summary.values())
    timed = sum(summary[k]['corroborated_loss_avoided'] for k in ('known-timed','public-B5'))
    decision = ('reject-regression' if adverse else 'further-diagnostics-only' if timed
                else 'no-normal-clock-evidence')
    return dict(journal_sha256=sha(journal), hashes=saved[0]['hashes'], summary=summary,
                decision=decision,
                zero_games=True, replacement_wdl_proven=False, excluded=data['excluded'], rows=report)


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('--public',type=Path,required=True)
    a.add_argument('--journal',type=Path,required=True)
    a.add_argument('--checker',type=Path,required=True)
    a.add_argument('--replay-only',action='store_true')
    for tag in (*VERSIONS,'config'):
        a.add_argument('--'+tag.replace('_','-'),type=Path)
    args = a.parse_args()
    plan = schedule(args.public)
    if not args.replay_only:
        engines = {k:getattr(args,k) for k in VERSIONS}
        require(args.config and all(engines.values()),'provide all four variants, Lab 1 and config')
        digests = {k:sha(v) for k,v in dict(engines,checker=args.checker,config=args.config).items()}
        require(digests['lab'] == LAB_SHA and len(set(digests.values())) == len(digests),
                'incorrect or duplicate artifact')
        with args.journal.open('x',encoding='utf-8') as out:
            out.write(json.dumps(dict(schedule=plan,hashes=digests))+'\n')
            out.flush()
            for case in plan['cases']:
                for tag in case['engines']:
                    try:
                        receipt = query(engines[tag],args.config,case)
                        out.write(json.dumps(dict(id=case['id'],tag=tag,**receipt))+'\n')
                        out.flush()
                        parse(tag,case,receipt)
                    except Exception as error:
                        out.write(json.dumps(dict(id=case['id'],tag=tag,error=repr(error)))+'\n')
                        out.flush()
                        raise
    result = audit(plan,args.journal,args.checker)
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
