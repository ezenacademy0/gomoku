#!/usr/bin/env python3
"""Independent portable verification of sealed SETUP only. No engines or project imports."""
import hashlib,json,re,sys
from pathlib import Path
D=Path(__file__).resolve().parent
H={'manifest.json':'9efefd139af78b79a505c7890b11b7cc505d8555b9fdd25f4994188aea9dab18','receipt.json':'da65e02bcd8aaa3812a4a41007fd47074b11da9681b4942317ea08125396b5d7','journal.jsonl':'1c19af7d33009797ea00e730eb4c0f5b089e5b96e94fc44dd8176457d3306dd8','started.json':'c092bdee2e128681ee365b1eb80508712c21fb39285cfd4cba43affbfb901a59'}
O={'candidate':'61c6a27be246703809db0395a13fdbf28caedfec08b3782018f64e27fb6c7d6e','rapfi':'850a0cc68e9f9407afa2c4c22c64f39c97730fc98b99963592478d96ead25030'}
CP=[4,5,6]
W='BOARD\n7,7,1\n1,1,2\n8,7,1\n3,1,2\n9,7,1\n1,3,2\n10,7,1\n3,3,2\nDONE'
P='SEARCH_PROFILE v1 deep_search=1 ceiling=16 thread_num=3 team_limit=3'
A='name="Gomoku baseline", version="0.1"';B='name="Rapfi", version="0.43.01 (clang++ 19.1.7 on Linux SSE41 AVX2 AVX512 BMI2 VNNI)", author="Rapfi developers (see AUTHORS file)", country="China"'
HIT='MESSAGE Transposition table full: 0.0%'
NN='MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4'
MIX='MESSAGE Evaluator set to mix9svq.'
CLEAR='MESSAGE Transposition table cleared.'
CONF='MESSAGE Load config from "config.toml"'
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,why):
    if not ok:raise ValueError(why)
def run(d):
    e=d/'evidence';need(not e.is_symlink() and {p.name for p in e.iterdir()}==set(H),'wrong ledger')
    b={}
    for n,h in H.items():
        f=e/n;need(not f.is_symlink() and f.is_file(),'irregular file');b[n]=f.read_bytes();need(sha(b[n])==h,n)
    sid=H['manifest.json'];k=json.loads(b['manifest.json'])['contract'];rc=json.loads(b['receipt.json'])
    need(k['purpose']=='fresh-two-process-setup-only-v2' and k['attempts']==1 and k['eligible_for_competition'] is False and k['candidate']=='08b0e60ff6d64ad0563c8591865109be678831afdd5c4c0c103636704e4c0259' and k['rapfi']=='b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801','method identities')
    need(rc==dict(scope=sid,result='SETUP_OBSERVED_NO_GAMES',competitive_plies=0,eligible_to_score=False,files={n:H[n] for n in ('journal.jsonl','started.json')}),'scope/receipt')
    need(json.loads(b['started.json'])==dict(scope=sid) and k['resources']==dict(cpus=CP,per_engine_address_space_bytes=1<<30,rapfi_max_memory_bytes=128<<20),'envelope')
    z=[json.loads(l) for l in b['journal.jsonl'].splitlines()]
    need(z[0]==dict(t='begin',scope=sid) and z[-1]==dict(t='finish',scope=sid,reason=None,ends=dict(candidate=0,rapfi=0)),'wrong endpoints')
    opts=['INFO rule 1','INFO timeout_match 0','INFO timeout_turn 20000','INFO time_left 2147483647']
    for role in O:
        f=d/(role+'-stdout.txt');need(f.is_file() and not f.is_symlink(),'unregistered raw output');raw=f.read_bytes();need(sha(raw)==O[role],role+' raw')
        seq=[r['raw'] for r in z if r['t']=='received' and r['side']==role]
        need(raw==('\n'.join(seq)+'\n').encode(),'raw vs journal')
        cr=[r['command'] for r in z if r['t']=='sent' and r['side']==role]
        if role=='candidate':
            need(seq==['OK',A,A,P,'6,7',A,'OK',A,P],'candidate profile/raw')
            cmds=['START 15','ABOUT',*opts,'INFO thread_num 3','INFO deep_search 1','INFO pondering 0','ABOUT','YXSEARCHPROFILE',W,'ABOUT','RESTART','ABOUT','YXSEARCHPROFILE','END']
        else:
            fs=['ABOUT','YXSHOWHASHUSAGE']
            cmds=['START 15',*fs,*opts,'INFO strength 100','INFO thread_num 3','INFO pondering 0','INFO max_memory 134217728',*fs,W,*fs,'YXHASHCLEAR',*fs,'RESTART',*fs]
            for n in (1,3,1,3):cmds.extend([f'INFO thread_num {n}',*fs])
            cmds.append('END')
            need(seq==[CONF,MIX,'OK',B,HIT,B,HIT,NN,'6,7',B,HIT,CLEAR,B,HIT,'OK',B,HIT]+[B,HIT]*4,'Rapfi profile/raw')
        need(cr==cmds,'wrong/repeated command or game')
        ends=[r for r in z if r['t']=='end' and r['side']==role];need(ends==[dict(t='end',side=role,exit=0,stderr=sha(b''),stdout=O[role])],'unclean exit')
    ns=[];groups=[]
    records=[r for r in z if r['t']=='os']
    need([(r['side'],r['phase']) for r in records]==[('candidate','before'),('candidate','after')]+[('rapfi',s) for s in ('before','after','count1-1','count2-3','count3-1','count4-3')],'missing samples')
    for q in records:
        r=q['row'];n=r['status_threads'];names=r['pseudonymous_task_ids']
        need(n==r['enumerated_before']==r['enumerated_after'] and r['same_visible_task_ids'] is True and not r['access_errors'] and
             r['process_affinity']==CP and r['soft_hard_as']==[1<<30]*2 and sum(t['count'] for t in r['task_summaries'])==n and all(t['cpu_mask']==CP for t in r['task_summaries']),'OS mismatch')
        ids=names['before'];need(not names['errors'] and len(ids)==n and ids==names['after']==sorted(set(ids)) and all(re.fullmatch('[0-9a-f]{64}',i) for i in ids),'unstable identities')
        ns.append(n)
        if q['side']=='rapfi' and q['phase']!='before':groups.append(set(ids))
    need(ns==[1,1,13,13,11,13,11,13] and len(set.intersection(*groups))==10,'unexpected observations')
    turns=[(len(a-b),len(b-a)) for a,b in zip(groups,groups[1:])]
    need(turns==[(3,1),(1,3),(3,1),(1,3)],'wrong identity transitions')
    return dict(result='SETUP_OBSERVED_NO_GAMES',candidate_profile=P,standard_nnue_message=True,warmed_rapfi_tasks=ns[3:],
                transitions=turns,persistent_identities=10,competitive_plies=0,search_utilization=None)
if __name__=='__main__':
    try:print(json.dumps(run(D),indent=2))
    except (OSError,ValueError,KeyError,TypeError,IndexError) as e:print('UNVERIFIED:',e,file=sys.stderr);sys.exit(2)
