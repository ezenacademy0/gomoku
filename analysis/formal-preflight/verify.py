#!/usr/bin/env python3
"""Independently verify this one sealed NEGATIVE experiment. No engine, network or writes."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
HASH = {
    "manifest.json": "ac058bbdddb164b2b88b1657236599eeba80371b64fadebda31aaa5e24988f05",
    "preflight-started.json": "1161e5fdc139be2d64c6137d4aa716c29a98dbbd8da8afa571ede7b44e14d3fb",
    "preflight.jsonl": "a5f217338521b8102b1ac0faccd94a48016220ddd7fc9fd4bf695dd5a7cc91cc",
    "preflight-receipt.json": "2a75e029c9c016a0ecff57c06bf9c4f28f220de8a99bee41f7ce1fd37396a139",
}
SID = HASH["manifest.json"]
CAND = "08b0e60ff6d64ad0563c8591865109be678831afdd5c4c0c103636704e4c0259"
RAPFI = "b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801"
PROFILE = "SEARCH_PROFILE v1 deep_search=1 ceiling=16 thread_num=3 team_limit=3"
COMMON = ["INFO rule 1", "INFO timeout_match 0", "INFO timeout_turn 20000", "INFO time_left 2147483647"]
AP = COMMON + ["INFO thread_num 3", "INFO deep_search 1", "INFO pondering 0"]
BP = COMMON + ["INFO strength 100", "INFO thread_num 3", "INFO pondering 0", "INFO max_memory 134217728"]
WARM = "BOARD\n7,7,1\n1,1,2\n8,7,1\n3,1,2\n9,7,1\n1,3,2\n10,7,1\n3,3,2\nDONE"
WHY = "idle worker footprint differs from pinned implementation"

def must(ok, reason):
    if not ok:
        raise ValueError(reason)

def verify(d):
    must(not d.is_symlink() and {p.name for p in d.iterdir()} == set(HASH), "unexpected/missing/competitive files")
    b = {}
    for name, val in HASH.items():
        p=d/name
        must(not p.is_symlink() and p.is_file(), "non-regular evidence")
        b[name]=p.read_bytes()
        must(hashlib.sha256(b[name]).hexdigest()==val, f"{name}: external digest mismatch")
    m=json.loads(b['manifest.json']); c=m['contract']; rr=m['resources']
    must(m['purpose']=='preflight-only' and m['imported_games']==0 and not m['development_build_eligible'], 'scope purposes')
    must((c['candidate'], c['rapfi'], c['rule'], c['size'], c['hard_ms'], c['nominal_ms']) == (CAND, RAPFI, 'standard', 15, 20000, 20000), 'wrong engine/rules')
    must(rr=={'cpus':[4,5,6],'per_engine_address_space_bytes':1073741824,'rapfi_max_memory_bytes':134217728}, 'different resources')
    must(json.loads(b['preflight-started.json'])=={'scope':SID}, 'start')
    must(json.loads(b['preflight-receipt.json'])=={'scope':SID,'status':'QUARANTINED','files':{k:HASH[k] for k in ('preflight-started.json','preflight.jsonl')}}, 'receipt')
    z=[json.loads(i) for i in b['preflight.jsonl'].splitlines()]
    reply=lambda side,cmd,v:dict(t='setup_reply',side=side,cmd=cmd,reply=v)
    opts=lambda side,seq:dict(t='sent_options',side=side,commands=seq)
    a,bside='candidate','rapfi'
    aa=dict(t='setup_ok',side=a,identity='name="Gomoku baseline", version="0.1"',diagnostics=[],options=AP,pre_profile=PROFILE,post_profile=PROFILE,warm_reply='6,7',
            checked_os={'cpus':[4,5,6],'idle_linux_tasks':1,'os_as':[1073741824,1073741824]})
    empty=hashlib.sha256(b'').hexdigest()
    expected=[dict(t='start',scope=SID,slot=None),reply(a,'START 15','OK'),opts(a,AP),reply(a,'YXSEARCHPROFILE',PROFILE),reply(a,WARM,'6,7'),
              reply(a,'RESTART','OK'),reply(a,'YXSEARCHPROFILE',PROFILE),aa,reply(bside,'START 15','OK'),opts(bside,BP),
              reply(bside,WARM,'6,7'),reply(bside,'RESTART','OK'),dict(t='finish',exits={a:0,bside:0},reason=WHY,result='technical_or_unknown',stderr_sha={a:empty,bside:empty})]
    must(z==expected, 'unexpected setup/score/finish sequence')
    return {'evidence_integrity':'verified','setup_outcome':'QUARANTINED','competitive_games':0,'competitive_plies':0,'retry':False,
            'candidate_profile_before_and_after':PROFILE,'rapfi_idle_tasks_expected_by_v1':4,'rapfi_idle_tasks_measured_in_record':None,
            'rapfi_about_raw_in_record':False,'rapfi_nnue_raw_in_record':False,'reason':WHY,'exits':{a:0,bside:0}}
if __name__=='__main__':
    try: print(json.dumps(verify(ROOT/'evidence'),ensure_ascii=False,indent=2))
    except (OSError,ValueError,KeyError,TypeError) as e: print(f'UNVERIFIED: {e}',file=sys.stderr);sys.exit(2)
