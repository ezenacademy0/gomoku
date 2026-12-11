#!/usr/bin/env python3
"""Durable recovery for a pinned POSIX/standard-Gomoku ten-game series.

An immutable import + fresh per-attempt records; never resume an abandoned
game at a saved ply. Never schedules itself. Linux live worker; inspect/import
do not start an engine. Use an independently recorded scope ID when resuming.
"""
import argparse, collections, contextlib, ctypes, datetime, fcntl, hashlib, importlib.util
import json, os, platform, re, shutil, signal, subprocess, sys, tempfile, time, uuid
from pathlib import Path
from types import SimpleNamespace

class Invalid(ValueError): pass
def check(x,reason):
    if not x: raise Invalid(reason)
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def digest(data): return hashlib.sha256(data).hexdigest()
def encoded(x): return (json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()
def h(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def syncdir(path):
    fd=os.open(path,os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)
def once(path,data):
    """Atomic create, not replace. Identical earlier publication is idempotent."""
    if path.exists():
        check(path.read_bytes()==data,"immutable record mismatch: "+path.name); return
    fd,name=tempfile.mkstemp(dir=path.parent,prefix=".tmp-")
    try:
        with os.fdopen(fd,"wb") as f: f.write(data);f.flush();os.fsync(f.fileno())
        os.link(name,path);syncdir(path.parent)
    finally: os.unlink(name)
def save(path,x): once(path,encoded(x))
def load(path): return json.loads(path.read_bytes())
def lines(path):
    data=path.read_bytes()
    check(not data or data.endswith(b"\n"),"torn tail; preserve for review: "+path.name)
    return [json.loads(l) for l in data.splitlines()]
def module(path):
    sys.dont_write_bytecode=True
    spec=importlib.util.spec_from_file_location("durable_match_core",path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def host_cpu():
    fields={}
    with open("/proc/cpuinfo",encoding="utf8") as f:
        for line in f:
            if not line.strip():break
            key,_,v=line.partition(":");key=key.strip()
            if key in ("vendor_id","cpu family","model","model name","stepping","microcode"):fields[key]=v.strip()
    return fields


def verified_core(state,sid):
    check(len(sid)==64 and h(state/"scope.json")==sid,"scope ID mismatch")
    s=load(state/"scope.json")
    for rel,sha in s["files"].items():
        p=state/rel
        check(p.resolve().is_relative_to(state.resolve()) and p.is_file() and h(p)==sha,"pinned file mismatch: "+rel)
    m=module(state/"assets/harness.py")
    check(encoded(m.OPENINGS)==encoded(s["openings"]),"opening schedule mismatch")
    return s,m
def file_copy(src,dst): 
    check(src.is_file() and not src.is_symlink(),"expected plain file: "+src.name)
    once(dst,src.read_bytes())
def fresh(a):
    """Create a separate identity. Never reuse or overwrite an imported ledger."""
    check(a.state!=a.prior_state.resolve(),"new series must use a new state directory")
    prior,_=verified_core(a.prior_state.resolve(),a.prior_scope)
    check(h(a.candidate)==a.candidate_sha and h(a.opponent)==a.opponent_sha,"binary differs from declared SHA")
    check(a.candidate_sha!=prior["manifest"]["candidate_sha256"],"fresh candidate must differ from baseline")
    check(a.opponent_sha==prior["manifest"]["opponent_sha256"],"opponent binary differs from prior series")
    # Require the same configuration + weights (not necessarily same clocks or thread count).
    extras={x.rsplit("=",1)[0]:x.rsplit("=",1)[1] for x in a.asset}
    pins={k[6:]:v for k,v in prior["files"].items() if k.startswith("rapfi/") and k[6:]!=prior["opponent_name"]}
    check(extras==pins,"opponent asset set differs from previous scope")
    check(a.threads>0 and a.threads<=len(os.sched_getaffinity(0)) and a.start_ms>0,"invalid CPU/setup limits")
    check(1<=a.games<=10 and 1<=a.turn_ms<=20_000,"invalid board count/turn clock")
    a.kind=("acceptance" if a.games==10 and a.turn_ms==20_000 else "diagnostic")
    m=dict(type="manifest",schema=1,created_utc=now(),rule=a.rule,size=15,games=a.games,turn_ms=a.turn_ms,start_ms=a.start_ms,
           platform=platform.platform(),cpu_count=os.cpu_count(),cpu_affinity=sorted(os.sched_getaffinity(0)),
           candidate_sha256=a.candidate_sha,opponent_sha256=a.opponent_sha,
           candidate_argv=[str(a.candidate)],opponent_argv=[str(a.opponent)],candidate_info=[],
           opponent_info=["strength 100",f"thread_num {a.threads}","pondering 0"],
           candidate_hashclear=False,opponent_hashclear=True,unscored_symmetric_warmup=True)
    with tempfile.TemporaryDirectory() as tmp:
        a.legacy=Path(tmp);s=a.legacy/"standard.jsonl";s.write_bytes(encoded(m));a.source_sha=h(s)
        return stage(a)


def smoke(a):
    """New binary, same archived Rapfi/harness; never starts a match by itself."""
    prior=a.prior_state.resolve(); scope,_=verified_core(prior,a.prior_scope)
    a.opponent=prior/"rapfi"/scope["opponent_name"];a.opponent_sha=scope["manifest"]["opponent_sha256"]
    a.runner=prior/"assets/harness.py";a.runner_sha=scope["files"]["assets/harness.py"]
    a.asset=[k[6:]+"="+v for k,v in scope["files"].items() if k.startswith("rapfi/") and k[6:]!=scope["opponent_name"]]
    a.rule="freestyle";a.games=2;a.turn_ms=500;a.threads=1;a.start_ms=15000;a.cmd="init"
    return fresh(a)


def stage(a):
    s=a.state
    s.mkdir(mode=0o700,parents=False,exist_ok=False) # an existing run is never touched
    for d in ("assets","rapfi","legacy","games","attempts"):
        (s/d).mkdir()
    (s/"writer.lock").touch(exist_ok=False)
    source=a.legacy/"standard.jsonl"; runner=a.runner
    check(h(source)==a.source_sha and h(runner)==a.runner_sha,"legacy series or harness hash mismatch")
    file_copy(source,s/"legacy/standard.jsonl");file_copy(runner,s/"assets/harness.py")
    check(h(s/"legacy/standard.jsonl")==a.source_sha and h(s/"assets/harness.py")==a.runner_sha,"source changed during import")
    rows=lines(s/"legacy/standard.jsonl"); mfest,*gs=rows
    check(mfest.get("schema")==1 and mfest.get("size")==15,"unsupported legacy format")
    if a.cmd=="import":
        check(mfest.get("rule")=="standard" and mfest.get("games")==10 and mfest.get("turn_ms")==20000,"not the specified standard series")
    check(len(gs)<=10 and not mfest["candidate_argv"][1:] and not mfest["opponent_argv"][1:],"unsupported argv or game count")
    check(mfest.get("unscored_symmetric_warmup") and not mfest.get("candidate_hashclear")
          and mfest.get("opponent_hashclear") and not mfest.get("candidate_info") 
          and mfest.get("opponent_info")==["strength 100",f"thread_num {a.threads if a.cmd=='init' else 9}","pondering 0"],"different clock/strength setup")
    name=Path(mfest["opponent_argv"][0]).name
    check(name==a.opponent.name,"opponent filename must match manifest")
    file_copy(a.candidate,s/"assets/candidate");file_copy(a.opponent,s/"rapfi"/name)
    check(h(s/"assets/candidate")==mfest["candidate_sha256"] and h(s/"rapfi"/name)==mfest["opponent_sha256"],"engine fingerprint mismatch")
    (s/"assets/candidate").chmod(0o700);(s/"rapfi"/name).chmod(0o700)
    for val in a.asset:
        rel,expect=val.rsplit("=",1)
        check(Path(rel).name==rel and rel!=name and len(expect)==64,"invalid extra asset")
        file_copy(a.opponent.parent/rel,s/"rapfi"/rel)
        check(h(s/"rapfi"/rel)==expect,"config/weight mismatch: "+rel)
    check({"config.toml","mix9svqstandard_bs15.bin.lz4","model210901.bin"} <= {x.name for x in (s/"rapfi").iterdir()},"missing required configuration/weights")
    m=module(s/"assets/harness.py")
    interrupted=[]
    for i in range(10):
        journal=source.with_name(source.name+f".game{i+1:02}.jsonl")
        if not journal.exists():
            check(i>=len(gs),"missing completed-game journal");continue
        check(i<=len(gs),"orphan journal without preceding official result")
        target=s/"legacy"/journal.name;file_copy(journal,target); entries=lines(target)
        check(entries and entries[0]=={"game_id":i+1,"opening":list(map(list,m.OPENINGS[i//2])),"candidate_color":1+i%2},"wrong fixture in journal")
        completed=i<len(gs)
        if completed:
            g=gs[i]; check(m.validate_game(g,mfest,i) in ("win","loss","draw"),"legacy record incomplete")
            check(entries[-1].get("status")==g["status"] and entries[-1].get("winner")==g["winner"],"terminal mismatch")
        else:
            check(not any(e.get("status") for e in entries[1:]),"journal has terminal status without a matching result; review before retry")
            g={"type":"game","id":i+1,"pair":i//2+1,"candidate_color":1+i%2,"opening":entries[0]["opening"],"status":"incomplete","winner":0,"moves":[]}
        moves=[]
        for j,e in enumerate(entries[1:-1] if completed else entries[1:]):
            ply=len(entries[0]["opening"])+j+1
            check(e["ply"]==ply and e["color"]==1+(ply-1)%2,"out-of-sequence journal")
            moves.append([*e["xy"],e["ns"]])
        if completed:
            check(moves==g["moves"],"journal/aggregate move mismatch")
            save(s/"games"/f"{i+1:02}.json",g)
        else:
            g["moves"]=moves; m.validate_game(g,mfest,i)
            interrupted.append({"fixture":i+1,"last_ply":len(g["opening"])+len(moves),"reason":"interrupted_nonterminal","journal":journal.name,"scored":False})
    files={str(p.relative_to(s)):h(p) for d in ["legacy","assets","rapfi"] for p in sorted((s/d).iterdir())}
    scope=dict(schema=1,manifest=mfest,openings=m.OPENINGS,files=files,opponent_name=name,
               source_games=len(gs),void_legacy=interrupted,clock="original per-move hard wall; abandon and replay incomplete fixture from its opening")
    scope.update(recovery_protocol=2,controller_sha256=h(Path(__file__)),host_cpu=host_cpu())
    if a.cmd=="init": scope.update(kind=a.kind,prior_scope=a.prior_scope)
    save(s/"scope.json",scope);syncdir(s); print(h(s/"scope.json"));return 0

def ledger(s,scope,m):
    originals=lines(s/"legacy/standard.jsonl")[1:]
    gs=[]; cs=collections.Counter()
    paths=sorted((s/"games").iterdir())
    for p in paths:
        if p.name.startswith(".tmp-"): continue
        i=len(gs);check(i<scope["manifest"]["games"] and p.name==f"{i+1:02}.json","ledger gap or duplicate")
        g=load(p)
        if i<len(originals): check(g==originals[i],"committed legacy result changed")
        else:
            sources=list((s/"attempts").glob(f"g{i+1:02}-*/record.json"))
            check(any(g==load(raw) and raw.with_name("exit.json").is_file() and
                      load(raw.with_name("exit.json"))["code"]==0 for raw in sources),"result without clean attempt")
        score=m.validate_game(g,scope["manifest"],i);check(score!="incomplete","incomplete game cannot enter ledger")
        gs.append(g);cs[score]+=1
    check(len(gs)>=len(originals),"missing original record")
    return len(gs),cs

@contextlib.contextmanager
def lock(s):
    with open(s/"writer.lock","rb") as f:
        try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise Invalid("another controller/child holds scope lock")
        yield f.fileno()

def die_with_parent(pid):
    libc=ctypes.CDLL(None,use_errno=True)
    if libc.prctl(1,signal.SIGKILL,0,0,0)!=0 or os.getppid()!=pid: os._exit(125)

def launch_fixture(state,sid,i,att,fd):
    # Heartbeat/exit files are attempt-specific; the scope lock is inherited.
    env=os.environ.copy()
    with open(att/"worker.stdout","xb") as o,open(att/"worker.stderr","xb") as e,open(att/"heartbeat.jsonl","xb",buffering=0) as beat:
        pid=os.getpid()
        p=subprocess.Popen([sys.executable,"-B",str(Path(__file__).resolve()),"_child",str(state),sid,str(i),str(att),str(fd)],
               stdout=o,stderr=e,env=env,pass_fds=(fd,),start_new_session=True,preexec_fn=lambda:die_with_parent(pid))
        try:
            while True:
                beat.write(encoded({"utc":now(),"controller_pid":pid,"worker_pid":p.pid,
                  "journal_bytes":(att/"moves.jsonl").stat().st_size if (att/"moves.jsonl").is_file() else 0}))
                os.fsync(beat.fileno())
                try: code=p.wait(timeout=2); break
                except subprocess.TimeoutExpired: continue
        finally:
            if p.poll() is None:
                p.terminate()
                try: p.wait(timeout=3)
                except subprocess.TimeoutExpired: p.kill();p.wait()
            save(att/"exit.json",{"code":p.returncode,"utc":now()})
    return code

def child(s,sid,i,att,fd):
    # Never run an unparented internal invocation or accept arbitrary paths.
    check(att.parent==s/"attempts" and att.name.startswith(f"g{i+1:02}-"),"bad attempt")
    st=os.fstat(fd); other=(s/"writer.lock").stat()
    check((st.st_dev,st.st_ino)==(other.st_dev,other.st_ino),"no writer lock fd")
    fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    scope,m=verified_core(s,sid)
    check(not identity_blocks(scope),"controller identity mismatch; old scope is read-only")
    check(ledger(s,scope,m)[0]==i,"wrong next fixture")
    conf=scope["manifest"]
    argv1=[str(s/"assets/candidate")];argv2=[str(s/"rapfi"/scope["opponent_name"])]
    a=SimpleNamespace(rule=conf["rule"],turn_ms=conf["turn_ms"],start_ms=conf["start_ms"],
         candidate_cwd=str(s/"assets"),opponent_cwd=str(s/"rapfi"),candidate_info=conf["candidate_info"],
         opponent_info=conf["opponent_info"],candidate_hashclear=conf["candidate_hashclear"],opponent_hashclear=conf["opponent_hashclear"])
    with contextlib.ExitStack() as stack:
        # Preserve the pinned rules/clock. Trace each engine's incoming/outgoing
        # bytes and actual process status; no shell, no trust in engine win claims.
        outputs={}; pids={}
        def pop(argv,**kwargs):
            side="candidate" if argv==argv1 else "opponent"; pid=os.getpid()
            kwargs.update(stderr=stack.enter_context(open(att/(side+".stderr"),"xb",buffering=0)),preexec_fn=lambda:die_with_parent(pid))
            proc=subprocess.Popen(argv,**kwargs);pids[proc.pid]=(proc,side)
            outputs[proc.stdout.fileno()]=stack.enter_context(open(att/(side+".stdout"),"xb",buffering=0))
            return proc
        class Proxy:
            def __init__(self,old,**overrides): self.old=old;self.__dict__.update(overrides)
            def __getattr__(self,n): return getattr(self.old,n)
        original_brain=m.Brain
        class TracedBrain(original_brain):
            def __init__(self,argv,cwd):
                side="candidate" if argv==argv1 else "opponent"
                self.input_log=stack.enter_context(open(att/(side+".stdin"),"xb",buffering=0))
                super().__init__(argv,cwd)
            def send(self,text):
                self.input_log.write((text+"\n").encode("ascii"))
                super().send(text)
        m.Brain=TracedBrain
        def read(fd,n):
            b=os.read(fd,n)
            if fd in outputs:outputs[fd].write(b)
            return b
        m.subprocess=Proxy(subprocess,Popen=pop);m.os=Proxy(os,read=read)
        with open(att/"moves.jsonl","x",encoding="utf8") as journal:
            orig=m.jsonline
            def durable(f,obj):orig(f,obj);os.fsync(f.fileno())
            m.jsonline=durable;durable(journal,{"fixture":i+1,"opening":scope["openings"][i//2],"candidate_color":1+i%2})
            g=m.play(a,i,argv1,argv2,journal)
            marker={"status":g["status"],"winner":g["winner"]}
            if "error" in g:marker["error"]=g["error"]
            durable(journal,marker)
        save(att/"engine-exits.json",{side:p.poll() for p,side in pids.values()})
        save(att/"record.json",g)
        return 0 if m.validate_game(load(att/"record.json"),conf,i)!="incomplete" else 2

def identity_blocks(scope):
    blocks=[]
    if scope.get("recovery_protocol")!=2 or scope.get("controller_sha256")!=h(Path(__file__)):
        blocks.append("controller identity mismatch or unpinned legacy scope: read-only")
    if platform.system()!="Linux" or scope["manifest"]["cpu_affinity"]!=sorted(os.sched_getaffinity(0)) or scope["manifest"]["platform"]!=platform.platform():
        blocks.append("platform or CPU affinity differs")
    if scope.get("host_cpu")!=host_cpu(): blocks.append("CPU fingerprint differs or is unpinned")
    return blocks

def verified_prefix(entries,scope,m,i,done=None):
    opening=scope["openings"][i//2]; color=1+i%2
    check(entries and entries[0]=={"fixture":i+1,"opening":opening,"candidate_color":color},"missing or wrong attempt header")
    moves=[]
    for e in entries[1:]:
        ply=len(opening)+len(moves)+1
        check(e.get("ply")==ply and e.get("color")==1+(ply-1)%2,"bad interrupted journal")
        moves.append([*e["xy"],e["ns"]])
    g=dict(type="game",id=i+1,pair=i//2+1,candidate_color=color,opening=opening,
           status="incomplete",winner=0,moves=moves)
    if done:
        check(done["moves"]==moves,"terminal record and journal moves differ")
        g=done
    m.validate_game(g,scope["manifest"],i) # rejects terminal moves in an alleged nonterminal prefix
    return moves

def corroborate_interruption(att,scope,i,moves):
    # File existence alone or a legacy VOID is not evidence of a host loss.
    # Read only while holding the series lock. Ambiguous setup/extra replies
    # never get retried automatically; a true loss early in setup may need review.
    req=load(att/"request.json")
    check(req.get("scope")==h(att.parent.parent/"scope.json") and req.get("fixture")==i+1
          and req.get("color")==1+i%2 and req.get("pair")==i//2+1
          and req.get("opening")==scope["openings"][i//2],"interruption request differs from scope")
    beat=lines(att/"heartbeat.jsonl")
    check(beat and all(type(e.get("controller_pid")) is int and type(e.get("worker_pid")) is int for e in beat),"no verified process heartbeat")
    for role in ("candidate","opponent"):
        cmds=(att/(role+".stdin")).read_bytes().splitlines()
        check(b"RESTART" in cmds and b"END" not in cmds,"interruption during setup or after normal shutdown")
        data=(att/(role+".stdout")).read_bytes()
        check(data.endswith(b"\n"),"torn engine response")
        replies=[]
        for ln in data.decode("utf-8","strict").splitlines():
            t=ln.strip()
            if not t:continue
            if t.split(None,1)[0].upper() in ("MESSAGE","DEBUG","SUGGEST"):
                check(not any(w in t.lower() for w in ("failed","fallback","cannot load","unable to load")),"engine reported configuration failure")
            else:replies.append(t)
        check(len(replies)>=3 and replies[0].upper()=="OK" and replies[1] in ("11,7","6,7") and replies[2].upper()=="OK","unverified setup responses")
        c=1+i%2 if role=="candidate" else 2-i%2
        got=[]
        for reply in replies[3:]:
            check(re.fullmatch(r"(\d{1,3}),(\d{1,3})",reply),"unresolved engine protocol response")
            got.append(list(map(int,reply.split(","))))
        expected=[q[:2] for n,q in enumerate(moves) if 1+(len(scope["openings"][i//2])+n)%2==c]
        check(got==expected,"raw moves differ from acknowledged journal: manual review")

def inspect_attempt(att,scope,m,i):
    """Return 'complete' or verified 'interrupted'; all other cases raise. Never writes."""
    raw=att/"record.json"; x=att/"exit.json"; jp=att/"moves.jsonl"; void=(att/"VOID.json").exists()
    g=load(raw) if raw.is_file() else None
    ex=load(x)["code"] if x.is_file() else None
    # A generated partial record/marker is conclusive evidence the play routine
    # returned, even if its exit/other evidence was lost. Never convert to a replay.
    if g is not None:
        check(g.get("status") in ("won","draw") and "error" not in g,
              "concluded "+str(g.get("status","invalid"))+" attempt: "+str(g.get("error","no accepted adjudication")))
    if x.exists():check(type(ex) is int and ex==0,"worker exited with code "+str(ex)+"; no automatic retry")
    entries=lines(jp) if jp.exists() else []
    if g is not None:
        check(not void and ex==0,"terminal attempt lacks clean exit or already void: manual reconciliation")
        check(entries and entries[-1].get("status")==g["status"] and entries[-1].get("winner")==g["winner"],"terminal journal missing or inconsistent")
        verified_prefix(entries[:-1],scope,m,i,g)
        return "complete",g
    for e in entries[1:]:
        if "status" in e or "error" in e:
            raise Invalid(str(e.get("status","protocol"))+" journal marker without full accepted result: "+str(e.get("error","manual reconciliation")))
    check(not x.exists() and not (att/"engine-exits.json").exists(),"exit recorded without clean result: manual reconciliation")
    moves=verified_prefix(entries,scope,m,i)
    corroborate_interruption(att,scope,i,moves)
    return "interrupted",None

def survey(s,scope,m,n):
    """Inspect every attempt including old VOID and earlier scored fixtures."""
    complete={}; interrupted=[]; problems=[]; limit=scope["manifest"]["games"]
    for att in sorted((s/"attempts").iterdir()):
        try:
            mt=re.fullmatch(r"g([0-9]{2})-.+",att.name)
            check(mt and att.is_dir() and not att.is_symlink(),"unexpected attempt path")
            i=int(mt[1])-1
            check(0<=i<limit and i<=n,"fixture ahead of ledger")
            how,g=inspect_attempt(att,scope,m,i)
            if how=="interrupted":
                if i==n:interrupted.append(att)
                else:check((att/"VOID.json").exists(),"unreconciled interruption on scored fixture")
            else:
                check(i not in complete,"multiple completed attempts; manual reconciliation")
                complete[i]=g
                if i<n:check(load(s/"games"/f"{i+1:02}.json")==g,"scored record disagrees with attempt")
        except (OSError,ValueError,IndexError,KeyError,TypeError,AttributeError) as e:
            problems.append(att.name+": "+str(e))
    return complete.get(n),interrupted,problems

def status_row(s,scope,m,sid,n,c,kind,busy=False):
    limit=scope["manifest"]["games"];cursor=n+1 if n<limit else None
    blocks=identity_blocks(scope)
    if busy: disposition="BUSY"; reason=["another controller/child holds scope lock"]
    else:
        _,_,reason=survey(s,scope,m,n)
        if reason: disposition="QUARANTINED"
        elif cursor is None:disposition="COMPLETE";reason=["all fixtures scored"]
        elif blocks:disposition="IDENTITY_READ_ONLY";reason=blocks[:]
        elif kind!="diagnostic" and c["win"]+limit-n<9:
            disposition="TARGET_IMPOSSIBLE";reason=["9/10 already impossible; archival completion requires explicit authorization"]
        else:disposition="READY";reason=[]
    may=disposition=="READY"
    return {"scope":sid,"finished":n,"counts":dict(c),"profile":kind,"games":limit,
            "next_fixture":cursor,"ledger_cursor":cursor,"may_resume":may,
            "next_permitted_fixture":cursor if may else None,"disposition":disposition,
            "reasons":reason,"identity_blocks":blocks,
            "max_possible_wins":c["win"]+limit-n,"legacy_void":scope["void_legacy"]}

def inspect_or_resume(a):
    s=a.state;scope,m=verified_core(s,a.scope);kind=scope.get("kind","acceptance");limit=scope["manifest"]["games"]
    if a.cmd=="status":
        try:
            with lock(s):
                n,c=ledger(s,scope,m); report=status_row(s,scope,m,a.scope,n,c,kind)
        except Invalid as e:
            if str(e)!="another controller/child holds scope lock":raise
            n,c=ledger(s,scope,m);report=status_row(s,scope,m,a.scope,n,c,kind,busy=True)
        print(json.dumps(report,indent=2));return 0
    blocks=identity_blocks(scope)
    check(not blocks,"; ".join(blocks))
    with lock(s) as fd:
        started=0
        while True:
            n,c=ledger(s,scope,m)
            result,interrupted,problems=survey(s,scope,m,n)
            check(not problems,"QUARANTINED: "+"; ".join(problems))
            if n==limit:return 0
            if result:
                save(s/"games"/f"{n+1:02}.json",result)
                print("Committed fixture",n+1,flush=True);continue
            check(kind=="diagnostic" or c["win"]+limit-n>=9 or a.finish_failed_series,"9/10 already impossible: refusing unnecessary matches")
            if started>=a.max_games:return 0
            for att in interrupted:
                if not (att/"VOID.json").exists():
                    save(att/"VOID.json",{"scored":False,"reason":"verified nonterminal process interruption; restart whole fixture"})
            att=s/"attempts"/f"g{n+1:02}-{uuid.uuid4().hex}";att.mkdir()
            save(att/"request.json",{"scope":a.scope,"controller_sha256":h(Path(__file__)),"host_cpu":host_cpu(),"fixture":n+1,"pair":n//2+1,"color":1+n%2,"opening":scope["openings"][n//2],"started":now()})
            code=launch_fixture(s,a.scope,n,att,fd);started+=1
            if code:
                # No VOID marker and no ledger mutation on a nonscoring exit.
                _,_,problems=survey(s,scope,m,n)
                raise Invalid("QUARANTINED: "+("; ".join(problems) or "nonzero worker exit; manual reconciliation"))

def main():
    if len(sys.argv)>1 and sys.argv[1]=="_child":
        return child(Path(sys.argv[2]),sys.argv[3],int(sys.argv[4]),Path(sys.argv[5]),int(sys.argv[6]))
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    q=sub.add_parser("import");q.add_argument("--state",type=Path,required=True);q.add_argument("--legacy",type=Path,required=True)
    for arg in ("candidate","opponent","runner"):q.add_argument("--"+arg,type=Path,required=True)
    for arg in ("source-sha","runner-sha"):q.add_argument("--"+arg,required=True)
    q.add_argument("--asset",action="append",default=[],metavar="BASENAME=SHA256")
    q=sub.add_parser("init",help="new candidate identity; independent series, no game launched")
    for arg in ("state","prior-state","candidate","opponent","runner"):
        q.add_argument("--"+arg,type=Path,required=True)
    for arg in ("prior-scope","candidate-sha","opponent-sha","runner-sha"):
        q.add_argument("--"+arg,required=True)
    q.add_argument("--rule",choices=["standard","freestyle"],required=True)
    for arg in ("games","turn-ms","threads"):
        q.add_argument("--"+arg,type=int,required=True)
    q.add_argument("--start-ms",type=int,default=15000)
    q.add_argument("--asset",action="append",default=[],metavar="BASENAME=SHA256")
    q=sub.add_parser("new-smoke",help="stage a new two-game paired 500ms freestyle diagnostic; do not start it")
    for arg in ("state","prior-state","candidate"):
        q.add_argument("--"+arg,type=Path,required=True)
    for arg in ("prior-scope","candidate-sha"):
        q.add_argument("--"+arg,required=True)
    for cmd in ("status","resume"):
        q=sub.add_parser(cmd);q.add_argument("--state",type=Path,required=True);q.add_argument("--scope",required=True)
        if cmd=="resume":
            q.add_argument("--max-games",type=int,choices=range(1,11),default=1)
            q.add_argument("--finish-failed-series",action="store_true",help="explicitly authorize completing an already lost sample")
    a=p.parse_args();a.state=a.state.resolve()
    try: return stage(a) if a.cmd=="import" else fresh(a) if a.cmd=="init" else smoke(a) if a.cmd=="new-smoke" else inspect_or_resume(a)
    except (OSError,ValueError,IndexError,KeyError,TypeError) as err:
        print("refused:",err,file=sys.stderr);return 2

if __name__=="__main__":sys.exit(main())
