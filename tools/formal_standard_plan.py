#!/usr/bin/env python3
"""No launcher, no network, no private files: contract for a future 20s Standard trial."""
import argparse
import hashlib
import json
import sys
sys.dont_write_bytecode=True

# Historical opponent inputs are independent of the candidate. No prior score is an input.
STABLE={
    'track':'official-stable','release':'250615','commit':'1be1551ced57e38d53ed58f6d74bf6f8b4bdc230',
    'executable':'b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801',
    'archive':'1a3e24024062a153ac079060ee9589a37c6bdd1ecc54fed3908793c519594e05',
    'config':'32b9180c91247541d399ceef62906d5ffeb48e34eb5f261612987633820d5d3c',
    'standard_nnue':'84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d',
    'classical':'2fa08cb15cf240d9533548c3e011b03d46809f6858362e97ee873d0632aa2015'}
DEV={
    'track':'unreleased-source-build','commit':'1387d11312190ec66665d361ff07a7c70221b78a',
    'executable':'ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468',
    'net_gitlink':'7eeb19b55219a48138756293f92211a1539bab4d',
    'classical':'b3425ab5dbb73b25aad6f1c816e4700438c1fca265bf7a9c42aa3c2c006444af'}
# Neutral in allocation only. These fixture templates match the original Standard comparison
# for comparability; all ten NEW attempt IDs must still be unique and zero score is imported.
OPEN=((),((7,7),(7,8)),((7,7),(8,8)),((7,7),(7,8),(6,8),(8,7)),((7,7),(8,8),(6,7),(7,6)))
TURN=20_000
CANDIDATE='08b0e60ff6d64ad0563c8591865109be678831afdd5c4c0c103636704e4c0259'
def need(ok,reason):
    if not ok:raise ValueError(reason)
def key(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def fixtures(nonce):
    need(isinstance(nonce,str) and len(nonce)==64 and all(x in '0123456789abcdef' for x in nonce),'invalid fresh scope nonce')
    return [dict(n=i+1,color=1+i%2,opening=list(map(list,OPEN[i//2])),
                 fixture_id=key([nonce,'standard',i+1,1+i%2,OPEN[i//2]])) for i in range(10)]
def disposition(plan,admissions):
    """State machine over ALREADY independently verified admissions; not a score verifier."""
    need(len(plan)==10 and len({x['fixture_id'] for x in plan})==10,'invalid fixture list')
    seen=set();wins=0;draws=0;losses=0;status='NEXT'
    for i,rec in enumerate(admissions):
        need(i<10 and status=='NEXT','attempt after stop')
        slot=plan[i]
        need(rec['n']==slot['n'] and rec['color']==slot['color'] and rec['fixture_id']==slot['fixture_id'] and
             rec['fixture_id'] not in seen,'foreign, duplicate, or wrong-color fixture')
        seen.add(rec['fixture_id'])
        result=rec['result']
        if result=='technical_or_unknown':status='QUARANTINED';continue
        need(result in ('win','loss','draw'),'unknown result')
        wins+=result=='win';losses+=result=='loss';draws+=result=='draw'
        if losses+draws>=2:status='TARGET_IMPOSSIBLE'
        elif i==9:status='QUALIFIED' if wins>=9 else 'COMPLETE_NOT_MET'
    scored=wins+draws+losses
    return dict(disposition=status,scored=scored,wins=wins,losses=losses,draws=draws,
        ceiling_if_remaining_won=wins+10-scored,next_permitted=(len(seen)+1 if status=='NEXT' else None))
def info_commands(cpus,ram):
    need(type(cpus) is int and 1<=cpus<=256 and type(ram) is int and ram>=16*1024*1024,'invalid declared resources')
    common=['INFO rule 1','INFO timeout_match 0','INFO timeout_turn 20000','INFO time_left 2147483647']
    return {'candidate':common+[f'INFO thread_num {cpus}','INFO deep_search 1','INFO pondering 0'],
            'opponent':common+['INFO strength 100',f'INFO thread_num {cpus}','INFO pondering 0',f'INFO max_memory {ram}']}
def verify_profile_line(line,requested,expected_team,deep=1):
    need(type(requested) is int and type(expected_team) is int and 1<=expected_team<=min(requested,3)
         and deep in (0,1),'invalid prospective worker budget')
    # Caller removes exactly the line terminator and enforces a bounded response;
    # do NOT accept prefixes, substring matches, extra fields, stale replies, or generic OK.
    need(line==f'SEARCH_PROFILE v1 deep_search={deep} ceiling={16 if deep else 10} thread_num={requested} team_limit={expected_team}',
         'missing or incorrect YXSEARCHPROFILE readback')
def readiness(p):
    """Fail-closed shape check of proposed admissions. Production evidence must independently bind every field."""
    need(p['opponent']==STABLE,'stable and development profile must not mix')
    need(p['candidate_sha256']==CANDIDATE,'unreviewed candidate image')
    need(type(p['cpu_budget']) is int and p['cpu_budget']>=1,'invalid CPU budget')
    need(p['rule']=='standard' and p['turn_ms']==TURN and p['nominal_ms']==TURN and p['board']==15,
         'wrong rule, board or clock')
    need(p['fixtures']==fixtures(p['nonce']) and p['imported_records']==0 and p['attempts']==[],'nonfresh fixture/scores')
    need(p['shared_cpu_mask_candidate']==p['shared_cpu_mask_opponent'] and
         isinstance(p['shared_cpu_mask_candidate'],list) and len(set(p['shared_cpu_mask_candidate']))==len(p['shared_cpu_mask_candidate']) and
         all(type(x) is int and x>=0 for x in p['shared_cpu_mask_candidate']),'unequal or invalid CPU sets')
    cpus=p['cpu_budget']
    need(1<=cpus<=len(p['shared_cpu_mask_candidate']) and p['quota_disposition'] in ('verified_capacity','operator_guarantee'),
         'CPU/share capacity not established')
    need(p['memory_disposition'] in ('verified_envelope','operator_guarantee') and 0<p['tt_budget_bytes']<p['per_side_envelope_bytes'],
         'no equal memory envelope/headroom')
    need(p['commands']==info_commands(cpus,p['tt_budget_bytes']) and p['disabled_external_db'] is True,
         'unverified options, memory or database')
    need(p['no_private_book'] is True and p['ponder_off_verified'] is True and p['no_added_node_depth_match_limit'] is True,
         'unverified book, pondering or hidden search limit')
    verify_profile_line(p['candidate_profile_before_warmup'],cpus,min(3,cpus))
    verify_profile_line(p['candidate_profile_after_reset'],cpus,min(3,cpus))
    need(p['readback_verified'] is True and p['effective_depth_cap']==16 and
         p['effective_worker_budget']==min(3,cpus) and p['rapfi_threads_configured']==cpus and p['nnue_positive'] is True,
         'options/NNUE only requested, not verified')
    need(p['no_retry_or_override'] is True and p['immutable_run_identity_verified'] is True,'untrusted lifecycle')
    return 'PROFILE_ADMISSIBLE_ONLY_NOT_A_GAME'
def report():
    return dict(status='BLOCKED_DESIGN_ONLY',may_start=False,no_games=True,rule='standard',board=15,turn_ms=TURN,
      candidate_sha256=CANDIDATE,opponent=STABLE,separate_unreleased_opponent=DEV,
      schedule='5 fixed opening pairs; actual candidate Black then White. New scope, zero imports.',
      qualification='10 independently scored; 5 Black and 5 White; at least 9 wins. At second draw/loss stop, not a completed sample.',
      candidate_request=['INFO thread_num <known available budget>','INFO deep_search 1','YXSEARCHPROFILE'],
      expected_profile='SEARCH_PROFILE v1 deep_search=1 ceiling=16 thread_num=N team_limit=min(N,3) for the verified host envelope',
      blockers=['Frozen candidate SHA and parser are known. No same-process preflight/readbacks with a formal supervisor have been obtained.',
                'Compute service does not expose a verified sustainable CPU quota or equal memory cgroup envelope here.',
                'Legacy series_recover rejects all candidate INFO, cannot positively verify runtime profile and permits an archival score-rail override.',
                'Separate stable-only supervisor exists and is fake-tested; this design check neither stages nor executes a current-engine preflight.',
                'Recheck the upstream latest stable release before any future run; a different release needs a new identity.'])
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.parse_args()
    print(json.dumps(report(),indent=2));return 0
if __name__=='__main__':sys.exit(main())
