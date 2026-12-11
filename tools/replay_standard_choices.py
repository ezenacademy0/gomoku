#!/usr/bin/env python3
"""Probe four known Standard positions, never playing a match. Run from repository root:
python3 tools/replay_standard_choices.py old_pbrain new_pbrain
Old and new are frozen paths, not commands. No network access or dependencies.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

POSITIONS = ((4,20), (5,35), (7,49), (8,20))
MS, HORIZON = 200, 7
FIXTURE = "abba068c5b2bea46ffe87ec13b90c00465ddf7d2ee179032bdd7142eecc63fd1"


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('old', type=Path)
    parser.add_argument('new', type=Path)
    parser.add_argument('--repo-root', type=Path, default=Path.cwd())
    args=parser.parse_args()
    src=args.repo_root.resolve()
    sys.path.insert(0,str(src/'tools'))
    import audit_standard_vcf as oracle
    from match import Brain, MatchError, req
    file=src/'analysis/standard8_positions.jsonl'
    if oracle.digest(file)!=FIXTURE:
        raise ValueError('fixture projection changed')
    games={r['id']:r for r in oracle.load_games(file)}
    paths={tag:getattr(args,tag).resolve(strict=True) for tag in ('old','new')}
    result=dict(rule='standard', board_size=15, turn_ms=MS, opponent_attacker_turn_horizon=HORIZON,
                fixture_sha256=FIXTURE, audit_script_sha256=oracle.digest(src/'tools/audit_standard_vcf.py'),
                engine_sha256={tag:oracle.digest(exe) for tag,exe in paths.items()},
                method="One fresh process, no warmup/game/retuning. Hard wall-clock budget from BOARD send until full move line (START/ABOUT outside clock); order alternates. Known historical positions, not strength evidence. Absence of a certificate means unknown.",
                rows=[])
    for i,(gid,ply) in enumerate(POSITIONS):
        g=games[gid]
        color=1+(ply-1)%2
        assert color==g['candidate_color']
        moves=g['opening']+g['moves']
        board=moves[:ply-1]
        own=opp=0
        fields=[]
        for j,p in enumerate(board):
            c=1+j%2
            m=oracle.from_xy(p)
            if (own|opp)&m: raise ValueError('repeated stone')
            if c==color: own|=m
            else: opp|=m
            if oracle.ray_win(own if c==color else opp,m):
                raise ValueError('terminal history')
            fields.append(f'{p[0]},{p[1]},{1 if color==c else 2}')
        enc=lambda bits:[oracle.xy(x) for x in oracle.members(bits)]
        row=dict(game=gid,ply=ply,candidate_color=color,historical_play=moves[ply-1],
                 candidate_wins_before=enc(oracle.ray_wins(own,opp)), opponent_wins_before=enc(oracle.ray_wins(opp,own)), probes={})
        result['rows'].append(row)
        for tag in (('new','old') if i%2 else ('old','new')):
            brain=Brain([str(paths[tag])],str(paths[tag].parent))
            try:
                if req(brain,'START 15',5000)[0]!='OK':
                    raise ValueError('START rejected')
                brain.send('INFO rule 1')
                brain.send(f'INFO timeout_turn {MS}')
                if 'name=' not in req(brain,'ABOUT',5000)[0]:
                    raise ValueError('ABOUT barrier failed')
                try:
                    text,tick=req(brain,'\n'.join(['BOARD',*fields,'DONE']),MS)
                except MatchError as e:
                    row['probes'][tag]={'status':'no_eligible_move','reason':str(e)}
                    continue
            finally: brain.close()
            if not re.fullmatch(r'[0-9]+,[0-9]+',text):
                raise ValueError(f'bad move: {text!r}')
            point=list(map(int,text.split(','))); m=oracle.from_xy(point)
            if (own|opp)&m: raise ValueError('engine returned occupied cell')
            newer=own|m
            if oracle.ray_win(newer,m):
                line=[]; label='candidate_immediate_exact_five'
            else:
                line=oracle.shortest(opp,newer,HORIZON)
                if line:
                    oracle.verify(opp,newer,line)
                    label=('opponent_immediate_exact_five' if line[0][1]==(0,) else 'opponent_direct_vcf_proved')
                else: label='unknown_no_opponent_direct_vcf_in_bound'
            row['probes'][tag]=dict(status='on_time_move', wall_ns=tick, move=point, classification=label,
                                     opponent_witness=oracle.encode(line) if line else [])
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
