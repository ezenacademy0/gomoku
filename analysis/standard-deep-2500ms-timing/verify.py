#!/usr/bin/env python3
"""Exact hot-path accounting for one closed archived pair. No engines, clocks or network."""
import json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
d=ROOT/'benchmarks/standard-deep-08b0e60f-2500ms'
def sha(b):return hashlib.sha256(b).hexdigest()
def check(c):
    if not c:raise ValueError('wrong sealed evidence or accounting')
def run():
    e=d/'evidence';raw=(e/'game-01.jsonl').read_bytes()
    check(sha(raw)=='4b516ce355b0f05a925ff5ed46acdd2c963fa46ce7072bd02ce00b124fae10c2')
    check(sha((e/'series.receipt.json').read_bytes())=='83b1fc4f01d9ef879d60506c4bc9a4e4cdc2b931082c0b9029002a650b929648')
    check(sha((ROOT/'tools/deep_standard_match_v2.py').read_bytes())=='7ecf13007ae143d638db9c875dc40c9d59d7dc2e4f256f0a26dc413a57040bd1')
    z=list(map(json.loads,raw.splitlines()));out={}
    for who in ('candidate','rapfi'):
        ob=(d/'streams'/f'game-01-{who}.stdout').read_bytes();lines=ob.splitlines(keepends=True)
        close=next(q for q in z if q['t']=='closed' and q['side']==who);check(sha(ob)==close['stdout'])
        qs=[i for i,r in enumerate(z) if r.get('side')==who and r['t'] in ('move_intent','move_fault','move_reply')]
        check(len(qs)==2);start,end=qs;q=z[end];between=z[start+1:end];check(all(r['t']=='analysis_detail' for r in between))
        by={sha(l.rstrip(b'\r\n')):l for l in lines}
        consumed=[(r['v']['raw']+'\n').encode() if 'raw' in r['v'] else by[r['v']['sha256']] for r in between]
        o=dict(intent_index_zero=start,terminal_index_zero=end,parsed_analysis_rows=len(between),bytes_of_those_rows=sum(map(len,consumed)),
               pre_about_sent=q['pre']['about_sent'],pre_about_seen=q['pre']['about_seen'],pre_marker=q['pre']['marker'],
               post_fence_completed=q['post'] is not None,to_return_of_coordinate_read_loop_ns=q['at']-q['lo'],
               thereafter_until_transaction_record_ns=q['hi']-q['at'],wall_ns=q['hi']-q['lo'],coordinate_read=q.get('reply',q.get('unadmitted')))
        if who=='rapfi':
            block=ob.rsplit((q['pre']['marker']+'\n').encode(),1)[1];check(block.startswith(b''.join(consumed)))
            remain=block[len(b''.join(consumed)):];check(remain.splitlines()[-1]==b'8,6' and len(remain.splitlines())==3)
            o.update(full_post_prefence_bytes=len(block),full_post_prefence_lines=len(block.splitlines()),unparsed_tail_bytes=len(remain),unparsed_tail_lines=remain.decode().splitlines(),
                     last_parsed_engine_search_ms=1885,final_engine_self_report_ms=2467)
        out[who]=o
    check((out['rapfi']['parsed_analysis_rows'],out['rapfi']['bytes_of_those_rows'],out['rapfi']['wall_ns'])==(23,2164,2500673407))
    check((out['candidate']['parsed_analysis_rows'],out['candidate']['wall_ns'])==(0,2330389849))
    return {'competitive_scores':0,'record_boundaries':len(z),'full_journal_bytes':len(raw),'transactions':out,
            'actual_per_fsync_duration_ns':None,'engine_emit_or_pipe_arrival_time_ns':None,'number_of_raw_reads':None}
if __name__=='__main__':print(json.dumps(run(),indent=2))
