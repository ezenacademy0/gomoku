#!/usr/bin/env python3
"""Independent self-contained validation of the observed *setup* failure, not a game timeout."""
from pathlib import Path
import hashlib,json,base64,sys
E=Path(__file__).resolve().parent/'evidence'
S='a2e11863fc24eaeb0524e72da1223a275d97bce48932673d8c70981bae96b082'
P='824345b7fdef3dcc694147485cdc5b3e43eb5a9c0acf658da72dd5c7a1117bf9'
F='9549107e76ad015aebc2cbe44a205dc00ddf051bf87e7fd29907033645f1b87e'
K={'manifest.json':S,'pre.receipt.json':P,'series.receipt.json':F,'game-01.jsonl':'e14eac39fc7391e851d909156df95467e6b975ef06a1a954bc1fc172acecd483','games.started.json':'76ffcb42ea9e2f674747549716b943c6f19aef802041e0c7c19143f2439eaa61','pre.jsonl':'57202ebe95ede421d3e75dde6ab0491d72747063e288e2e814788964f950c206','pre.started.json':'37b3c120bfa54920230b8ec3b99e2c681d5c41389642dd0693fe8a4be31f5721'}
def ck(x):
    if not x:raise ValueError('ledger or event mismatch')
def read():
    ck(not E.is_symlink() and {p.name for p in E.iterdir()}==set(K));b={}
    for n,h in K.items():
        f=E/n;ck(f.is_file() and not f.is_symlink());data=f.read_bytes();ck(hashlib.sha256(data).hexdigest()==h);b[n]=data
    m=json.loads(b['manifest.json']);k=m['contract']
    ck((k['nominal_ms'],k['hard_ms'],k['maximum_games'],k['may_formally_qualify'])==(2300,3000,2,False))
    ck(k['opening']==[[7,7],[8,8],[6,8],[8,6],[9,9],[5,7]] and k['candidate_colors']==[1,2])
    pr=json.loads(b['pre.receipt.json']);rc=json.loads(b['series.receipt.json'])
    ck(pr['scope']==rc['scope']==S and pr['status']=='READY_OWN_V3_ONLY' and rc['preflight_receipt']==P)
    ck(rc['files']=={n:K[n] for n in ('games.started.json','game-01.jsonl')} and rc['results']==['unknown'] and rc['status']=='QUARANTINED_NO_RETRY')
    z=[json.loads(x) for x in b['game-01.jsonl'].splitlines()]
    ck(not any(r['t'] in ('intent','window','admit') for r in z))
    ck(z[-1]==dict(t='finished',reason='setup reply deadline',result='unknown'))
    osr=[(q['side'],q['step']['phase'],q['step']['row']['status_threads']) for q in z if q['t']=='setup_step' and q['step']['kind']=='os']
    ck(osr==[('candidate','before',1),('candidate','after',1),('rapfi','before',13),('rapfi','after',13),('rapfi','count1-1',11),('rapfi','count2-3',13)])
    s=[q['step'] for q in z if q['t']=='setup_step' and q['side']=='rapfi']
    ck([(t['cmd'],t['phase'],t['wire']['terminal']) for t in s[-2:]]==[('INFO thread_num 1','count3-1','ok'),('ABOUT','count3-1','fault')])
    w=s[-1]['wire'];ck(w['rx']==[] and w['raw_bytes']==0 and len(w['tx'])==1 and w['tx'][0]['command']=='ABOUT' and w['tx'][0]['bytes']==6)
    duration=w['finish_ns']-w['start_ns'];ck(duration==29558324128)
    end={q['side']:q for q in z if q['t']=='closed'};empty=hashlib.sha256(b'').hexdigest()
    ck(end['rapfi']['exit']==-9 and end['rapfi']['reason']=='unclean END' and end['candidate']['exit']==0 and end['candidate']['reason'] is None and all(q['stderr_sha256']==empty for q in end.values()))
    return dict(evidence_verified=True,positive_own_preflight=True,g1='setup reply deadline',specific_unacknowledged_command='ABOUT after INFO thread_num 1',
         wait_for_setup_reply_ns=duration,competitive_requests=0,competitive_turns=0,competitive_scores=0,g2='not started',may_retry=False)
if __name__=='__main__':
    try:print(json.dumps(read(),indent=2))
    except (OSError,ValueError,KeyError,TypeError) as e:print('UNVERIFIED:',e,file=sys.stderr);sys.exit(2)
