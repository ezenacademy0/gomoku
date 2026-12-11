#!/usr/bin/env python3
"""Standalone receipt + literal zero-search protocol + both OS views. No project imports."""
from pathlib import Path
import hashlib,json,re,sys
HERE=Path(__file__).resolve().parent
SID='10dd51539603c694184efb624e976d5d20998ab23c272640bd6741c5ef688024'
RCT='2bbd4ac998799c24426e6a2dc7fdf75c78d1ee33bb35b495f730aeee745dcc8b'
J='811ad2f97ec97f7e7e6f4c5d0f2740be55c61e0dbaf0b1c9eb4ee156d55eb06f'
ST='ff370b0c7b0e714812f108c2b2956da550632f7a91d618a7bf68dd50ced28eb6'
O='1f8afeaab30e7ad1d39d8f2aa88e7079466184ae7ad17177c7faf1b285d1e492'
ABOUT='name="Rapfi", version="0.43.01 (clang++ 19.1.7 on Linux SSE41 AVX2 AVX512 BMI2 VNNI)", author="Rapfi developers (see AUTHORS file)", country="China"'
CONFIG='MESSAGE Load config from "config.toml"'
HASH='MESSAGE Transposition table full: 0.0%'
EV='MESSAGE Evaluator set to mix9svq.'
PH=('started_fenced','options_fenced','restarted_fenced')
NUM=(11,13,13)
OPT=('INFO rule 1','INFO timeout_match 0','INFO timeout_turn 20000','INFO time_left 2147483647','INFO strength 100','INFO thread_num 3','INFO pondering 0','INFO max_memory 134217728')
def need(cond,what):
    if not cond:raise ValueError(what)
def sha(b):return hashlib.sha256(b).hexdigest()
def verify(d):
    e=d/'evidence';pins={'manifest.json':SID,'started.json':ST,'receipt.json':RCT,'journal.jsonl':J}
    need(not e.is_symlink() and {q.name for q in e.iterdir()}==set(pins),'wrong artifact inventory')
    data={}
    for k,h in pins.items():
        f=e/k;need(f.is_file() and not f.is_symlink(),'non-regular file');data[k]=f.read_bytes();need(sha(data[k])==h,'digest mismatch: '+k)
    receipt=json.loads(data['receipt.json'])
    need(receipt=={'scope':SID,'status':'OBSERVATION_COMPLETE','games':0,'scored':0,'files':{'started.json':ST,'journal.jsonl':J}},'receipt not bound')
    k=json.loads(data['manifest.json'])['contract']
    need(k['purpose']=='one-process-idle-measurement-only' and k['candidate'] is None and k['attempts']==1 and k['competitive_plies_allowed']==0 and
         k['binary']=='b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801' and k['resources']=={'cpus':[4,5,6],'per_engine_address_space_bytes':1<<30,'rapfi_max_memory_bytes':128<<20},'different purpose/inputs')
    need(json.loads(data['started.json'])=={'scope':SID},'start marker')
    z=[json.loads(q) for q in data['journal.jsonl'].splitlines()]
    need(z[0]==dict(type='start',scope=SID),'start')
    outbound=[('started_fenced','START 15'),('started_fenced','ABOUT'),('started_fenced','YXSHOWHASHUSAGE')]+[(PH[1],cmd) for cmd in (*OPT,'ABOUT','YXSHOWHASHUSAGE')]+[(PH[2],cmd) for cmd in ('RESTART','ABOUT','YXSHOWHASHUSAGE')]+[('end','END')]
    need([(r['phase'],r['command']) for r in z if r['type']=='command']==outbound,'unexpected command')
    need(k['allowed_commands']==sorted({x[1] for x in outbound}), 'declared allowlist')
    os_notes=[r for r in z if r['type']=='idle_os_observation_v2']
    need(len(os_notes)==3,'expected exactly three snapshots')
    for phase,n,note in zip(PH,NUM,os_notes):
        need(note=={'type':'idle_os_observation_v2','phase':phase,'enumerated_before':n,'enumerated_after':n,'same_visible_task_ids':True,
            'status_threads':n,'access_errors':{},'process_affinity':[4,5,6],'soft_hard_as':[1<<30,1<<30],
            'task_summaries':[{'cpu_mask':[4,5,6],'count':n,'linux_state':'S'}]},'wrong OS observation')
        idx=z.index(note);v=z[idx+1]
        need(v=={'type':'idle_interpretation_v2','phase':phase,'accepted_for_competition':False,'historical_topology_prediction':'mismatch',
            'observed_visible_count':n,'os_limits':'match','search_workers_used':None,'task_observation':'consistent'},'interpretation mismatch')
    f=d/'stdout.txt';need(f.is_file() and not f.is_symlink(),'no captured stdout');raw=f.read_bytes()
    need(sha(raw)==O and raw.endswith(b'\n'),'raw stdout digest')
    lines=raw.decode('ascii').splitlines();need(lines==[CONFIG,EV,'OK',ABOUT,HASH,ABOUT,HASH,'OK',ABOUT,HASH],'unexpected stdout')
    w=[r['evidence'] for r in z if r['type']=='setup_wire_observation_v2'];wanted=[{'sha256':sha(CONFIG.encode())}]+[{'raw':val} for val in lines[1:]]
    need(w==wanted,'raw/portable wire disagreement')
    need(z[-1]==dict(type='finish',scope=SID,competitive_plies=0,exit=0,reason=None,stdout_sha256=O,stderr_sha256=sha(b'')),'end/exit')
    return {'evidence':'verified','purpose':'idle inspection only','linux_tasks':dict(zip(PH,NUM)),
            'actual_search_worker_count':None,'standard_nnue_weight_load_observed':False,'competitive_plies':0,'eligible_to_score':False}
if __name__=='__main__':
    try:print(json.dumps(verify(HERE),indent=2))
    except (OSError,ValueError,KeyError,TypeError) as ex:print('UNVERIFIED:',ex,file=sys.stderr);sys.exit(2)
