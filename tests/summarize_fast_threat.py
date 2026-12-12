#!/usr/bin/env python3
"""Summarize already captured FastThreat diagnostics, without launching an engine."""
from collections import Counter
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys


def read(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(row) for row in path.read_text().splitlines()]


def profile(rows):
    times = sorted(row['ns'] for row in rows)
    return dict(count=len(rows), median_ns=median(times) if times else None,
                p95_ns=times[ceil(.95*len(times))-1] if times else None,
                max_ns=max(times) if times else None,
                budget_declines=sum(row['stopped'] for row in rows),
                certificates=sum(row['bound'] > 0 for row in rows))


def summarize(folder):
    boards = read(folder/'stream.json')['cases']
    protocol = read(folder/'entry.json')
    cases = lines(folder/'cases.jsonl')
    ordinary = lines(folder/'ordinary.jsonl')
    post = {(r['rule'], r['id']): r['direct_fork'] for r in read(folder/'earlier-forks.json')}
    replay = {(r['rule'], r['id']): r for r in protocol['independent_replay']}
    out = dict(distinct_boards=len(boards), engine_entries=len(protocol['trials']),
               checked_first_defenses=sum(r['defenses'] for r in replay.values()),
               opt_out_controls=len(protocol['controls']), rules={})
    for rule, key, other in ((1, 'Standard', 'cert2'), (0, 'Freestyle', 'lab')):
        group = [r for r in protocol['trials'] if r['rule'] == rule]
        data = {}
        strata = {
            'all': group,
            'prespecified': [r for r in group if r['target_certified']],
            'targets_below_30': [r for r in group if r['target_certified']
                                 and len(boards[r['id']]['history']) < 30],
            'targets_above_40': [r for r in group if r['target_certified']
                                 and len(boards[r['id']]['history']) > 40],
            **{kind:[r for r in group if r['family'] == kind]
               for kind in ('cross','fork','split','overline')}
        }
        for name, rows in strata.items():
            ids = {r['id'] for r in rows}
            target_only = [r for r in cases if r['mode'] == 'target' and r['rule'] == rule
                           and r['id'] in ids]
            proof = [r for r in rows if 'proof' in r['fast']]
            fallback = [r for r in rows if 'proof' not in r['fast']]
            supported = 0
            for r in proof:
                recorded = replay.get((rule, r['id']))
                x, y = r['fast']['move']
                if (recorded and recorded['move'] == x + 15*y and
                    recorded['bound'] == r['fast']['proof']['bound'] and
                    recorded['defenses'] == 224 - len(boards[r['id']]['history'])):
                    supported += 1
            fallback_match = sum(post.get((rule,r['id'])) == r['fast']['move'] for r in fallback)
            data[name] = dict(
                n=len(rows), prespecified_n=sum(r['target_certified'] for r in rows),
                prespecified_chosen_fast=sum(r['target_certified'] and r['fast']['target_chosen']
                                             for r in rows),
                prespecified_chosen_comparator=sum(r['target_certified'] and r[other]['target_chosen']
                                                   for r in rows),
                target_only_positive=sum(r['bound'] > 0 for r in target_only),
                any_fast_marker=len(proof), independently_replayed=supported,
                fast_proof_upper_bounds=dict(Counter(r['fast']['proof']['bound'] for r in proof)),
                comparator_cert2_marker=(sum('cert2_diagnostic' in r[other] for r in rows)
                                         if rule == 1 else None),
                no_fast_marker=len(fallback), post_hoc_direct_fork_matched_fallback=fallback_match,
                post_hoc_direct_fork_matched_comparator=sum(post.get((rule, r['id'])) == r[other]['move']
                                                             for r in fallback),
                uncovered_outputs=len(rows) - supported - fallback_match)
        workload = [r for r in ordinary if r['rule'] == rule]
        out['rules'][key] = dict(comparator=other, outcomes=data, workload_all=profile(workload),
                                 workload_with_candidates=profile([r for r in workload if r['candidates']]))
    return out


if __name__ == '__main__':
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
