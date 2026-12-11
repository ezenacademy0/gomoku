#!/usr/bin/env python3
"""Separate one-shot ordinary Standard controller; stable release only. Stage and run are explicit."""
import argparse,contextlib,ctypes,hashlib,json,os,platform,re,secrets,selectors,signal,subprocess,sys,time
from pathlib import Path
from types import SimpleNamespace
sys.dont_write_bytecode=True
import formal_standard_plan as formal
import match
from rapfi_wire_sync import Wire,WireError,NS,now
from formal_standard_plan import need
from datetime import datetime,timezone

EXE='pbrain-rapfi-linux-clang-avx512vnni'
CAND=formal.CANDIDATE; OPP=formal.STABLE['executable']
ASSETS={'config.toml':formal.STABLE['config'],'model210901.bin':formal.STABLE['classical'],
        'mix9svqstandard_bs15.bin.lz4':formal.STABLE['standard_nnue'],
        'mix9svqfreestyle_bsmix.bin.lz4':'6bc0d1b0ff8e1d857f7f412923cd458f38f1a435087c91ae71fec3676c23ef62',
        'mix9svqrenju_bs15_black.bin.lz4':'7ab8c974c30da07717ce6a504616a62ac8c981500503f0ced0fadefd3f46c5ec',
        'mix9svqrenju_bs15_white.bin.lz4':'a31f318518d3b5630489054d9eb013fd5353c553999640c2bcfd8d95e6fe4e4e'}
AP='name="Gomoku baseline", version="0.1"'
BP='name="Rapfi", version="0.43.01 (clang++ 19.1.7 on Linux SSE41 AVX2 AVX512 BMI2 VNNI)", author="Rapfi developers (see AUTHORS file)", country="China"'
WARM='BOARD\n7,7,1\n1,1,2\n8,7,1\n3,1,2\n9,7,1\n1,3,2\n10,7,1\n3,3,2\nDONE'
NEURAL='MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4'
MIX='MESSAGE Evaluator set to mix9svq.'
CLEAR='MESSAGE Transposition table cleared.'
SETUP=30000;TURN=20000
ROLES=('candidate','rapfi')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pack(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
def utc():return datetime.now(timezone.utc).isoformat()
def fsyncdir(d):
    fd=os.open(d,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
def put(f,x):f.write(pack(x));f.flush();os.fsync(f.fileno())
def once(p,x):
    with p.open('xb') as f:put(f,x)
    fsyncdir(p.parent)
def obj(p):return json.loads(p.read_bytes())
def rows(p):
    b=p.read_bytes();need(b and b.endswith(b'\n'),'empty or torn journal')
    return [json.loads(r) for r in b.splitlines()]
def code():
    t=Path(__file__).parent
    return {n:sha(t/n) for n in ('formal_standard_series.py','formal_standard_plan.py','rapfi_wire_sync.py','match.py')}
def fixed():
    return dict(profile='standard-stable-250615-deep-shared-v1',candidate=CAND,rapfi=OPP,assets=ASSETS,
        stable_source=formal.STABLE['commit'],archive_sha=formal.STABLE['archive'],code=code(),size=15,rule='standard',hard_ms=TURN,
        nominal_ms=TURN,setup_ms=SETUP,required=9,planned=10,overrides=False,automatic_retry=False,
        resource_claim='equal enforced affinity and address-space ceilings on shared Linux; no dedicated core/physical memory reservation or universal strongest claim',
        env='LANG=C LC_ALL=C PATH=system-default; no inherited debug/fixed-depth/preload/search options')
def host():
    need(sys.platform.startswith('linux'),'live phases require Linux')
    cpu=Path('/proc/cpuinfo').read_text().split('\n\n')[0]
    field=lambda k:next((l.split(':',1)[1].strip() for l in cpu.splitlines() if l.split(':',1)[0].strip()==k),'unknown')
    cg={}
    for key in ('cpu.max','memory.max'):
        # These are observations only; lack of a visible ancestor guarantee stays unknown.
        pp=Path('/sys/fs/cgroup')/key;cg[key]=pp.read_text().strip() if pp.is_file() else 'unknown'
    return dict(cpu_model=field('model name'),isa_flags=field('flags').split(),arch=platform.machine(),kernel=platform.release(),
                parent_affinity=sorted(os.sched_getaffinity(0)),cgroup_root_observations=cg)
def resources(cp,asb,tt):
    need(type(cp) is list and cp==sorted(set(cp)) and 1<=len(cp)<=256 and all(type(x) is int and x>=0 for x in cp),'invalid CPU list')
    need(type(asb) is int and type(tt) is int and 16<<20<=tt<=2**31-1 and tt+(256<<20)<=asb<=(128<<30),
         'need positive explicit TT bytes, bounded virtual memory and headroom')
    return dict(cpus=cp,per_engine_address_space_bytes=asb,rapfi_max_memory_bytes=tt)
def hostcheck(h,r):
    need(set(r['cpus'])<=set(h['parent_affinity']) and h['arch']=='x86_64' and
         {'avx512_vnni','avx512f','bmi2'}<=set(h['isa_flags']),'CPU mask/ISA unavailable')
    q=h['cgroup_root_observations']['cpu.max'].split()
    if len(q)==2 and q[0]!='max':need(len(r['cpus'])<=max(1,int(q[0])//int(q[1])),'requested thread budget exceeds visible quota')
    q=h['cgroup_root_observations']['memory.max']
    if q.isdigit():need(2*r['per_engine_address_space_bytes']+(64<<20)<=int(q),'both memory envelopes exceed visible cgroup limit')
    need(2*r['per_engine_address_space_bytes']+(64<<20)<=int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')))*1024,'insufficient visible current headroom')
def verify_private(s,m):
    p=s/'private';d=p/'rapfi'
    need(set(x.name for x in d.iterdir())=={EXE,*ASSETS} and {x.name for x in (p/'candidate').iterdir()}=={'engine'},'unregistered book, runtime file or database')
    for f,h in [(p/'candidate/engine',CAND),(d/EXE,OPP)]+[(d/n,h) for n,h in ASSETS.items()]:
        need(not f.is_symlink() and sha(f)==h,'private binary/config/model changed')
def freeze(src,dst,h,mode):
    need(src.is_file() and not src.is_symlink() and sha(src)==h,'unverified input: '+dst.name)
    with dst.open('xb') as f:f.write(src.read_bytes());f.flush();os.fsync(f.fileno())
    need(sha(dst)==h,'changed during copy');dst.chmod(mode)
def stage(a):
    need(a.purpose in ('preflight-only','competitive'),'invalid scope purpose')
    s=a.state;rs=resources(a.cpus,a.address_space,a.tt_bytes);h=host();hostcheck(h,rs)
    need(sha(a.candidate)==CAND and sha(a.archive)==formal.STABLE['archive'],'candidate or release archive SHA mismatch')
    s.mkdir(mode=0o700);p=s/'private';p.mkdir();e=s/'evidence';e.mkdir()
    for n in ROLES:(p/n).mkdir()
    (p/'stderr').mkdir()
    freeze(a.candidate,p/'candidate/engine',CAND,0o500);freeze(a.distribution/EXE,p/'rapfi'/EXE,OPP,0o500)
    for n,hsh in ASSETS.items():freeze(a.distribution/n,p/'rapfi'/n,hsh,0o400)
    nonce=secrets.token_hex(32)
    man=dict(contract=fixed(),nonce=nonce,fixtures=formal.fixtures(nonce),resources=rs,host=h,
             created=utc(),purpose=a.purpose,imported_games=0,development_build_eligible=False)
    verify_private(s,man);once(e/'manifest.json',man);return sha(e/'manifest.json')
def checked(e,sid):
    need(re.fullmatch('[0-9a-f]{64}',sid) and sha(e/'manifest.json')==sid,'scope digest mismatch')
    m=obj(e/'manifest.json');r=m['resources'];need(m['contract']==fixed() and m['purpose'] in ('preflight-only','competitive') and m['imported_games']==0 and
        m['fixtures']==formal.fixtures(m['nonce']) and r==resources(r['cpus'],r['per_engine_address_space_bytes'],r['rapfi_max_memory_bytes']),
        'changed binaries/method/options/schedule');return m
def options(m,side):
    r=m['resources'];return formal.info_commands(len(r['cpus']),r['rapfi_max_memory_bytes'])['opponent' if side=='rapfi' else 'candidate']
def query(m):
    n=len(m['resources']['cpus']);return f'SEARCH_PROFILE v1 deep_search=1 ceiling=16 thread_num={n} team_limit={min(n,3)}'
def prune(x):
    # No raw file paths can reach public evidence; noisy diagnostics are represented by a digest.
    if x in (MIX,NEURAL,CLEAR) or x.startswith('MESSAGE Transposition table full:'):return x
    return 'nonessential-diagnostic-sha256:'+hashlib.sha256(x.encode()).hexdigest()
def startproc(path,side,m,raw):
    import resource
    parent=os.getpid();r=m['resources'];cp=set(r['cpus']);lim=r['per_engine_address_space_bytes']
    def limits():
        if ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0)!=0 or os.getppid()!=parent:os._exit(125)
        os.sched_setaffinity(0,cp);resource.setrlimit(resource.RLIMIT_AS,(lim,lim))
    proc=subprocess.Popen([str(path.resolve())],cwd=path.parent,env={'LANG':'C','LC_ALL':'C','PATH':os.defpath},stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,stderr=raw,bufsize=0,start_new_session=True,preexec_fn=limits)
    sel=selectors.DefaultSelector();sel.register(proc.stdout,selectors.EVENT_READ)
    return SimpleNamespace(p=proc,sel=sel,buf=bytearray())
def check_os(br,m,role):
    import resource
    pid=br.p.pid;r=m['resources'];tasks=list(Path('/proc',str(pid),'task').iterdir())
    a=sorted(os.sched_getaffinity(pid));tt=resource.prlimit(pid,resource.RLIMIT_AS)
    need(a==r['cpus'] and all(sorted(os.sched_getaffinity(int(t.name)))==a for t in tasks) and tt==(r['per_engine_address_space_bytes'],)*2,'OS limits mismatch')
    exp=1+len(a) if role=='rapfi' else 1
    need(len(tasks)==exp,'idle worker footprint differs from pinned implementation')
    return dict(cpus=a,os_as=list(tt),idle_linux_tasks=len(tasks))
class Actor(Wire):
    def __init__(self,side,br,emit):
        self.side=side;self.emit=emit;self.diag=[]
        def info(z):
            if z['kind']=='info':self.diag.append(prune(z['text']))
        super().__init__(br,info)
    def ready(self,end):
        if self.side=='rapfi':
            super().ready(end);need(self.identity==BP,'stable Rapfi ABOUT mismatch')
        else:
            self.send('ABOUT',end);need(self.get(end)==AP,'candidate ABOUT mismatch')
    def request(self,cmd,end,reply=None):
        self.send(cmd,end);ans=self.get(end)
        safe=ans if ans in ('OK','UNKNOWN','6,7','11,7') or (ans and re.fullmatch(r'SEARCH_PROFILE v1 deep_search=[01] ceiling=\d+ thread_num=\d+ team_limit=\d+',ans)) else (prune(ans) if ans else None)
        self.emit(dict(t='setup_reply',side=self.side,cmd=cmd,reply=safe))
        need(ans is not None and (reply is None or ans==reply),'missing/wrong setup response to '+cmd.split('\n')[0]);return ans
    def setup(self,m):
        end=now()+SETUP*NS
        self.request('START 15',end,'OK');self.ready(end)
        for cmd in options(m,self.side):self.send(cmd,end)
        self.emit(dict(t='sent_options',side=self.side,commands=options(m,self.side)))
        self.ready(end)
        pre=self.request('YXSEARCHPROFILE',end,query(m)) if self.side=='candidate' else None
        mv=self.request(WARM,end);need(mv in ('6,7','11,7'),'neutral warmup failure');self.ready(end)
        if self.side=='rapfi':self.send('YXHASHCLEAR',end);self.ready(end)
        self.request('RESTART',end,'OK');self.ready(end)
        post=self.request('YXSEARCHPROFILE',end,query(m)) if pre else None
        if self.side=='rapfi':need(all(x in self.diag for x in (MIX,NEURAL,CLEAR)),'missing positive Standard NNUE, evaluator or hash-clear evidence')
        self.emit(dict(t='setup_ok',side=self.side,options=options(m,self.side),identity=self.identity if self.side=='rapfi' else AP,
            pre_profile=pre,post_profile=post,diagnostics=self.diag[:],warm_reply=mv,checked_os=check_os(self.b,m,self.side)))
    def turn(self,command,ply):
        # Pre-fence has its own bounded idle interval; never issue a second decision.
        self.ready(now()+SETUP*NS)
        self.emit(dict(t='intent',ply=ply,side=self.side,cmd=command,nominal_ms=TURN,hard_ms=TURN))
        lo=now();end=lo+TURN*NS;r=None
        try:
            self.send(command,end);r=self.get(end);at=now()
            need(r is not None and re.fullmatch(r'(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])',r),'missing, stale or invalid move')
            self.ready(end);hi=now();need(lo<at<=hi<=end,'hard 20s exceeded')
        except (WireError,ValueError,OSError):
            self.emit(dict(t='turn_failure',side=self.side,ply=ply,lo=lo,hi=now(),unadmitted_reply=(r if r and re.fullmatch(r'[0-9]{1,3},[0-9]{1,3}',r) else prune(r) if r else None)))
            raise
        self.emit(dict(t='response',ply=ply,side=self.side,reply=r,lo=lo,at=at,hi=hi))
        return list(map(int,r.split(','))),hi-lo
def close(br,actor):
    premature=br.p.poll() is not None
    if not premature:
        try:actor.send('END',now()+1000*NS);br.p.wait(timeout=1)
        except (ValueError,OSError,subprocess.TimeoutExpired):
            try:os.killpg(br.p.pid,signal.SIGKILL)
            except ProcessLookupError:pass
    br.p.wait();br.sel.close()
    # Never block on a rogue grandchild retaining the pipe. Residual data or an open pipe fails closed.
    os.set_blocking(br.p.stdout.fileno(),False)
    try:trailing=os.read(br.p.stdout.fileno(),1)
    except BlockingIOError:trailing=None
    br.p.stdout.close();br.p.stdin.close()
    return br.p.returncode if br.p.returncode else (-1 if premature or trailing!=b'' or br.buf else 0)
def decision_cmd(hist,actor,used):
    if actor in used:return 'TURN '+','.join(map(str,hist[-1]))
    if not hist:return 'BEGIN'
    c=1+len(hist)%2
    return 'BOARD\n'+''.join(f'{x},{y},{1 if 1+i%2==c else 2}\n' for i,(x,y) in enumerate(hist))+'DONE'
def play(s,m,sid,slot,j):
    emit=lambda z:put(j,z);verify_private(s,m);p=s/'private';actors={};ended={};stderr={};failure=None;result=None
    emit(dict(t='start',scope=sid,slot=slot))
    try:
        with contextlib.ExitStack() as cleanup:
            for side in ROLES:
                raw=cleanup.enter_context((p/'stderr'/(Path(j.name).stem+'-'+side)).open('xb',buffering=0));stderr[side]=Path(raw.name)
                br=startproc(p/side/('engine' if side=='candidate' else EXE),side,m,raw);a=Actor(side,br,emit);actors[side]=a
                def finish(side=side,br=br,a=a):ended[side]=close(br,a)
                cleanup.callback(finish);a.setup(m)
            if slot is None:result='preflight'
            else:
                hist=list(map(tuple,slot['opening']));board={xy:1+i%2 for i,xy in enumerate(hist)};used=set()
                while len(hist)<225:
                    c=1+len(hist)%2;side='candidate' if c==slot['color'] else 'rapfi';ply=len(hist)+1
                    cmd=decision_cmd(hist,side,used);xy,ns=actors[side].turn(cmd,ply)
                    t=tuple(xy);need(t not in board,'occupied move');board[t]=c;hist.append(t);used.add(side)
                    terminal=match.wins(board,*xy,'standard');emit(dict(t='admitted',ply=ply,xy=xy,color=c,ns=ns))
                    if terminal:result='win' if side=='candidate' else 'loss';break
                if result is None:result='draw'
            need(all(not a.b.buf for a in actors.values()),'unexpected pending stdout')
        need(set(ended)==set(ROLES) and all(v==0 for v in ended.values()),'unclean engine exit')
        # Official release may send search MESSAGE info; unexpected stderr is a hard stop rather than silently ignored.
        need(all(q.stat().st_size==0 for q in stderr.values()),'nonempty engine stderr')
    except (WireError,ValueError,OSError,subprocess.SubprocessError) as ex:
        failure=str(ex) if isinstance(ex,(WireError,ValueError)) and '/' not in str(ex) else 'process/protocol setup failed'
    emit(dict(t='finish',result=result if failure is None else 'technical_or_unknown',reason=failure,exits=ended,
              stderr_sha={k:sha(q) for k,q in stderr.items()}))
EMPTY=hashlib.sha256(b'').hexdigest()
def exact(b,pt,c):
    # Enumerate windows with distinct boundary checks, not the live ray-length judge.
    x,y=pt
    for u,v in ((0,1),(1,0),(1,1),(1,-1)):
        for j in range(5):
            a=x-j*u;z=y-j*v
            if b.get((a-u,z-v))!=c and b.get((a+5*u,z+5*v))!=c and all(b.get((a+k*u,z+k*v))==c for k in range(5)):return True
    return False
def replay(path,m,sid,slot):
    z=rows(path);need(z[0]==dict(t='start',scope=sid,slot=slot),'wrong fixture header')
    need(z[-1]['t']=='finish' and len([r for r in z if r['t']=='finish'])==1,'missing or extra terminal marker')
    end=z[-1];bad=end['result']=='technical_or_unknown';st=[];idx=1
    for role in ROLES:
        actual=options(m,role)
        expected=[('setup_reply','START 15','OK'),('sent_options',None,actual)]
        if role=='candidate':expected.append(('setup_reply','YXSEARCHPROFILE',query(m)))
        expected += [('setup_reply',WARM,None),('setup_reply','RESTART','OK')]
        if role=='candidate':expected.append(('setup_reply','YXSEARCHPROFILE',query(m)))
        short=False
        for tag,cmd,val in expected:
            if idx>=len(z)-1:
                need(bad,'missing setup log');short=True;break
            r=z[idx];idx+=1
            need((r['t'],r['side'])==(tag,role),'wrong setup chronology')
            if tag=='sent_options':need(r['commands']==val,'altered options log');continue
            need(r['cmd']==cmd,'altered setup command')
            if not (r['reply'] in ('6,7','11,7') if val is None else r['reply']==val):
                need(bad and idx==len(z)-1,'bad setup reply accepted');short=True;break
        if short:break
        if idx>=len(z)-1:
            need(bad,'unsealed setup');break
        r=z[idx];idx+=1
        need(r['t']=='setup_ok' and r['side']==role and r['options']==actual,'wrong actor options')
        rs=m['resources'];need(r['checked_os']==dict(cpus=rs['cpus'],os_as=[rs['per_engine_address_space_bytes']]*2,
            idle_linux_tasks=(1+len(rs['cpus']) if role=='rapfi' else 1)),'unverified idle CPU/memory footprint')
        need(r['identity']==(AP if role=='candidate' else BP) and r['warm_reply'] in ('6,7','11,7'),'wrong identity/warmup')
        if role=='candidate':need(r['pre_profile']==r['post_profile']==query(m),'missing deep readback')
        else:need(r['pre_profile'] is None and r['post_profile'] is None and all(x in r['diagnostics'] for x in (MIX,NEURAL,CLEAR)),'unverified NNUE/TT')
        st.append(role)
    hist=list(map(tuple,slot['opening'])) if slot else [];b={k:1+i%2 for i,k in enumerate(hist)};used=set();term=0;previous=0;peak=0
    while idx<len(z)-1:
        need(slot is not None and tuple(st)==ROLES and not term,'unexpected preflight or post-terminal moves')
        c=1+len(hist)%2;who='candidate' if c==slot['color'] else 'rapfi';ply=len(hist)+1
        r=z[idx];idx+=1;need(r==dict(t='intent',side=who,ply=ply,cmd=decision_cmd(hist,who,used),hard_ms=TURN,nominal_ms=TURN),'wrong/out-of-order decision')
        if idx==len(z)-1:need(bad,'missing response');break
        rr=z[idx];idx+=1
        if rr['t']=='turn_failure':
            need(bad and idx==len(z)-1 and (rr['side'],rr['ply'])==(who,ply) and rr['hi']>=rr['lo'],'invalid failure disposition');break
        need(rr['t']=='response' and rr['side']==who and rr['ply']==ply and previous<=rr['lo']<rr['at']<=rr['hi']
             and 0<rr['hi']-rr['lo']<=TURN*NS,'wrong/late response')
        previous=rr['hi'];ns=rr['hi']-rr['lo'];peak=max(peak,ns)
        need(re.fullmatch(r'(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])',rr['reply']),'malformed response');xy=tuple(map(int,rr['reply'].split(',')))
        if idx==len(z)-1:need(bad,'missing move admission');break
        r=z[idx];idx+=1;need(r==dict(t='admitted',ply=ply,xy=list(xy),color=c,ns=ns) and xy not in b,'unverified move')
        b[xy]=c;hist.append(xy);used.add(who)
        if exact(b,xy,c):term=c
    if bad:need(bool(end['reason']),'missing technical disposition')
    else:
        need(tuple(st)==ROLES and end['reason'] is None and end['exits']=={k:0 for k in ROLES} and end['stderr_sha']=={k:EMPTY for k in ROLES},'incomplete setup/exit')
        value='preflight' if not slot else ('win' if term==slot['color'] else 'loss') if term else 'draw' if len(b)==225 else None
        need(value and end['result']==value,'winner or terminal mismatch')
    return dict(result=end['result'],accepted_plies=len(hist),board_winner=term or None,reason=end['reason'],peak_transaction_ns=peak)
def scope_files(e):
    allow={'manifest.json','preflight-started.json','preflight.jsonl','preflight-receipt.json','started.json','receipt.json'}
    need(all(p.is_file() and not p.is_symlink() and (p.name in allow or re.fullmatch(r'game-(0[1-9]|10)\.jsonl',p.name)) for p in e.iterdir()),'unknown or duplicate evidence artifact')
def read_pre(e,m,sid):
    p=e/'preflight.jsonl';s=e/'preflight-started.json';r=e/'preflight-receipt.json'
    if not s.exists():
        need(not p.exists() and not r.exists(),'unexpected preflight evidence');return 'UNSTARTED'
    need(obj(s)=={'scope':sid},'wrong preflight start')
    if not r.exists():return 'UNSEALED'
    pr=replay(p,m,sid,None);state='VERIFIED' if pr['result']=='preflight' else 'QUARANTINED'
    need(obj(r)==dict(scope=sid,status=state,files={q.name:sha(q) for q in (s,p)}),'preflight receipt changed')
    return state
def audit(e,sid,expected_receipt=None):
    scope_files(e);m=checked(e,sid);pre=read_pre(e,m,sid);start=e/'started.json';rc=e/'receipt.json';gs=sorted(e.glob('game-*.jsonl'))
    if not start.exists():
        need(not rc.exists() and not gs and expected_receipt is None,'GAMES ledger without start')
        return dict(scope=sid,preflight=pre,state='UNSTARTED' if pre not in ('UNSEALED','QUARANTINED') else 'PREFLIGHT_BLOCKED_NO_RESUME',fixture_results=[],result_certified=False)
    need(m['purpose']=='competitive' and pre=='VERIFIED' and obj(start)==dict(scope=sid,preflight_receipt=sha(e/'preflight-receipt.json')),'missing positive preflight')
    admissions=[];reports=[];broken=None
    for i,f in enumerate(gs):
        need(i<10 and formal.disposition(m['fixtures'],admissions)['disposition']=='NEXT' and f.name==f'game-{i+1:02}.jsonl','duplicate, missing or post-stop fixture')
        try:g=replay(f,m,sid,m['fixtures'][i])
        except (ValueError,IndexError,KeyError,TypeError) as ex:
            need(not rc.exists() and i==len(gs)-1,'sealed invalid fixture')
            broken='unsealed or invalid last attempt: '+str(ex);break
        slot=m['fixtures'][i];admissions.append({**slot,'result':g['result']});reports.append(dict(n=i+1,color=slot['color'],**g))
    state=formal.disposition(m['fixtures'],admissions);files=[start]+gs
    if rc.exists():
        need(not broken and state['disposition']!='NEXT' and obj(rc)==dict(scope=sid,preflight_receipt=sha(e/'preflight-receipt.json'),
            disposition=state['disposition'],files={q.name:sha(q) for q in files}),'receipt not bound to outcome')
        if expected_receipt:need(sha(rc)==expected_receipt,'external final receipt mismatch')
        label=state['disposition']
    else:
        need(expected_receipt is None,'missing external final receipt');label='UNSEALED_NO_RESUME'
    return dict(scope=sid,preflight=pre,state=label,counts={k:state[k] for k in ('wins','draws','losses','scored')},fixture_results=reports,
                unstarted=list(range(len(gs)+1,11)),open_attempt=(len(gs) if broken else None),
                may_resume=False,scope_gate_passed=bool(rc.exists() and label=='QUALIFIED'),
                external_final_receipt_checked=bool(expected_receipt),official_hardware_max_certified=False,resource_claim=m['contract']['resource_claim'],note=broken)
def run(s,sid,phase,preseal=None):
    e=s/'evidence';scope_files(e);m=checked(e,sid);verify_private(s,m)
    h=host();need(h==m['host'],'host/CPU environment differs from stage');hostcheck(h,m['resources'])
    if phase=='preflight':
        need(not any(p.name!='manifest.json' for p in e.iterdir()),'not a new preflight scope')
        st=e/'preflight-started.json';p=e/'preflight.jsonl';once(st,dict(scope=sid))
        with p.open('xb') as f:play(s,m,sid,None,f)
        g=replay(p,m,sid,None);state='VERIFIED' if g['result']=='preflight' else 'QUARANTINED'
        rc=e/'preflight-receipt.json';once(rc,dict(scope=sid,status=state,files={q.name:sha(q) for q in (st,p)}))
        need(read_pre(e,m,sid)==state,'unverified preflight receipt')
        return dict(preflight=state,preflight_receipt=sha(rc),games_started=0)
    need(m['purpose']=='competitive','preflight-only scope permanently excludes competitive fixtures')
    need(phase=='games' and preseal and re.fullmatch('[0-9a-f]{64}',preseal) and read_pre(e,m,sid)=='VERIFIED'
          and sha(e/'preflight-receipt.json')==preseal,'fresh external preflight receipt required')
    need(not list(e.glob('game-*.jsonl')) and not (e/'receipt.json').exists(),'games already attempted')
    st=e/'started.json';once(st,dict(scope=sid,preflight_receipt=preseal));admissions=[];files=[st]
    for slot in m['fixtures']:
        p=e/f"game-{slot['n']:02}.jsonl";files.append(p)
        with p.open('xb') as f:play(s,m,sid,slot,f)
        g=replay(p,m,sid,slot);admissions.append({**slot,'result':g['result']});state=formal.disposition(m['fixtures'],admissions)
        if state['disposition']!='NEXT':break
    rc=e/'receipt.json';once(rc,dict(scope=sid,preflight_receipt=preseal,disposition=state['disposition'],files={q.name:sha(q) for q in files}))
    return dict(final_receipt=sha(rc),**audit(e,sid,sha(rc)))
def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__);sp=ap.add_subparsers(dest='action',required=True);sp.add_parser('plan')
    q=sp.add_parser('stage')
    for n in ('state','candidate','distribution','archive'):q.add_argument('--'+n,type=Path,required=True)
    q.add_argument('--purpose',choices=('preflight-only','competitive'),default='preflight-only')
    q.add_argument('--cpus',required=True,help='explicit comma-separated integers, sorted');q.add_argument('--address-space',type=int,required=True)
    q.add_argument('--tt-bytes',type=int,required=True)
    q=sp.add_parser('run');q.add_argument('--state',type=Path,required=True);q.add_argument('--scope',required=True)
    q.add_argument('--phase',choices=('preflight','games'),required=True);q.add_argument('--preflight-receipt')
    q=sp.add_parser('audit');q.add_argument('--evidence',type=Path,required=True);q.add_argument('--scope',required=True);q.add_argument('--receipt')
    a=ap.parse_args(argv)
    try:
        if a.action=='plan':out=dict(contract=fixed(),stage_runs_engines=False,run_explicit_only=True,development_supported=False)
        elif a.action=='stage':
            a.cpus=list(map(int,a.cpus.split(',')));out={'scope':stage(a),'games_started':0}
        elif a.action=='run':out=run(a.state,a.scope,a.phase,a.preflight_receipt)
        else:out=audit(a.evidence,a.scope,a.receipt)
        print(json.dumps(out,indent=2))
        return 2 if out.get('preflight')=='QUARANTINED' or out.get('state') in ('QUARANTINED','UNSEALED_NO_RESUME','PREFLIGHT_BLOCKED_NO_RESUME') else 0
    except (OSError,ValueError,RuntimeError,IndexError,KeyError,TypeError) as ex:
        print('UNVERIFIED:',ex.strerror if isinstance(ex,OSError) else str(ex),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
