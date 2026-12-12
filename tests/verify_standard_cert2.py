#!/usr/bin/env python3
"""Matched Cert-1 / Cert-2 solver tests. No match results or held-out game logs.

Write output to a new file. At 350ms the 1/12 search-start cap is unchanged.
Failures and ordinary alpha-beta choices are recorded even if no proof fires.
"""
import argparse
import hashlib
import json
from pathlib import Path

from standard_proof_synthetic import fingerprint, generate, replay_first_defenses, verify_loss
from verify_standard_proof import fixture, require, run, transform


def sha256(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def signature(answer):
    proof = answer['proof']
    return (answer['move'], proof['plies_at_most'], proof['nodes'])


def checked(binary, tag, config, board, ms, wanted, bound, loss=False):
    answer = run(binary, config, board, ms=ms)
    version = {'cert1': 'Cert-1', 'cert2': 'Cert-2', 'audit': 'Cert-2 audit'}[tag]
    require(('Gomoku-Lab 1 ' + version + '"') in answer.pop('identity'), 'wrong engine', tag)
    if loss:
        require('proof' not in answer, 'claimed a win on an independently lost position', answer)
        return answer
    answer['target_chosen'] = answer['move'] == wanted
    if 'proof' in answer:
        # An independent <=N witness supports the same root with a weaker
        # upper bound, never a shorter bound or a different root.
        answer['independent_bound_covers_claim'] = (
            answer['target_chosen'] and answer['proof']['plies_at_most'] >= bound)
    return answer


def trial(args, board, wanted, bound, ms, i, audit, loss=False):
    order = ['cert1', 'cert2'] if i % 2 == 0 else ['cert2', 'cert1']
    if audit and args.audit:
        order.append('audit')
    row = dict(turn_ms=ms, order=order, target=wanted, anchor_bound=bound)
    proved = []
    for tag in order:
        row[tag] = checked(getattr(args, tag), tag, args.config, board, ms, wanted, bound, loss)
        if 'proof' in row[tag]:
            proved.append(signature(row[tag]))
    require(len(set(proved)) <= 1, 'certificate or traversal changed', i, row)
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cert1', type=Path, required=True)
    ap.add_argument('--cert2', type=Path, required=True)
    ap.add_argument('--audit', type=Path)
    ap.add_argument('--config', type=Path, required=True)
    ap.add_argument('--synthetic', type=Path, required=True)
    ap.add_argument('--repeats', type=int, default=2)
    ap.add_argument('--section', choices=['known', 'synthetic', 'all'], default='all')
    args = ap.parse_args()
    require(1 <= args.repeats <= 5, 'invalid repetition count')
    cases = json.loads(args.synthetic.read_text())
    require(len(cases['cases']) == 32, 'expected fixed 32-case collection')
    require(json.loads(json.dumps(generate(32))) == cases, 'not the predeclared synthetic set')
    require(len({fingerprint(c) for c in cases['cases']}) == 32, 'duplicate symmetric board')
    require(len({fingerprint(c['loss']) for c in cases['cases']}) == 32, 'duplicate loss board')
    branches = 0
    for case in cases['cases']:
        branches += replay_first_defenses(case)
        verify_loss(case['loss'])

    result = dict(first_defenses=branches, threads=1, max_depth=39, hash_kib=131072, synthetic_sha256=sha256(args.synthetic),
                  binaries={k: sha256(getattr(args, k)) for k in ('cert1', 'cert2', 'audit')
                            if getattr(args, k)}, known=[], synthetic=[])
    if args.section != 'synthetic':
        source = fixture()
        # Separate the short-clock question from the geometry/identity control.
        for ms in (350, 3000):
            for repeat in range(args.repeats if ms == 350 else 1):
                for t in range(8):
                    moves = [transform(p, t) for p in source]
                    row = trial(args, moves[:-1], moves[-1], 29, ms, t + repeat,
                                audit=(ms == 3000))
                    row.update(symmetry=t, repeat=repeat)
                    if ms == 3000:
                        for tag in row['order']:
                            require('proof' in row[tag] and row[tag]['target_chosen'],
                                    'long-clock proof regression', tag, row)
                    result['known'].append(row)
    if args.section != 'known':
        for i, case in enumerate(cases['cases']):
            board = [tuple(p) for p in case['history']]
            positive = trial(args, board, tuple(case['target']), 7, 350, i, audit=True)
            loss = [tuple(p) for p in case['loss']['history']]
            negative = trial(args, loss, None, None, 350, i + 1, audit=True, loss=True)
            result['synthetic'].append(dict(id=i, side=case['side'], positive=positive, loss=negative))
        result['coverage'] = {}
        for tag in result['synthetic'][0]['positive']['order']:
            counts = {}
            for side in ('black', 'white'):
                answers = [r['positive'][tag] for r in result['synthetic'] if r['side'] == side]
                hits = sum('proof' in a for a in answers)
                supported = sum(a.get('independent_bound_covers_claim', False) for a in answers)
                counts[side] = dict(total=len(answers), declined=len(answers)-hits,
                                    supported=supported, needs_review=hits-supported)
            counts['both_sides_covered'] = all(counts[s]['supported'] for s in ('black', 'white'))
            result['coverage'][tag] = counts
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
