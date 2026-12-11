#!/usr/bin/env python3
"""Strict, forward-only shared-Linux Standard SETUP. No fixture, score, match, or CPU-usage claim."""
import argparse,hashlib,hmac,json,os,re,secrets,select,signal,subprocess,sys,time
from pathlib import Path
sys.dont_write_bytecode=True
import formal_standard_series as old
import formal_setup_observer_v2 as obs
CP=[4,5,6];AS=1<<30;M=128<<20
C='candidate';R='rapfi';ROLES=(C,R)
HASH=r'MESSAGE Transposition table full: (?:[0-9]{1,2}|100)\.[0-9]%'
PROFILE='SEARCH_PROFILE v1 deep_search=1 ceiling=16 thread_num=3 team_limit=3'
CONFIG='MESSAGE Load config from "config.toml"'
EMPTY=hashlib.sha256(b'').hexdigest()
def need(b,m):
    if not b:raise ValueError(m)
def listcmds(role):
    # (phase, command, exact reply or '@' sentinel). '#' is a non-command observation.
    ident=old.AP if role==C else old.BP
    def fence(p):
        yield p,'ABOUT',ident
        if role==R:yield p,'YXSHOWHASHUSAGE','@hash'
    yield 'start','START 15','OK';yield from fence('start')
    for q in old.formal.info_commands(3,M)['candidate' if role==C else 'opponent']:yield 'options',q,None
    yield from fence('options')
    if role==C:yield 'before','YXSEARCHPROFILE',PROFILE
    yield 'before','#',None
    yield 'warm',old.WARM,'@warm'
    yield from fence('warm')
    if role==R:yield 'clear','YXHASHCLEAR',old.CLEAR;yield from fence('clear')
    yield 'reset','RESTART','OK';yield from fence('reset')
    if role==C:yield 'after','YXSEARCHPROFILE',PROFILE
    yield 'after','#',None
    if role==R:
        for i,seq in enumerate([1,3,1,3],1):
            p=f'count{i}-{seq}';yield p,f'INFO thread_num {seq}',None
            yield from fence(p);yield p,'#',None
def contract():
    d=Path(__file__).resolve().parent
    return dict(purpose='fresh-two-process-setup-only-v2',candidate=old.CAND,rapfi=old.OPP,assets=old.ASSETS,archive=old.formal.STABLE['archive'],
      release='250615',source=old.formal.STABLE['commit'],resources=old.resources(CP,AS,M),
      options='exact stock binaries; standard strength=100 requested, no ponder, 20000ms turn, no match timeout',roles=list(ROLES),
      setup_deadline_ms=30000,expected_n=[1,3,1,3],identity_method='per-process secret HMAC-SHA256 of task id and kernel start tick, same set before+after, complete 3/1/3/1/3 replacement observed',only_board=old.WARM,maximum_warmups_per_role=1,
      eligible_for_competition=False,competitive_plies_allowed=0,attempts=1,
      code={**old.code(),**{f:old.sha(d/f) for f in ('formal_setup_observer_v2.py','formal_setup_gate_v2.py')}})
def stageside(s,d,arc,ca):
    k=contract();need(old.sha(arc)==k['archive'] and old.sha(ca)==k['candidate'],'external input mismatch')
    h=old.host();old.hostcheck(h,k['resources']);s.mkdir(mode=0o700);e=s/'evidence';e.mkdir()
    for side in ROLES:(s/side).mkdir()
    old.freeze(ca,s/C/'engine',k['candidate'],0o500)
    for nm,hh in {old.EXE:old.OPP,**old.ASSETS}.items():old.freeze(d/nm,s/R/nm,hh,0o500 if nm==old.EXE else 0o400)
    old.once(e/'manifest.json',dict(contract=k,host=h,nonce=secrets.token_hex(32),created=old.utc()));return old.sha(e/'manifest.json')
def manifest(e,sid):
    need(re.fullmatch('[0-9a-f]{64}',sid) and old.sha(e/'manifest.json')==sid,'scope mismatch');m=old.obj(e/'manifest.json')
    need(m['contract']==contract(),'different method');return m
def prepare(s,sid):
    e=s/'evidence';m=manifest(e,sid);h=old.host();need(h==m['host'],'host changed');old.hostcheck(h,m['contract']['resources'])
    for side,assets in ((C,{'engine':old.CAND}),(R,{old.EXE:old.OPP,**old.ASSETS})):
        d=s/side;need(not d.is_symlink() and {f.name for f in d.iterdir()}==set(assets),'unscoped book/runtime input')
        for n,ha in assets.items():
            p=d/n;need(not p.is_symlink() and p.is_file() and old.sha(p)==ha,'asset drift')
    need({p.name for p in e.iterdir()}=={'manifest.json'},'already attempted; no resume');old.once(e/'started.json',dict(scope=sid))
def sanitize(line):
    if line in {old.AP,old.BP,old.MIX,old.NEURAL,old.CLEAR,CONFIG,'OK','6,7','11,7','UNKNOWN'} or re.fullmatch(HASH,line) or re.fullmatch(r'SEARCH_PROFILE v1 deep_search=[01] ceiling=[0-9]+ thread_num=[0-9]+ team_limit=[0-9]+',line):return {'raw':line}
    return {'sha256':hashlib.sha256(line.encode()).hexdigest()}
def expected(exp,line):
    if exp=='@hash':return bool(re.fullmatch(HASH,line))
    if exp=='@warm':return line in ('6,7','11,7')
    return exp==line
def safe_detail(line):
    lo=line.lower()
    if 'load weight' in lo and line!=old.NEURAL:return False
    if 'evaluator set to' in lo and line!=old.MIX:return False
    return (line.startswith(('MESSAGE ','DEBUG ')) and not line.startswith('MESSAGE Transposition table full:') and
            not any(s in line.lower() for s in ('failed','fallback','cannot load','unable to load','error')))
def witnessed(child,key):
    # Salt never logged. Tokens are unique to this one process; PIDs/start ticks are never published.
    def tokens():
        if not isinstance(child,subprocess.Popen) or child.poll() is not None:raise ValueError('not live')
        head=Path('/proc')/str(child.pid)
        if int(obs._fields((head/'status').read_text())['PPid'])!=os.getpid():raise ValueError('not own child')
        out=[]
        for t in (head/'task').iterdir():
            tid=int(t.name);stat=(t/'stat').read_text().rsplit(')',1)[1].split()
            tick=int(stat[19])  # Linux stat field 22, suffix starts at field 3; comm may include a ')'.
            out.append(hmac.new(key,f'{tid}:{tick}'.encode(),hashlib.sha256).hexdigest())
        return sorted(out)
    raw={};errors={}
    def get(which):
        try:return tokens()
        except (OSError,ValueError,KeyError,IndexError) as ex:errors[which]=type(ex).__name__;return None
    raw['before']=get('before');row=obs.sample_child(child,'options_fenced');raw['after']=get('after')
    raw['errors']=errors;row['pseudonymous_task_ids']=raw
    return row
def token_set(r):
    x=r.get('pseudonymous_task_ids',{});ids=x.get('before')
    need(x.get('errors')=={} and isinstance(ids,list) and ids==x.get('after') and len(ids)==r.get('enumerated_before') and
         all(isinstance(t,str) and re.fullmatch('[0-9a-f]{64}',t) for t in ids) and ids==sorted(set(ids)),
         'inconsistent or missing stable task identities')
    return set(ids)
def topology(rows):
    # Compare within ONE warmed process: absolute overhead need not be known, but the baseline must return.
    need(len(rows)==5,'missing reversible sequence')
    counts=[];groups=[]
    for r in rows:
        v=obs.interpret(r,CP,AS,1);need(v['task_observation']=='consistent' and v['os_limits']=='match','OS envelope or task observation unverified')
        counts.append(v['observed_visible_count']);groups.append(token_set(r))
    # Reversals are isolated INFO thread_num requests, interleaved with identical read-only fences.
    after,low,high,low2,high2=counts
    need(low==low2 and high==high2==after and high-low==2,'requested 1/3/1/3 thread response unverified')
    # Stable search set is replaced, not merely resized, in the pinned release source.
    stable=set.intersection(*groups);teams=(3,1,3,1,3)
    need(all(len(g-stable)==n for g,n in zip(groups,teams)),'unaccounted persistent/ephemeral OS tasks')
    for j,(x,y) in enumerate(zip(groups,groups[1:])):
        need(len(x-y)==teams[j] and len(y-x)==teams[j+1], 'thread identities did not reversibly replace')
    return counts
def osver(r):
    token_set(r)
    v=obs.interpret(r,CP,AS,1);need(v['task_observation']=='consistent' and v['os_limits']=='match','OS envelope or task observation unverified')
def check_diag(role,seen):
    if role==R:need({old.MIX,old.NEURAL,old.CLEAR}<=set(seen),'missing exact evaluator/Standard NNUE/cache-clear messages')
class Chan:
    def __init__(self,br,raw,emit,role):
        self.br=br;self.raw=raw;self.emit=emit;self.role=role;self.deadline=time.monotonic()+30
    def send(self,p,cmd):
        self.emit(dict(t='sent',side=self.role,phase=p,command=cmd));data=(cmd+'\n').encode('ascii')
        need(time.monotonic()<self.deadline and os.write(self.br.p.stdin.fileno(),data)==len(data),'write/deadline')
    def receive(self,p):
        buf=self.br.buf;fd=self.br.p.stdout.fileno()
        while True:
            j=buf.find(b'\n')
            if j>=0:
                b=bytes(buf[:j]);del buf[:j+1];line=b.decode('utf-8','strict').strip()
                self.emit(dict(t='received',side=self.role,phase=p,**sanitize(line)));return line
            rem=self.deadline-time.monotonic();need(rem>0 and select.select([fd],[],[],rem)[0],'reply deadline')
            b=os.read(fd,4096);self.raw.write(b);os.fsync(self.raw.fileno());need(b and len(buf)+len(b)<65536,'closed/oversized reply');buf.extend(b)
def perform(role,w,sample,emit):
    seen=[];rack=[]
    for phase,cmd,ex in listcmds(role):
        if cmd=='#':
            v=sample(phase)
            emit(dict(t='os',side=role,phase=phase,row=v));osver(v)
            if role==R and phase!='before':rack.append(v)
            continue
        w.send(phase,cmd)
        if ex is None:continue
        for i in range(160):
            line=w.receive(phase);seen.append(line)
            if expected(ex,line):break
            need(safe_detail(line),'unexpected protocol or fallback')
        else:raise ValueError('excess unsolicited output')
    check_diag(role,seen)
    if role==R:topology(rack)
    emit(dict(t='side_checks_complete',side=role))
def attempt(s,sid):
    prepare(s,sid);e=s/'evidence';failure=None;ends={}
    with (e/'journal.jsonl').open('xb') as j:
        emit=lambda v:old.put(j,v);emit(dict(t='begin',scope=sid))
        for role in ROLES:
            br=None;w=None
            er=s/(role+'-stderr');so=s/(role+'-stdout')
            with er.open('xb',buffering=0) as se,so.open('xb',buffering=0) as raw:
                try:
                    bpath=s/role/('engine' if role==C else old.EXE)
                    br=old.startproc(bpath,role,{'resources':old.resources(CP,AS,M)},se);w=Chan(br,raw,emit,role)
                    salt=secrets.token_bytes(32)
                    perform(role,w,lambda ph:witnessed(br.p,salt),emit)
                except Exception as ex:failure=str(ex) if type(ex) is ValueError else type(ex).__name__
                finally:
                    x=None
                    if br is not None:
                        if br.p.poll() is None:
                            try:
                                w.deadline=time.monotonic()+2;w.send('end','END');br.p.wait(timeout=2)
                            except (ValueError,subprocess.TimeoutExpired,OSError):
                                failure=failure or 'END failed'
                                try:os.killpg(br.p.pid,signal.SIGKILL)
                                except ProcessLookupError:pass
                        else:failure=failure or 'premature end'
                        br.p.wait();x=br.p.returncode;br.sel.close();os.set_blocking(br.p.stdout.fileno(),False)
                        try:tail=os.read(br.p.stdout.fileno(),65536)
                        except BlockingIOError:tail=None
                        if tail:raw.write(tail);os.fsync(raw.fileno())
                        if tail!=b'' or br.buf:failure=failure or 'residual stdout'
                        br.p.stdout.close();br.p.stdin.close()
                    if x!=0 or er.stat().st_size:failure=failure or 'unclean exit/stderr'
                    ends[role]=x;emit(dict(t='end',side=role,exit=x,stderr=old.sha(er),stdout=old.sha(so)))
            if failure:break
        emit(dict(t='finish',scope=sid,reason=failure,ends=ends))
    status='SETUP_OBSERVED_NO_GAMES' if not failure else 'QUARANTINED_NO_RETRY'
    r={'scope':sid,'result':status,'competitive_plies':0,'eligible_to_score':False,'files':{n:old.sha(e/n) for n in ('journal.jsonl','started.json')}}
    old.once(e/'receipt.json',r);return {'receipt':old.sha(e/'receipt.json'),**r}
def audit(e,sid,anchor):
    manifest(e,sid);need({p.name for p in e.iterdir()}=={'manifest.json','started.json','journal.jsonl','receipt.json'} and all(p.is_file() and not p.is_symlink() for p in e.iterdir()),'wrong evidence inventory')
    need(old.sha(e/'receipt.json')==anchor and old.obj(e/'started.json')==dict(scope=sid),'external receipt/start')
    z=old.rows(e/'journal.jsonl');r=old.obj(e/'receipt.json');need(z[0]==dict(t='begin',scope=sid) and z[-1]['t']=='finish' and z[-1]['scope']==sid,'unsealed start or finish')
    failure=z[-1]['reason'];state='QUARANTINED_NO_RETRY' if failure else 'SETUP_OBSERVED_NO_GAMES'
    need(r==dict(scope=sid,result=state,competitive_plies=0,eligible_to_score=False,files={n:old.sha(e/n) for n in ('journal.jsonl','started.json')}),'scope/receipt mismatch')
    idx=1;end=z[-1];out={}
    # For a quarantine the sealed prefix is preserved; never promote a partial audit to setup success.
    permitted={(role,p,cmd) for role in ROLES for p,cmd,_ in listcmds(role) if cmd!='#'}|{(role,'end','END') for role in ROLES}
    need(all((q['side'],q['phase'],q['command']) in permitted for q in z if q['t']=='sent'),'foreign/competitive command')
    if failure:return dict(status=state,reason=failure,verified_completed_setup=False,competitive_plies=0)
    for role in ROLES:
        observed=[];seen=[]
        for phase,cmd,ex in listcmds(role):
            if cmd=='#':
                q=z[idx];idx+=1;need(q['t']=='os' and q['side']==role and q['phase']==phase,'snapshot order');osver(q['row'])
                if role==R and phase!='before':observed.append(q['row'])
                continue
            need(z[idx]==dict(t='sent',side=role,phase=phase,command=cmd),'out-of-order or altered command');idx+=1
            if ex is None:continue
            while idx<len(z):
                q=z[idx];idx+=1;need(q['t']=='received' and q['phase']==phase and q['side']==role,'missing reply')
                if 'sha256' in q:need(re.fullmatch('[0-9a-f]{64}',q['sha256']),'malformed diagnostic digest');continue
                val=q['raw'];seen.append(val)
                if expected(ex,val):break
                need(safe_detail(val),'invalid reply')
            else:raise ValueError('no matching reply')
        check_diag(role,seen)
        if role==R:out['rapfi_warmed_pre3_and_reversible_counts']=topology(observed)
        need(z[idx]==dict(t='side_checks_complete',side=role) and z[idx+1]==dict(t='sent',side=role,phase='end',command='END'),'missing role gate')
        q=z[idx+2];need(q['t']=='end' and q['side']==role and q['exit']==0 and q['stderr']==EMPTY and re.fullmatch('[0-9a-f]{64}',q['stdout']),'unclean exit');idx+=3
    need(idx==len(z)-1 and end['ends']=={C:0,R:0},'post-setup records')
    return dict(status=state,verified_completed_setup=True,competitive_plies=0,search_utilization=None,eligible_to_score=False,**out)
def cli():
    p=argparse.ArgumentParser(description=__doc__);sp=p.add_subparsers(dest='command',required=True);sp.add_parser('plan')
    q=sp.add_parser('stage')
    for k in ('state','distribution','archive','candidate'):q.add_argument('--'+k,type=Path,required=True)
    q=sp.add_parser('setup');q.add_argument('--state',type=Path,required=True);q.add_argument('--scope',required=True)
    q=sp.add_parser('audit');q.add_argument('--evidence',type=Path,required=True);q.add_argument('--scope',required=True);q.add_argument('--receipt',required=True);a=p.parse_args()
    try:
        if a.command=='plan':o=contract()
        elif a.command=='stage':o={'scope':stageside(a.state,a.distribution,a.archive,a.candidate),'engine_starts':0}
        elif a.command=='setup':o=attempt(a.state,a.scope)
        else:o=audit(a.evidence,a.scope,a.receipt)
        print(json.dumps(o,indent=2));return 2 if o.get('status',o.get('result'))=='QUARANTINED_NO_RETRY' else 0
    except (ValueError,OSError,KeyError,TypeError,IndexError) as e:print('UNVERIFIED',type(e).__name__,file=sys.stderr);return 2
if __name__=='__main__':sys.exit(cli())
