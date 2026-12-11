"""Test a built stdin/stdout PBrain with CRLF, using only stdlib. No games/network."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
def run(exe, lines):
    payload=('\r\n'.join([*lines,'END',''])).encode('ascii')
    completed=subprocess.run([str(exe)],input=payload,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                             check=True,timeout=8)
    return completed.stdout.decode('ascii').splitlines()
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def smoke(exe):
    exe=exe.resolve(strict=True)
    out=run(exe,['ABOUT','START 15','INFO rule 1','INFO timeout_turn 300',
                 'INFO thread_num 3','BEGIN','TURN 8,8','RESTART','BEGIN'])
    need(len(out)==6 and 'name=' in out[0] and out[1:3]==['OK','7,7'] and out[-2:]==['OK','7,7'],f'bad session: {out}')
    match=re.fullmatch(r'(\d+),(\d+)',out[3]);need(bool(match),str(out))
    x,y=map(int,match.groups());need(0<=x<15 and 0<=y<15 and (x,y)not in ((7,7),(8,8)),str(out))
    # Chronological, 4 stones/side. The only winning black stone is (11,7).
    board=['7,7,1','6,7,2','8,7,1','1,1,2','9,7,1','3,2,2','10,7,1','11,11,2']
    outcomes={}
    for rule in (0,1,4,9):
        answer=run(exe,['START 15',f'INFO rule {rule}','INFO thread_num 3','INFO timeout_turn 300','BOARD',*board,'DONE'])
        need(answer==['OK','11,7'],f'rule {rule}: {answer}')
        outcomes[str(rule)]=answer[1]
    return {'sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'handshake':True,'turn':'legal',
            'restart_center':[7,7],'forced_win_by_rule':outcomes,'wire':'ASCII CRLF stdin/stdout'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('engine',type=Path)
    print(json.dumps(smoke(p.parse_args().engine),indent=2))
