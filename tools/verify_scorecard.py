#!/usr/bin/env python3
"""Read-only receipt and board replay for the pinned public Rapfi rule scorecard."""
import sys
sys.dont_write_bytecode = True

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import match
import verify_margin_standard_diagnostic as margin_diagnostic
import verify_assisted_rif
import verify_deep_standard_diagnostic as deep_diagnostic
import pro_game_v2
import pro_pair_diagnostic
import renju_placement_diagnostic
import swap2
import verify_pro_pair_17e47ed0

ROOT = Path(__file__).resolve().parents[1]
RAPFI = 'b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801'
M1 = 'ce1c0f791d7285e6088ad8de028336cc17f50b046d1cc19b840d373b1d50381a'
FREE2 = 'bdb7dbe9611e69d6827625e5358fe3ec9e8872051cbb760c71789f99f3e568d7'
STD3 = '3d14ce1f76173a170e16fed0acc31d66e7d854334bd21de6bbb888e04f3b3f47'
REN = '29a5e9a2ad8f91899d86cf6851d26b8e017f0b23ae5e1f060e046483268e4e9d'
PRO2 = '811c02dc78fa20e37c5d08327aec034706c88c294f2466b8c5a0158151f3b122'
STD_SCOPE = 'c72bdfc4a6de9483be8f1bdb165a36d1466533015926c64dda72fe43d2693e8d'

# Evidence bytes, NOT the result strings printed by the original runners.
FILES = {
    'standard-20s-interrupted.jsonl': '62078e021b1c784e78215e01a7af0ab953a9705319e088cae7e33cea917c8d92',
    'standard-20s-game09-partial.jsonl': '39dccd6a0affe99bbf95983f2767e560dc0f72669a98e384a530af8c950fa178',
    'freestyle-smoke-500ms.jsonl': 'b9506197aa0ecc71c8aeee30ebf91f0acd8b337a0b74613851ce2a1553b94c48',
    'freestyle-search-v2-500ms.jsonl': 'd2564932c796286dcc3da8183982b98522450ba74b3f0f6d1b1477c2d1d58412',
    'standard-deep-v3-500ms.jsonl': '27a3e23e928a1446fb7613e12581bf439122529383558361c5a0f3afdb654943',
    'standard-deep-v3-500ms-game01-void.jsonl': '12f01598f9f78b98cddfc3ae3d31ffe9b20bf13f4608509e006fab0b0a2e2735',
    'standard-deep-v3-500ms-status.json': '0c50d91dd9aa84413d6b8e2d364f04ce946ed2f9622ba4fb4caa3bb1d57e74bf',
    'swap2-diagnostic.json': '1e35d6c95794c8081cba5c5cff5ccc47c96b0904b9e802aa3f388731ee2c18ed',
}
SEALED = {
    'ordinary-renju-29a5e9a2-500ms': ('761782e6c5a4b1a35b00e476e8a8400156278ea0aab67c4db0414e9873a0d398','d72d845aa4f06e38154a50b08e87cefe4fa98599faa2304842c1946815888086'),
    'pro-longpro-29a5e9a2-500ms': ('997d32126a8594584c4b295a93db62e4a4655c0abb22e43dcdc62069daf90e57','092f65eed3f599f3643e6624cb6789216be660878110b4ab0b81813a16da6e57'),
    'pro-longpro-811c02dc-v2-500ms': ('17e47ed0f8d2bc0fd7999096b3226b312a66646f2b3457abd640925f6a3df753','4838d4535a635a95727fe947aef5857c5a1160f81be2a9664df19414766dfc5e'),
}
# Anchors independently checked before any ledger entry was activated.
DEEP_NATIVE = {'standard-deep-08b0e60f-2500ms': {
    'scope':'cdb232047a68db5d6bbaf239110eb933af7f783f64c139e3a462c8a9ba8386db',
    'pre':'b75eb1c259ee2f36e70e91fb1763e4c4a2d43cf49c18a6b8d311befb1ab7df27',
    'seal':'83b1fc4f01d9ef879d60506c4bc9a4e4cdc2b931082c0b9029002a650b929648',
    'phase':'series',
    'driver':'7ecf13007ae143d638db9c875dc40c9d59d7dc2e4f256f0a26dc413a57040bd1'}}
MARGIN_NATIVE = {'standard-deep-08b0e60f-margin-3000-2300': {
    'scope':'a2e11863fc24eaeb0524e72da1223a275d97bce48932673d8c70981bae96b082',
    'pre':'824345b7fdef3dcc694147485cdc5b3e43eb5a9c0acf658da72dd5c7a1117bf9',
    'seal':'9549107e76ad015aebc2cbe44a205dc00ddf051bf87e7fd29907033645f1b87e'}}
EXCLUDED = {'ladder-own-vcf-vs-m1-standard-200ms':'candidate vs candidate, no Rapfi',
            'value-only-85a23307-vs-control-200ms-stopped':'candidate vs candidate, no scored move',
            'policy-only-24680073-vs-control-200ms-stopped':'candidate vs candidate; stopped, no complete pair'}
UNSUPPORTED = ['Taraguchi-10','Soosõrv-8','Yamaguchi','RIF championship opening','Caro / Gomoku+']
NO_20S = ['Freestyle','Swap2','ordinary Renju placement','Pro','Long Pro',*UNSUPPORTED]


def need(ok, message):
    if not ok:
        raise ValueError(message)


def rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def obj(path):
    return json.loads(path.read_bytes())


def pin(path, digest):
    need(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest,
         'missing/changed evidence: ' + path.name)


def entry(number, color, plies, status, note=None):
    need(status in ('win','draw','loss','unscored','unstarted'), 'unknown disposition')
    return dict(fixture=number, color={1:'B',2:'W'}[color], plies=plies, result=status,
                **({'reason':note} if note else {}))


def ledger(name, rule, candidate, nominal, hard, threads, games, sources, scope=None):
    scored = [g for g in games if g['result'] in ('win','draw','loss')]
    need(len({g['fixture'] for g in scored})==len(scored), 'fixture scored twice')
    counts = Counter(g['result'] for g in scored)
    full_20s=(nominal==hard==20000 and len(scored)==10 and
              all(sum(g['color']==side for g in scored)==5 for side in ('B','W')) and
              len(scored)==len(games))
    return dict(profile=name, rule=rule, candidate_sha256=candidate, nominal_ms=nominal,
                hard_ms=hard, rapfi_threads_requested=threads, played=dict(
                    wins=counts['win'], draws=counts['draw'], losses=counts['loss'],
                    black=sum(g['color']=='B' for g in scored), white=sum(g['color']=='W' for g in scored)),
                attempts=games, complete_20s_qualifier=full_20s, scope_sha256=scope,
                sources=['benchmarks/'+p for p in sources])


def check_flat(m, rule, candidate, hard, threads, planned):
    need((m['rule'],m['candidate_sha256'],m['opponent_sha256'],m['size'],m['games'],m['turn_ms'],
          m['opponent_info'],m['release']) ==
         (rule,candidate,RAPFI,15,planned,hard,['strength 100',f'thread_num {threads}','pondering 0'],'250615'),
         'unexpected recorded rule, binaries, settings or declared fixture count')


def partial(path, idx, m, scope=None):
    recs = rows(path)
    if scope:
        h = recs.pop(0)
        need(h['scope_sha256']==scope and h['scored'] is False and h['fixture']==idx and h['last_ply']==31,
             'wrong void disposition')
    h = recs.pop(0)
    need(h.get('fixture',h.get('game_id'))==idx, 'wrong partial fixture')
    op = h['opening']; moves=[]
    for j,r in enumerate(recs,len(op)+1):
        need(r['ply']==j and r['color']==1+(j-1)%2,'partial ledger discontinuity')
        moves.append([*r['xy'],r['ns']])
    g = dict(type='game',id=idx,pair=(idx+1)//2,candidate_color=h['candidate_color'],
             opening=op,moves=moves,status='incomplete',winner=0)
    need(match.validate_game(g,m,idx-1)=='incomplete','void already terminal')
    return len(op)+len(moves)


def flat(base, file, rule, candidate, hard, threads, planned):
    path=base/file; m,*games=rows(path); check_flat(m,rule,candidate,hard,threads,planned)
    a=match.audit(path); attempts=[]
    for i,g in enumerate(games):
        result=match.validate_game(g,m,i)
        need(any('mix9svq'+rule in s for s in g['diagnostics']['opponent']), 'missing recorded rule-specific NNUE')
        plies=len(g['opening'])+len(g['moves'])
        if result=='incomplete':
            need(file=='standard-deep-v3-500ms.jsonl' and i==2 and plies==11 and
                 g['to_move']==2 and g['scored'] is False and g['worker_exit']==2 and
                 g['error']=='engine response exceeded wall-clock deadline', 'unexpected technical stop')
            attempts.append(entry(i+1,g['candidate_color'],plies,'unscored','Rapfi White timed out on ply 12; no forfeit'))
        else:
            attempts.append(entry(i+1,g['candidate_color'],plies,result))
    counts=Counter(g['result'] if g['result']!='unscored' else 'incomplete' for g in attempts)
    need(dict(counts)==a['counts'] and a['ten_game_score']=='ineligible','replayed/claimed counts or eligibility disagree')
    sources=[file]
    if hard==20000:
        side='standard-20s-game09-partial.jsonl'; p=partial(base/side,9,m)
        need(p==27 and len(games)==8,'wrong interrupted fixture length/count')
        attempts += [entry(9,1,p,'unscored','host lost; no terminal record'),entry(10,2,None,'unstarted')]
        sources.append(side)
    elif candidate==STD3:
        side='standard-deep-v3-500ms-game01-void.jsonl'; disp='standard-deep-v3-500ms-status.json'
        d=obj(base/disp); s=d['summary']
        need(d['rule']==rule and d['scope_sha256']==m['scope_sha256']==STD_SCOPE and
             d['may_resume'] is False and d['next_permitted_fixture'] is None and
             d['candidate_sha256']==candidate and (s['candidate_wins'],s['candidate_losses'],s['draws'],s['scored'])==(0,counts['loss'],0,2) and
             d['artifact_sha256']=={n:FILES[n] for n in (side,file)},'historical status vs replay mismatch')
        p=partial(base/side,1,m,STD_SCOPE)
        need(p==31 and len(games)==3,'wrong void prefix length/count')
        attempts.insert(0,entry(1,1,p,'unscored','first attempt; host lost before terminal'))
        attempts.append(entry(4,2,None,'unstarted'));sources += [side,disp]
    else:
        need(len(games)==planned==2,'missing Freestyle fixture')
    return ledger(file.split('.')[0],rule,candidate,hard,hard,threads,attempts,sources,m.get('scope_sha256'))


def swap(base):
    file='swap2-diagnostic.json'; d=obj(base/file); cfg=d['configuration']
    need((cfg['nominal_turn_ms'],cfg['hard_wall_ms'],cfg['threads_per_engine'],cfg['opponent_strength'],cfg['pondering'])==(150,3000,1,100,False),'wrong Swap2 budget/strength')
    attempts=[]
    for i,g in enumerate(d['games']):
        need(g['opener']==('candidate','rapfi')[i] and g['binary_sha256']=={'candidate':M1,'rapfi':RAPFI} and
             g['rule']=='exact-five swap2' and (g['nominal_ms'],g['wall_timeout_ms'])==(150,3000),'wrong Swap2 identity')
        events=iter(g['decisions'])
        def decision(who,stones):
            ev=next(events,None)
            need(ev and (ev['actor'],ev['stones_before'])==(who,len(stones)), 'invalid Swap2 decision')
            return ev['reply']
        o=swap2.negotiate(decision,g['opener'])
        need(next(events,None) is None and (o.black,o.white)==(g['black'],g['white']) and list(map(list,o.stones))==g['opening'],'wrong negotiated colors/opening')
        board={}; winner=0
        placements=[[x,y,None] for x,y in o.stones]+g['events']
        for j,(x,y,ns) in enumerate(placements):
            need(not winner and all(type(v) is int and 0<=v<15 for v in (x,y)) and (x,y) not in board,'illegal or post-terminal Swap2 move')
            if j>=len(o.stones):
                need(type(ns) is int and 0<ns<=3000*1000000,'Swap2 hard clock exceeded')
            c=1+j%2; board[x,y]=c
            if match.wins(board,x,y,'standard'):winner=c
        need(winner in (1,2) and (o.black,o.white)[winner-1]==g['winner'],'wrong Swap2 winner')
        attempts.append(entry(i+1,1 if o.black=='candidate' else 2,len(board),'win' if g['winner']=='candidate' else 'loss'))
    out=ledger('swap2-short','swap2',M1,150,3000,1,attempts,[file])
    a=out['played'];need(len(attempts)==2 and d['record']==dict(candidate=a,acceptance_games=0),'Swap2 score claim not supported by replay')
    return out


def series(base, name):
    e=base/name; scope,receipt=SEALED[name]
    pin(e/'manifest.json',scope);pin(e/'receipt.json',receipt)
    m=obj(e/'manifest.json'); sources=[name+'/manifest.json',name+'/receipt.json']
    if name.startswith('ordinary-renju'):
        a=renju_placement_diagnostic.audit(e,scope)
        need(a['status']=='COMPLETE' and a['scored']==2 and a['reason'] is None and
             m['candidate_sha256']==REN and m['official'][renju_placement_diagnostic.ENGINE]==RAPFI,'Renju profile or replay failed')
        games=[]
        for p in sorted(e.glob('game-*.jsonl')):
            g=rows(p)[-1]['game'];score=renju_placement_diagnostic.replay(g,len(games))
            games.append(entry(g['id'],g['candidate_color'],len(g['moves']),score))
        need(a['counts']=={s:sum(g['result']==s for g in games) for s in ('win','draw','loss')}, 'Renju summary inconsistent')
        return [ledger(name,'ordinary-renju-placement',REN,500,500,1,games,sources,scope)]
    if name=='pro-longpro-29a5e9a2-500ms':
        a=pro_pair_diagnostic.audit(e,scope);g=a['games'][0]
        need(a['status']=='STOPPED' and a['not_started']==[2,3,4] and len(a['games'])==1 and
             g['status']=='incomplete' and g['plies']==3 and g['terminal_color'] is None and
             g['reason'].startswith('rapfi ply 4: invalid move') and m['candidate']==REN and m['rapfi']==RAPFI,'unexpected v1 stop or profile')
        planned=m['fixtures'];attempts=[entry(1,g['candidate_color'],g['plies'],'unscored',g['reason'])]
        attempts.extend(entry(s['number'],s['color'],None,'unstarted') for s in planned[1:])
        candidate=REN;nom=500
    else:
        main=pro_game_v2.audit(e,scope);other=verify_pro_pair_17e47ed0.main(e)
        need(other['state']==main['state']=='complete' and m['candidate']==PRO2 and m['opponent']==RAPFI,'Pro v2 profile')
        attempts=[]; planned=m['slots']
        for i,(g,h) in enumerate(zip(main['slots'],other['games'])):
            s=g['slot']
            need((s['number'],s['variant'],s['side'],g['plies'],g['winner'],g['status'],g['outcome'])==
                 (i+1,h['variant'],h['side'],h['plies'],h['winner'],h['status'],h['outcome']),'v2 independent replay disagrees')
            attempts.append(entry(i+1,h['side'],h['plies'],{'candidate_win':'win','candidate_loss':'loss','draw':'draw'}[h['outcome']]))
        candidate=PRO2;nom=420
    need(len(planned)==len(attempts)==4,'unaccounted Pro slot')
    return [ledger(name,variant,candidate,nom,500,1,
                   [g for s,g in zip(planned,attempts) if s['variant']==variant],sources,scope)
            for variant in ('pro','long-pro')]


def unique(records):
    # Pro/Long Pro can share a scope, but never a scored or attempted slot.
    seen=set()
    for r in records:
        for n in {g['fixture'] for g in r['attempts']}:
            key=(r['sources'][0],n)
            need(key not in seen,'duplicate dataset/fixture')
            seen.add(key)


def verify(base):
    # A new machine-readable benchmark is a review event, not an implicit result or silent exclusion.
    inventory={p.name for p in base.iterdir() if p.is_dir() or p.suffix in ('.json','.jsonl')}
    need(inventory==set(FILES)|set(SEALED)|set(EXCLUDED)|{verify_assisted_rif.FOLDER}|set(DEEP_NATIVE)|set(MARGIN_NATIVE),'benchmark inventory changed; review new/missing dataset')
    for file,digest in FILES.items():pin(base/file,digest)
    records=[flat(base,'standard-20s-interrupted.jsonl','standard',M1,20000,9,10),
             flat(base,'standard-deep-v3-500ms.jsonl','standard',STD3,500,1,4),
             flat(base,'freestyle-smoke-500ms.jsonl','freestyle',M1,500,1,2),
             flat(base,'freestyle-search-v2-500ms.jsonl','freestyle',FREE2,500,1,2),swap(base)]
    for n in SEALED:records.extend(series(base,n))
    records.extend(deep_diagnostic.verify(base,n,v,ledger,entry) for n,v in DEEP_NATIVE.items())
    records.extend(margin_diagnostic.verify(base,n,v,ledger,entry) for n,v in MARGIN_NATIVE.items())
    unique(records)
    passed=sorted({r['rule'] for r in records if r['complete_20s_qualifier'] and r['played']['wins']>=9})
    std=records[0]['played']
    need(std==dict(wins=0,draws=0,losses=8,black=4,white=4) and not passed,'archived Standard score changed')
    return dict(schema=1,opponent={'release':'250615','recorded_binary_sha256':RAPFI,'strength_requested':100,'pondering':False},
                passed_rules=passed,standard_20s='incomplete; 8 losses already preclude 9 wins in this 10-game schedule',
                rules_without_completed_20s_games=NO_20S,pinned_release_without_full_native_benchmark=UNSUPPORTED,
                adapter_only=['Pro','Long Pro'],
                rule_support_sources=['docs/rapfi.md','docs/renju-offer-support.md','docs/pro-game-v2.md'],
                excluded_from_rapfi={f'benchmarks/{n}/':v for n,v in EXCLUDED.items()},
                limits=['Offline replay of pinned public evidence, not a new game, remote binary attestation or verification of the latest upstream release.',
                        'Swap2 negotiations are untimed in this export; normal moves have a 3000ms ceiling, not 150ms.',
                        'A missing terminal record or technical failure is not a draw, loss or forfeit. Shared CPU is not dedicated hardware.'],
                profiles=records,assisted_opening_diagnostics=[verify_assisted_rif.verify(base/verify_assisted_rif.FOLDER)])


def human(d):
    print(f"공개 기보 검증 | 통과한 규칙 {len(d['passed_rules'])}개 | 후보·조건별 결과 (합산하지 않음)")
    print('규칙 / 후보 SHA 앞 8자리 / 지시·하드 제한(ms) / 승-무-패 / 완료 흑·백 / 미채점·미시작')
    for r in d['profiles']:
        p=r['played'];details=[]
        for g in r['attempts']:
            if g['result']=='unscored':
                if r['profile'] in (deep_diagnostic.PROFILE,margin_diagnostic.PROFILE):
                    f=r['fixture_details'][g['fixture']-1]
                    fault=f.get('unadmitted_ply')
                    side={'rapfi':'Rapfi','candidate':'후보'}.get(f.get('unadmitted_side'))
                    note=f"; {side} {fault}수째 미승인" if fault and side else ''
                    if f.get('setup_only'):
                        details.append(f"#{g['fixture']} 준비 중 중단, 대국 착수·착수 시계 기록 없음")
                    else:details.append(f"#{g['fixture']} 사전 배치 {f['base_plies']}수 + 승인 {f['competitive_plies']}수 미채점{note}")
                else:details.append(f"#{g['fixture']} {g['plies']}수 미채점 ({g['reason']})")
            if g['result']=='unstarted':details.append(f"#{g['fixture']} 미시작")
        wdl=f"{p['wins']}-{p['draws']}-{p['losses']}" if p['black']+p['white'] else '채점 없음'
        print(f"{r['rule']:23} {r['candidate_sha256'][:8]}  {r['nominal_ms']}/{r['hard_ms']}  "
              f"{wdl}  {p['black']}·{p['white']}  {'; '.join(details) or '-'}")
    print('20초: Standard 최초 후보만 8국 완료. 그 외 완료 기보 없음. 10판을 모두 마친 규칙도 없음.')
    print('공식 상대에 해당 규칙/개국 협상 미지원: '+', '.join(UNSUPPORTED))
    print('Pro·Long Pro는 상대 전용 모드가 아니라 첫 세 착수의 제한을 적용한 별도 어댑터로 검증.')
    print(f"후보 간 비교 {len(d['excluded_from_rapfi'])}개 자료는 Rapfi 전적에서 제외. Swap2 150ms는 지시 시간이며 두 판 모두 후보의 최종 색은 백.")
    for a in d['assisted_opening_diagnostics']:
        p=a['played']
        print(f"별도 참고 | {a['rule']} 외부 개국 어댑터 (20초 공식 조건 제외): "
              f"{p['wins']}승 {p['draws']}무 {p['losses']}패, 실제 흑 {p['black']}·백 {p['white']}.")
    print('검증 범위: 고정된 공개 기보와 규칙·시계의 재생. 당시 프로세스 자체나 최신 외부 배포판을 재검증하지 않음.')


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--json',action='store_true')
    args=ap.parse_args(argv)
    try:d=verify(ROOT/'benchmarks')
    except (ValueError,KeyError,TypeError,IndexError,OSError,RuntimeError,AssertionError) as e:
        # Individual audits may include an absolute path on missing I/O. Do not expose local directories.
        message=(e.strerror or 'missing/unreadable input') if isinstance(e,OSError) else str(e)
        print('UNVERIFIED: '+message,file=sys.stderr);return 2
    if args.json:print(json.dumps(d,ensure_ascii=False,indent=2))
    else:human(d)
    return 0


if __name__=='__main__':sys.exit(main())
