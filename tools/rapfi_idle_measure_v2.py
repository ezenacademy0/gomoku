#!/usr/bin/env python3
"""One-shot official Rapfi *idle only* Linux observation. No move/search/game or retry interface."""
import argparse,hashlib,json,os,re,secrets,select,signal,subprocess,sys,time
from pathlib import Path
sys.dont_write_bytecode=True
import formal_standard_series as base
import formal_setup_observer_v2 as ob

CPUS=[4,5,6];AS=1<<30;MEM=128<<20
OPTIONS=('INFO rule 1','INFO timeout_match 0','INFO timeout_turn 20000','INFO time_left 2147483647',
         'INFO strength 100','INFO thread_num 3','INFO pondering 0','INFO max_memory 134217728')
PHASES=(('started_fenced',('START 15','ABOUT','YXSHOWHASHUSAGE'),2),
        ('options_fenced',(*OPTIONS,'ABOUT','YXSHOWHASHUSAGE'),4),
        ('restarted_fenced',('RESTART','ABOUT','YXSHOWHASHUSAGE'),4))
ALL_CMDS={c for _,cs,_ in PHASES for c in cs}|{'END'}
def need(b,m):
    if not b:raise ValueError(m)
def contract():
    here=Path(__file__).resolve().parent
    return dict(purpose='one-process-idle-measurement-only',source=base.formal.STABLE['commit'],archive=base.formal.STABLE['archive'],
                binary=base.OPP,assets=base.ASSETS,resources=base.resources(CPUS,AS,MEM),attempts=1,engine='Rapfi-stable-250615',
                candidate=None,competitive_plies_allowed=0,allowed_commands=sorted(ALL_CMDS),
                phases=[{'phase':p,'commands':list(cs),'historical_prediction':n} for p,cs,n in PHASES],
                code={**base.code(),**{p:base.sha(here/p) for p in ('rapfi_idle_measure_v2.py','formal_setup_observer_v2.py')}})
def stage(s,d,arc):
    k=contract();need(base.sha(arc)==k['archive'],'release archive mismatch');h=base.host();base.hostcheck(h,k['resources'])
    s.mkdir(mode=0o700);e=s/'evidence';e.mkdir();rt=s/'runtime';rt.mkdir()
    for nm,ha in {base.EXE:base.OPP,**base.ASSETS}.items():base.freeze(d/nm,rt/nm,ha,0o500 if nm==base.EXE else 0o400)
    base.once(e/'manifest.json',dict(contract=k,host=h,nonce=secrets.token_hex(32),created=base.utc()));return base.sha(e/'manifest.json')
def load(e,sid):
    need(re.fullmatch(r'[0-9a-f]{64}',sid) and base.sha(e/'manifest.json')==sid,'manifest pin mismatch')
    m=base.obj(e/'manifest.json');need(m['contract']==contract(),'different method/assets/profile');return m
def start_after_pin(s,sid):
    e=s/'evidence';m=load(e,sid);rt=s/'runtime';h=base.host();need(h==m['host'],'host changed');base.hostcheck(h,m['contract']['resources'])
    need(not rt.is_symlink() and {p.name for p in rt.iterdir()}=={base.EXE,*base.ASSETS},'foreign runtime')
    for nm,ha in {base.EXE:base.OPP,**base.ASSETS}.items():
        f=rt/nm;need(f.is_file() and not f.is_symlink() and base.sha(f)==ha,'runtime asset changed')
    need({p.name for p in e.iterdir()}=={'manifest.json'},'scope already attempted')
    base.once(e/'started.json',{'scope':sid});return rt
class IO:
    def __init__(self,br,raw,emit):
        self.br=br;self.raw=raw;self.emit=emit;self.deadline=time.monotonic()+25
    def send(self,stage,cmd):
        need(cmd in ALL_CMDS,'command not permitted');self.emit({'type':'command','phase':stage,'command':cmd})
        data=(cmd+'\n').encode('ascii');fd=self.br.p.stdin.fileno()
        need(time.monotonic()<self.deadline,'overall idle deadline');need(os.write(fd,data)==len(data),'short write')
    def get(self,stage):
        fd=self.br.p.stdout.fileno();buf=self.br.buf
        while True:
            at=buf.find(b'\n')
            if at>=0:
                raw=bytes(buf[:at]);del buf[:at+1];r=raw.decode('utf-8','strict').strip()
                ob.remember_reply(self.emit,stage,r);return r
            rem=self.deadline-time.monotonic();need(rem>0 and select.select([fd],[],[],rem)[0],'idle reply deadline')
            block=os.read(fd,4096);self.raw.write(block);os.fsync(self.raw.fileno())  # even unexpected bytes precede interpretation
            need(block and len(buf)+len(block)<65536,'closed or oversized idle output');buf.extend(block)
    def act(self,stage,cmd):
        self.send(stage,cmd)
        if cmd.startswith('INFO '):return
        for _ in range(128):
            x=self.get(stage)
            if cmd in ('START 15','RESTART') and x=='OK':return
            if cmd=='ABOUT' and x==ob.EXPECTED_ABOUT:return
            if cmd=='YXSHOWHASHUSAGE' and re.fullmatch(r'MESSAGE Transposition table full: (?:[0-9]{1,2}|100)\.[0-9]%',x):return
            need(x.startswith(('MESSAGE ','DEBUG ')) and not x.startswith('MESSAGE Transposition table full:') and not any(w in x.lower() for w in ('error','failed','fallback','cannot load','unable to load')),'unexpected idle reply')
        raise ValueError('excess unsolicited replies')
def sequence(actor,observe):
    for phase,cmds,pred in PHASES:
        for cmd in cmds:actor.act(phase,cmd)
        row=observe(phase,pred)
        need(row.get('os_limits')!='mismatch','observed OS resource ceiling mismatch')
        # Inconsistent/missing procfs view is explicitly evidence of uncertainty, not a competitive pass.
        # Hard ceilings are installed pre-exec; a direct independently observable ceiling mismatch stops immediately.
def run(s,sid):
    rt=start_after_pin(s,sid);e=s/'evidence';err=s/'stderr';stdout=s/'stdout';br=None;reason=None;exitcode=None
    with (e/'journal.jsonl').open('xb') as j,err.open('xb',buffering=0) as se,stdout.open('xb',buffering=0) as so:
        emit=lambda row:base.put(j,row);emit(dict(type='start',scope=sid))
        try:
            br=base.startproc(rt/base.EXE,'rapfi',{'resources':base.resources(CPUS,AS,MEM)},se);a=IO(br,so,emit)
            def sampled(phase,pred):
                r=ob.sample_child(br.p,phase);emit(r)
                v=ob.interpret(r,CPUS,AS,pred);emit(dict(type='idle_interpretation_v2',phase=phase,**v))
                if r.get('process_affinity') is not None:need(r['process_affinity']==CPUS,'actual affinity mismatch')
                if r.get('soft_hard_as') is not None:need(r['soft_hard_as']==[AS,AS],'actual address-space mismatch')
                for t in r.get('task_summaries',[]):need(t['cpu_mask'] is None or t['cpu_mask']==CPUS,'actual task affinity mismatch')
                return v
            sequence(a,sampled)
        except Exception as ex:
            reason=str(ex) if type(ex) is ValueError else 'bounded idle probe failed: '+type(ex).__name__
        finally:
            if br is not None:
                if br.p.poll() is None:
                    try:
                        a.deadline=time.monotonic()+2;a.send('end','END');br.p.wait(timeout=2)
                    except (OSError,subprocess.TimeoutExpired,ValueError):
                        reason=reason or 'END could not complete'
                        try:os.killpg(br.p.pid,signal.SIGKILL)
                        except ProcessLookupError:pass
                else:reason=reason or 'premature process end'
                br.p.wait();exitcode=br.p.returncode;br.sel.close();os.set_blocking(br.p.stdout.fileno(),False)
                try:tail=os.read(br.p.stdout.fileno(),65536)
                except BlockingIOError:tail=None
                if tail:so.write(tail);os.fsync(so.fileno())
                if br.buf or tail!=b'':reason=reason or 'unconsumed trailing output'
                br.p.stdout.close();br.p.stdin.close()
            if exitcode!=0 or err.stat().st_size:reason=reason or 'unclean exit or stderr'
            emit(dict(type='finish',scope=sid,exit=exitcode,reason=reason,stdout_sha256=base.sha(stdout),stderr_sha256=base.sha(err),competitive_plies=0))
    out=dict(scope=sid,status='OBSERVATION_COMPLETE' if reason is None else 'INCOMPLETE_NO_RETRY',games=0,scored=0,
             files={n:base.sha(e/n) for n in ('started.json','journal.jsonl')})
    base.once(e/'receipt.json',out);return {**out,'receipt_sha256':base.sha(e/'receipt.json')}
def cli():
    a=argparse.ArgumentParser(description=__doc__);sp=a.add_subparsers(dest='mode',required=True);sp.add_parser('plan')
    q=sp.add_parser('stage');q.add_argument('--state',type=Path,required=True);q.add_argument('--distribution',type=Path,required=True);q.add_argument('--archive',type=Path,required=True)
    q=sp.add_parser('observe');q.add_argument('--state',type=Path,required=True);q.add_argument('--scope',required=True)
    x=a.parse_args()
    try:
        if x.mode=='plan':out=contract()
        elif x.mode=='stage':out={'scope':stage(x.state,x.distribution,x.archive),'starts':0}
        else:out=run(x.state,x.scope)
        print(json.dumps(out,indent=2));return 2 if out.get('status')=='INCOMPLETE_NO_RETRY' else 0
    except (OSError,ValueError,RuntimeError) as ex:print('UNVERIFIED',type(ex).__name__,file=sys.stderr);return 2
if __name__=='__main__':sys.exit(cli())
