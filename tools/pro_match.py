"""One auditable Pro/Long Pro game against the pinned Rapfi release (POSIX).

Run from this project with --help. No downloads, engine initialization or games
occur on import. This runner cannot by itself certify a 10-game acceptance set.
"""
import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import re
import sys
import time

from match import Brain, MatchError, req, sha
from pro_opening import MIN_DISTANCE, ProReferee

# Values from the official unmodified 250615 bundle, not data from either player.
PIN = {
    "config.toml": "32b9180c91247541d399ceef62906d5ffeb48e34eb5f261612987633820d5d3c",
    "model210901.bin": "2fa08cb15cf240d9533548c3e011b03d46809f6858362e97ee873d0632aa2015",
    "mix9svqstandard_bs15.bin.lz4": "84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d",
}
RAPFI_EXE_HASH = 'b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801'
WARM = 'BOARD\n7,7,1\n1,1,2\n8,7,1\n3,1,2\n9,7,1\n1,3,2\n10,7,1\n3,3,2\nDONE'


def mask(variant):
    r=MIN_DISTANCE[variant]-1
    return 'YXBLOCK\n'+'\n'.join(f'{x},{y}' for x in range(7-r,8+r)
                                 for y in range(7-r,8+r))+'\nDONE'


def board_command(history,color):
    if not history:
        return 'BEGIN'
    return 'BOARD\n'+'\n'.join(f'{x},{y},{1 if c==color else 2}' for x,y,c in history)+'\nDONE'


def run_board(variant,candidate_color,turn_ms,ask,restore,event=lambda _:None):
    """Pure game orchestration. ask(actor, command, budget_ms) -> reply/ns.

    restore() must synchronously clear and restore a surviving opponent or
    invalidate the game. Caller always destroys both game-specific processes.
    """
    if candidate_color not in (1,2) or turn_ms<=0:
        raise ValueError('invalid color or time limit')
    ref=ProReferee(variant)
    colors={candidate_color:'candidate',3-candidate_color:'rapfi'}
    event({'type':'start','variant':variant,'colors':{str(k):v for k,v in colors.items()},
           'base':'exact-five','size':15,'turn_ms':turn_ms})
    while not ref.done:
        color=ref.turn; actor=colors[color]; ply=len(ref.history)+1
        # Every request starts with a full chronological BOARD (or BEGIN). Thus an
        # engine cannot silently substitute its own board after any opening step.
        cmd=board_command(ref.history,color)
        restricted=ply==3 and actor=='rapfi'
        if restricted:
            cmd='INFO caution_factor 5\n'+mask(variant)+'\n'+cmd
        try:
            answer,elapsed=ask(actor,cmd,turn_ms)   # mask setup is in this clock
            if not isinstance(answer,str) or not re.fullmatch(r'[0-9]{1,2},[0-9]{1,2}',answer):
                raise MatchError(f'{actor} ply {ply}: invalid move {answer!r}')
            if not isinstance(elapsed,int) or not 0<=elapsed<=turn_ms*1_000_000:
                raise MatchError(f'{actor} ply {ply}: missed hard turn deadline')
            x,y=map(int,answer.split(','))
            try: ref.play(x,y,color)
            except ValueError as exc:
                raise MatchError(f'{actor} ply {ply}: {exc}') from exc
            event({'type':'move','ply':ply,'actor':actor,'color':color,'xy':[x,y],
                   'ns':elapsed,'constraint':('rapfi-full-board-minus-central-square' if restricted
                   else 'candidate-pro-restriction' if ply==3 else 'center' if ply==1 else None)})
        finally:
            if restricted:
                # Required even on timeout, malformed line, illegal stone or I/O error.
                # A failed cleanup invalidates the game; no process can be reused.
                restore()
    return {'status':'draw' if ref.winner==0 else 'won','winner':ref.winner,
            'winner_actor':colors.get(ref.winner),'plies':len(ref.history)}


def verify_bundle(path):
    hashes={name:sha(path.parent/name) for name in PIN}
    if hashes != PIN or sha(path)!=RAPFI_EXE_HASH:
        raise ValueError('requires the verified 250615 Linux AVX512-VNNI bundle and stock config next to the binary (see docs/rapfi.md)')
    return hashes


def setup(brain,actor,variant,ms,setup_ms,threads):
    if req(brain,'START 15',setup_ms)[0]!='OK': raise MatchError(f'{actor}: START failed')
    for option in ('rule 1',f'timeout_turn {ms}','timeout_match 0','pondering 0','strength 100',f'thread_num {threads}'):
        brain.send('INFO '+option)
    if req(brain,WARM,setup_ms)[0] not in ('6,7','11,7'):
        raise MatchError(f'{actor}: neutral warm-up failed')
    if actor=='rapfi': brain.send('YXHASHCLEAR')
    if req(brain,'RESTART',setup_ms)[0]!='OK': raise MatchError(f'{actor}: reset failed')
    if brain.warning: raise MatchError(f'{actor}: {brain.warning}')
    if actor=='rapfi':
        if not any('load weight from mix9svqstandard_bs15.bin.lz4' in s for s in brain.info):
            raise MatchError('Rapfi standard NNUE load not verified')
    else:
        # Require the candidate's explicit capability echo: legacy versions may
        # silently ignore INFO opening and occasionally choose a legal B3 by chance.
        mode='longpro' if variant=='long-pro' else 'pro'
        brain.send('INFO opening '+mode)
        ack,_=req(brain,'YXOPENINGINFO',setup_ms)
        if ack!='OPENING '+mode.upper(): raise MatchError(f'candidate opening setup failed: {ack!r}')
    return list(brain.info)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate',required=True,type=Path)
    p.add_argument('--rapfi',required=True,type=Path)
    p.add_argument('--variant',choices=MIN_DISTANCE,required=True)
    p.add_argument('--candidate-color',choices=['black','white'],required=True)
    p.add_argument('--turn-ms',type=int,default=20000)
    p.add_argument('--setup-ms',type=int,default=15000)
    p.add_argument('--threads',type=int,default=1)
    p.add_argument('--out',type=Path,help='new JSONL file; default stdout')
    args=p.parse_args(argv)
    if min(args.turn_ms,args.setup_ms,args.threads)<1: p.error('positive limits required')
    paths={'candidate':args.candidate.resolve(strict=True),'rapfi':args.rapfi.resolve(strict=True)}
    weights=verify_bundle(paths['rapfi'])
    with ExitStack() as res:
        dest=res.enter_context(args.out.open('x')) if args.out else sys.stdout
        def emit(rec):
            dest.write(json.dumps(rec,sort_keys=True)+'\n');dest.flush()
        def finish(rc,result):
            emit({'type':'result',**result});return rc
        emit({'type':'manifest','utc':datetime.now(timezone.utc).isoformat(),
              'schema':1,'variant':args.variant,'candidate_color':args.candidate_color,
              'turn_ms':args.turn_ms,'setup_ms':args.setup_ms,'strength':100,'thread_request':args.threads,
              'cpu_affinity':sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None,
              'platform':platform.platform(),'binary_sha256':{k:sha(v) for k,v in paths.items()},
              'rapfi_release':'250615','stock_files_sha256':weights,'stock_caution_factor':3,
              'qualification':'single game only; declare full resource profile and evaluate each variant over all 10 games'})
        try:
            brains={}
            for who,path in paths.items():
                b=brains[who]=Brain([str(path)],str(path.parent))
                res.callback(b.close)
                evidence=setup(b,who,args.variant,args.turn_ms,args.setup_ms,args.threads)
                emit({'type':'setup','actor':who,'messages':evidence})
            def ask(who,cmd,ms):
                val=req(brains[who],cmd,ms)
                if brains[who].warning:raise MatchError(f'{who}: {brains[who].warning}')
                return val
            def restore():
                # ABOUT is a synchronous barrier for both prior silent commands.
                ident,_=ask('rapfi','YXBLOCKRESET\nINFO caution_factor 3\nABOUT',args.setup_ms)
                if not ident.startswith('name="Rapfi"'):raise MatchError('Rapfi cleanup barrier failed')
                emit({'type':'mask_restored','range':'square3_line4'})
            result=run_board(args.variant,1 if args.candidate_color=='black' else 2,
                             args.turn_ms,ask,restore,emit)
            return finish(0,result)
        except (MatchError,OSError,ValueError) as e:
            return finish(1,{'status':'incomplete','reason':str(e),'winner':None})

if __name__=='__main__':
    sys.exit(main())

