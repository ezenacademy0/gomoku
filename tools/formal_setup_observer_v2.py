"""Non-scoring setup observations: no launcher, engine commands, scoring, or v1 imports.

A future instrument-only adapter must supply its own direct child and durable fsync'ing
emit. Never infer actual search parallelism from an idle snapshot. Historical v1 is
untouched and its failed quorum must not be migrated into a pass here.
"""
from __future__ import annotations
from collections import Counter
import hashlib
import os
from pathlib import Path
import re
import subprocess

STAGES = ('started_fenced', 'options_fenced', 'restarted_fenced')
ERR = {'unavailable', 'not_live_child', 'denied', 'missing', 'malformed'}
EXPECTED_ABOUT='name="Rapfi", version="0.43.01 (clang++ 19.1.7 on Linux SSE41 AVX2 AVX512 BMI2 VNNI)", author="Rapfi developers (see AUTHORS file)", country="China"'
SAFE_LINES = {'OK', EXPECTED_ABOUT, 'MESSAGE Evaluator set to mix9svq.',
              'MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4', 'MESSAGE Transposition table cleared.'}
SAFE_OPTIONS = {'INFO rule 1','INFO timeout_turn 20000','INFO timeout_match 0','INFO time_left 2147483647',
                'INFO strength 100','INFO thread_num 3','INFO pondering 0','INFO max_memory 134217728'}

def public_reply(text):
    """Exact approved diagnostic text; unknown text only by fingerprint, never guessed."""
    if text in SAFE_LINES or re.fullmatch(r'MESSAGE Transposition table full: (?:[0-9]{1,2}|100)\.[0-9]%',text):
        return {'raw':text}
    return {'sha256':hashlib.sha256(text.encode('utf-8')).hexdigest()}

def remember_reply(emit,stage,text):
    if stage not in STAGES or not isinstance(text,str):raise ValueError('invalid observation')
    row={'type':'setup_wire_observation_v2','phase':stage,'evidence':public_reply(text)}
    emit(row)
    return row

def _fields(txt):
    return dict(l.split(':',1) for l in txt.splitlines() if ':' in l)

def _integer(v):
    n=int(v.strip())
    if n<0:raise ValueError('invalid integer')
    return n

def _classify(ex):
    if isinstance(ex,PermissionError):return 'denied'
    if isinstance(ex,(FileNotFoundError,ProcessLookupError)):return 'missing'
    if isinstance(ex,(ValueError,KeyError,TypeError)):return 'malformed'
    return 'unavailable'

def _task_state(tid):
    val=_fields((Path('/proc')/str(tid)/'status').read_text())['State'].strip().split(maxsplit=1)[0]
    if not re.fullmatch('[RSDTtXZWPI]', val):raise ValueError('unknown Linux state')
    return val

def sample_child(child,stage):
    """A single procfs interval. Only our actual direct child, no unrelated records.
    Partial fields/errors survive collection. Raw task ids, parent ids, paths and
    command lines are never published. The writer must persist the row before policy.
    """
    import resource
    if stage not in STAGES:raise ValueError('unknown phase')
    r={'type':'idle_os_observation_v2','phase':stage,'access_errors':{}}
    def get(k,func):
        try:return func()
        except (OSError,ValueError,KeyError,TypeError) as ex:
            r['access_errors'][k]=_classify(ex);return None
    if not isinstance(child,subprocess.Popen) or child.poll() is not None:
        r['access_errors']['subject']='not_live_child';return r
    pid=child.pid
    root=Path('/proc')/str(pid)
    def status():return _fields((root/'status').read_text())
    def ids():
        t=sorted(_integer(e.name) for e in (root/'task').iterdir())
        if not t or pid not in t:raise ValueError('no group leader')
        return t
    if get('ppid',lambda:_integer(status()['PPid']))!=os.getpid():
        r['access_errors']['subject']='not_live_child';return r
    before=get('task_list_before',ids)
    r['enumerated_before']=len(before) if before is not None else None
    r['status_threads']=get('status_threads',lambda:_integer(status()['Threads']))
    r['process_affinity']=get('process_affinity',lambda:sorted(os.sched_getaffinity(pid)))
    r['soft_hard_as']=get('soft_hard_as',lambda:list(resource.prlimit(pid,resource.RLIMIT_AS)))
    rows=[]
    for idx,tid in enumerate(before or ()):
        aff=get('task_affinity_'+str(idx),lambda:sorted(os.sched_getaffinity(tid)))
        state=get('task_state_'+str(idx),lambda:_task_state(tid))
        rows.append((aff,state))
    r['task_summaries']=[dict(cpu_mask=list(mask) if mask is not None else None,linux_state=s,count=n)
        for (mask,s),n in sorted(Counter((tuple(a) if a is not None else None,s) for a,s in rows).items(),key=lambda q:str(q[0]))]
    after=get('task_list_after',ids)
    r['enumerated_after']=len(after) if after is not None else None
    r['same_visible_task_ids']=before==after if before is not None and after is not None else None
    if child.poll() is not None:r['access_errors']['subject']='not_live_child'
    return r

def interpret(r,cpus,as_bytes,v1_expected_tasks):
    """Separate dimensions: scope controls, observable topology, and historic assumption."""
    if r.get('type')!='idle_os_observation_v2' or r.get('phase') not in STAGES:raise ValueError('wrong row')
    if not isinstance(cpus,list) or not cpus or sorted(set(cpus))!=cpus or not all(type(n) is int and n>=0 for n in cpus) or any(type(x) is not int or x<1 for x in (as_bytes,v1_expected_tasks)):raise ValueError('bad envelope')
    errs=r.get('access_errors')
    if not isinstance(errs,dict) or any(v not in ERR for v in errs.values()):raise ValueError('bad observation errors')
    n=r.get('enumerated_before'); summaries=r.get('task_summaries')
    valid=(type(n) is int and n>0 and isinstance(summaries,list) and all(isinstance(e,dict) and type(e.get('count')) is int and e['count']>0 for e in summaries)
           and sum(e['count'] for e in summaries)==n)
    stable=(not errs and valid and r.get('same_visible_task_ids') is True and type(r.get('status_threads')) is int
            and type(r.get('enumerated_after')) is int and n==r['enumerated_after']==r['status_threads'])
    status='unverified' if not stable else ('match' if n==v1_expected_tasks else 'mismatch')
    limits='unverified' if not stable else ('match' if r.get('process_affinity')==cpus and r.get('soft_hard_as')==[as_bytes,as_bytes] and all(t.get('cpu_mask')==cpus for t in summaries) else 'mismatch')
    # Even "match" in every column is observational and never a readiness/game token.
    return dict(os_limits=limits,task_observation='consistent' if stable else 'unverified',
                historical_topology_prediction=status,observed_visible_count=n if stable else None,
                search_workers_used=None,accepted_for_competition=False)

def observe(emit,child,stage,cpus,as_bytes,prediction,*,collector=sample_child):
    row=collector(child,stage)
    emit(row)  # Caller-supplied fsync must succeed BEFORE the verdict can be emitted.
    verdict=interpret(row,cpus,as_bytes,prediction)
    emit({'type':'idle_interpretation_v2','phase':stage,**verdict})
    return verdict
