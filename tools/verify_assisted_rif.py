"""In-process adapter to the sealed RIF replay, never an engine/official-rule test."""
from contextlib import contextmanager
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
FOLDER = 'rif-full-3993a25b-500ms'
SCOPE = '1930ec0e30ba5952e54f915dd44194cf49a0ac02d9f3b89ff6cab13a995121e0'
RECEIPT = '08015abf82677832b5ea84b57ca38e9806cad84558a57879bbd59316038885e0'
ARCHIVE = {'manifest.json':SCOPE,'receipt.json':RECEIPT,
           'started.json':'3c3b691a7d8ca27b72a9b836d994ce3b09c1ff3b795015c43843ac2b8df58dd0',
           'game-1.jsonl.gz':'d6a6c57288a8f45983f0a0c23adf1cf2653798217d288aa902719e5bad77f87b',
           'game-2.jsonl.gz':'a86c701e5f5ba3a4d1e109262d3771881b4619113bf21d7fe0cbe5fbea15e8c8'}
AUDIT_SHA = '13cfc33a9359e234541a66f73664956b0c5f56671affa45be804d46427adc198'

def need(v, why):
    if not v:raise ValueError(why)

def pin(path,expected):
    need(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==expected,
         'missing/changed assisted evidence: '+path.name)

@contextmanager
def replayer(e):
    """Load the original pinned evaluators in dependency order; do not chdir.

    Some historic scripts populate sys.path and BASE from cwd on import. Cache
    the exact repository modules first, restore sys.path after each import, and
    explicitly anchor BASE. No legacy search path can select a different
    project dependency. Restore any previous imports on return.
    """
    pin(e/'manifest.json',SCOPE)
    pins=json.loads((e/'manifest.json').read_bytes())['spec']['tool_sha256']
    for name,digest in pins.items():pin(ROOT/name,digest)
    order=('tools/match.py','tools/development_ladder.py','tools/renju_referee.py',
           'tools/renju_placement_diagnostic.py','tools/renju_openings.py','tools/pro_opening.py',
           'tools/pro_match.py','tools/rapfi_wire_sync.py','tools/pro_game_v2.py',
           'analysis/rif-policy/negotiated_rif.py','analysis/rif-policy/replay_rif_policy.py',
           'analysis/rif-terminal/rif_terminal.py','analysis/rif-external/assisted_rif.py',
           'analysis/rif-full/rif_full.py','analysis/rif-full/audit_public.py')
    need(set(pins)==set(order[:-1])|{'analysis/rif-policy/rif_actor.cpp'},'unreviewed assisted dependencies')
    pin(ROOT/order[-1],AUDIT_SHA)
    sentinel=object();old={};paths=list(sys.path);before=sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode=True
        for rel in order:
            obj=ROOT/rel;name=obj.stem;old[name]=sys.modules.get(name,sentinel)
            spec=importlib.util.spec_from_file_location(name,obj)
            need(spec and spec.loader,'cannot load pinned '+name)
            mod=importlib.util.module_from_spec(spec);sys.modules[name]=mod
            spec.loader.exec_module(mod)
            if name in ('rif_full','assisted_rif'):mod.BASE=ROOT
            sys.path[:]=paths
        yield mod
    finally:
        sys.path[:]=paths;sys.dont_write_bytecode=before
        for name,val in old.items():
            if val is sentinel:sys.modules.pop(name,None)
            else:sys.modules[name]=val

def verify(e):
    need({p.name for p in e.iterdir()}==set(ARCHIVE),'assisted receipt inventory changed')
    for n,h in ARCHIVE.items():pin(e/n,h)
    with replayer(e) as audit:out=audit.check(e)
    m=json.loads((e/'manifest.json').read_bytes())['spec']
    need(out['scope']==SCOPE and out['qualifies'] is False,'wrong assisted scope')
    games=[]
    for i,g in enumerate(out['verified'],1):
        c=g['candidate_color'];w=g['winner']
        games.append(dict(slot=i,provisional_candidate_seat=g['provisional_candidate_seat'],
                          actual_candidate_color={1:'B',2:'W'}[c],plies=g['plies'],
                          result='draw' if w==0 else 'win' if w==c else 'loss',
                          terminal=g['reason']))
    def count(k,v):return sum(g[k]==v for g in games)
    return dict(rule='Classic RIF',category='external-assisted opening, not native qualification',
                profile=m['profile'],native_opening=False,qualifies=False,scope_sha256=SCOPE,receipt_sha256=RECEIPT,
                candidate_sha256=m['candidate_play_binary'],candidate_opening_sha256=m['candidate_open_binary'],
                external_opening_policy=m['opening_policies'][1],release='250615',opening_hard_ms=m['opening_action_ms'],
                opening_root_depth=m['opening_max_root_depth'],nominal_ms=m['placement_nominal_max_ms'],
                hard_ms=m['placement_hard_ms'],played=dict(wins=count('result','win'),draws=count('result','draw'),
                losses=count('result','loss'),black=count('actual_candidate_color','B'),white=count('actual_candidate_color','W')),
                attempts=games,sources=['benchmarks/'+FOLDER+'/'+n for n in ARCHIVE])
