#!/usr/bin/env python3
"""One separately preflighted, paired 200ms static-policy vs pure host screen. Never a Rapfi match."""
import argparse,contextlib,json,os,platform,re,subprocess,sys
from pathlib import Path
from types import SimpleNamespace
import development_ladder as d
import match as ref
import policy_elf as elf
from policy_elf import A,B,HELPER,need,sha
from development_ladder import save,write,obj,rawrows

OPENS=(((7,7),(6,8),(9,7),(5,6),(8,9),(8,5)),((7,7),(8,6),(5,7),(9,9),(6,9),(6,5)),
       ((7,7),(8,8),(6,9),(5,7),(9,8),(7,5)),((7,7),(6,7),(8,5),(9,8),(5,9),(7,9)))
NET='mix9svqstandard_bs15.bin.lz4'
NH='84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d'
MARK={'files.sha256':'d4b48eafb1636d7f7b5dfb85bc069cbe4f0175b5d003e915cc65d0e990acd8b2',
      'PRIVATE.txt':'874c3156f84fd9f338081eb37c01b4edec6715e58b5d6420d83f7dace787d7c5',
      'native/COPYING':'6bab265559d5ebe9f259f2f54e9640bb4c8c8535bacd37c18125231f6fa9acf7',
      'evidence/publishable/nnue-source-manifest.json':'f0b9b4cea35e897622a214c3c31fbeac06e06113895f063b08d761608691acc6'}
CAL='BOARD\n7,7,1\n8,6,2\n8,8,1\n5,7,2\nDONE'
WARM='BOARD\n7,7,1\n1,1,2\n8,7,1\n3,1,2\n9,7,1\n1,3,2\n10,7,1\n3,3,2\nDONE'
RAW_ENV={'PATH':os.defpath,'LANG':'C','LC_ALL':'C','OMP_NUM_THREADS':'1','GOMOKU_STATS':'1'}
OLD=d.policy,d.codepins,d.instrument,d.checkgame
def pins():return {**OLD[1](),'supervisor_sha256':sha(Path(__file__)),'elf_reader_sha256':sha(Path(elf.__file__))}
def policy():
    p=OLD[0]();p.update(protocol='static-policy-only-development-v1',cpu=3,policy_only=A,control=B,
        preset_positions=[list(map(list,r)) for r in OPENS],helper_sha256=HELPER,weight_sha256=NH,
        system_object_hashes=elf.SYSTEM,readelf_sha256=elf.READELF,
        author_source_manifest=MARK['files.sha256'],rights_sha256=MARK['evidence/publishable/nnue-source-manifest.json'],
        inference_source='1be1551ced57e38d53ed58f6d74bf6f8b4bdc230',network_source='918b757a129258e9e765f77fe17d507c2bb1a60b',
        license_boundary='GPL-3.0-or-later private static inference; CC0-1.0 Standard weight. Evidence only.',
        calibration=CAL,setup_hard_ms=d.SETUP,calibration_move_hard_ms=d.TURN,
        env='PATH=system default; LANG=LC_ALL=C; OMP_NUM_THREADS=GOMOKU_STATS=1; explicitly pinned POLICY_LIB/POLICY_DIR; all else absent',
        change='Both builds use identical host source and NNLAB=0; only POLICYLAB differs. Static policy orders/enlarges candidate sets, no external evaluations or searched moves.')
    return p
def bundleproof(bundle):
    for n,h in MARK.items():need(sha(bundle/n)==h,'source/license notice changed')
    for ln in (bundle/'files.sha256').read_text().splitlines():
        h,n=ln.split('  ',1);p=(bundle/n).resolve()
        need(p.is_relative_to(bundle.resolve()) and sha(p)==h,'host/helper provenance changed')
    rights=obj(bundle/'evidence/publishable/nnue-source-manifest.json')
    need(rights['upstream']==policy()['inference_source'] and rights['net']==policy()['network_source']
         and next(x for x in rights['weights'] if x['file']==NET)['local_sha256']==NH,'source/weight hash mismatch')
def freeze(src,dest,h,mode):
    need(sha(src)==h,'input digest mismatch')
    with dest.open('xb') as f:f.write(src.read_bytes());f.flush();os.fsync(f.fileno())
    dest.chmod(mode);need(sha(dest)==h,'copy digest mismatch')
def layout(a):
    need(platform.system()=='Linux' and 3 in os.sched_getaffinity(0),'unavailable required CPU')
    bundleproof(a.bundle)
    a.state.mkdir(mode=0o700);p=a.state/'private';p.mkdir();(a.state/'evidence').mkdir()
    for n in ('A','B','runtime','stderr'):(p/n).mkdir()
    for role in ('A','B'):
        f=a.bundle/'host'/('pbrain-policy1' if role=='A' else 'pbrain-policy0');freeze(f,p/role/'engine',A if role=='A' else B,0o500)
    freeze(a.bundle/'native/policy-private.so',p/'runtime/policy.so',HELPER,0o400)
    freeze(a.weights/NET,p/'runtime'/NET,NH,0o400)
    return runtime(p)
def runtime(p):
    need(sha(p/'runtime'/NET)==NH,'standard model changed')
    return {r:elf.closure(p/r/'engine',p/'runtime/policy.so',r) for r in ('A','B')}
def telemetry(lines,role,kind,block=False):
    if kind=='init':
        need(lines==(['POLICYLAB standard_loaded 1'] if role=='A' else []),'missing/unexpected policy loader');return []
    need(len(lines)==2,'missing/extra decision telemetry')
    p=re.fullmatch(r'PSTAT (\d+) (\d+) (\d+) (\d+)',lines[0])
    n=re.fullmatch(r'NNSTAT (\d+) (\d+) (\d+) (-?\d+) ([01])',lines[1]);need(p and n,'unknown/fallback decision telemetry')
    vals=[int(k) for k in (*p.groups(),*n.groups())]
    root,child,xroot,xchild,nodes,leaves,depth,score,active=vals
    need(leaves==0 and root==active and 0<=root<=1 and xroot<=4 and child<=28,'neural leaf or invalid policy counters')
    if not active:need(not any(vals[:4]),'inactive policy produced a map')
    if role=='B':need(not active,'pure control used policy')
    if kind=='calibration':
        need(nodes>0 and depth>0 and (role!='A' or root==1 and child>0),'noncompetitive quiet calibration missing search or active maps')
    elif kind=='warm':
        need(nodes==depth==active==0,'forced warmup unexpectedly entered search')
    elif role=='A':
        # Only accept a searched bypass if the opposing side has a direct exact-five threat.
        # An unclassified restrictive/all-refuted fallback is intentionally quarantined.
        need(active or nodes==depth==0 or block,'unexplained inactive policy on searched move')
    return vals
def parse_vals(v,role,kind,block=False):
    need(len(v)==9 and all(type(x) is int for x in v),'bad numerical telemetry')
    return telemetry(['PSTAT '+' '.join(map(str,v[:4])),'NNSTAT '+' '.join(map(str,v[4:]))],role,kind,block)
def has_block(hist):
    b={tuple(pt):1+i%2 for i,pt in enumerate(hist)};opp=2-len(hist)%2
    for x in range(15):
        for y in range(15):
            if (x,y) not in b:
                b[x,y]=opp
                if ref.wins(b,x,y,'standard'):return True
                del b[x,y]
    return False
def game_roles(p):return {role:p/role/'engine' for role in ('A','B')}
@contextlib.contextmanager
def instrument(j,paths):
    p=paths['A'].parent.parent;rt=p/'runtime';raw=p/'stderr';fixture=Path(j.name).stem;offset={};opened={};hist=[]
    if fixture.startswith('game-'):hist.extend(OPENS[int(fixture[5:])-1>>1])
    def consume(role):
        f=opened[role]
        with Path(f.name).open('rb') as v:v.seek(offset.get(role,0));buf=v.read();offset[role]=v.tell()
        need(not buf or buf.endswith(b'\n'),'partial stderr');return buf.decode('ascii').splitlines()
    original_req=ref.req
    with contextlib.ExitStack() as stack,OLD[2](j,paths):
        core_req,core_sub=ref.req,ref.subprocess
        class Proc:
            def __getattr__(self,k):return getattr(subprocess,k)
            def Popen(self,argv,**kw):
                role='A' if argv==[str(paths['A'])] else 'B';need(argv==[str(paths[role])],'unknown executable')
                f=stack.enter_context((raw/(fixture+'-'+role)).open('xb',buffering=0));opened[role]=f;parent=os.getpid()
                kw.update(env={**RAW_ENV,'GOMOKU_POLICY_LIB':str(rt/'policy.so'),'GOMOKU_POLICY_DIR':str(rt)},stderr=f,preexec_fn=lambda:d.pdeath(parent))
                return subprocess.Popen(argv,**kw)
        def tracked(br,cmd,ms):
            role=br.side;reply,ns=core_req(br,cmd,ms)
            try:
                if cmd.startswith('START'):
                    telemetry(consume(role),role,'init');write(j,dict(t='policy_init',side=role,loaded=role=='A',maps=elf.mapped(br.p.pid,role)))
                elif cmd=='RESTART':
                    need(not consume(role),'unexpected restart output')
                    xy,elapsed=original_req(br,CAL,d.TURN);vals=telemetry(consume(role),role,'calibration')
                    need(re.fullmatch(r'\d{1,2},\d{1,2}',xy) and all(0<=int(n)<15 for n in xy.split(',')) and xy not in ('7,7','8,6','8,8','5,7'),'illegal calibration move')
                    ok,reset=original_req(br,'RESTART',d.SETUP);need(ok=='OK' and not consume(role),'calibration reset failed')
                    write(j,dict(t='policy_calibration',side=role,reply=xy,ns=elapsed,reset_ns=reset,stats=vals))
                elif cmd.startswith(('BOARD','TURN','BEGIN')):
                    scored=ms==d.TURN;block=has_block(hist) if scored else False
                    stats=telemetry(consume(role),role,'move' if scored else 'warm',block)
                    write(j,dict(t='policy_decision',side=role,scored=scored,opponent_immediate_five=block,stats=stats))
                    if scored and re.fullmatch(r'\d{1,2},\d{1,2}',reply):hist.append(tuple(map(int,reply.split(','))))
            except (OSError,ValueError,UnicodeError) as ex:
                why=str(ex) if isinstance(ex,ValueError) and not isinstance(ex,UnicodeError) else 'private runtime/instrument verification failed'
                write(j,dict(t='policy_failure',side=role,reason=why));raise ref.MatchError(why) from ex
            return reply,ns
        ref.subprocess,ref.req=Proc(),tracked
        try:yield
        finally:
            ref.subprocess,ref.req=core_sub,core_req
            for role,f in opened.items():
                q=Path(f.name);write(j,dict(t='stderr_seal',side=role,sha256=sha(q),unconsumed=q.stat().st_size-offset.get(role,0)))
def setup_rows(rows,role):
    one=lambda t:[r for r in rows if r.get('t')==t and r['side']==role]
    init=one('policy_init');need(len(init)==1 and init[0]['loaded']==(role=='A') and init[0]['maps']==elf.expected(role),'unverified actual process maps/loader')
    cal=one('policy_calibration');need(len(cal)==1 and 0<cal[0]['ns']<=d.TURN*1000000 and 0<cal[0]['reset_ns']<=d.SETUP*1000000,'invalid calibration clock')
    parse_vals(cal[0]['stats'],role,'calibration')
    warm=[r for r in one('policy_decision') if not r['scored']];need(len(warm)==1,'missing symmetric warmup');parse_vals(warm[0]['stats'],role,'warm')
    seal=one('stderr_seal');need(len(seal)==1 and re.fullmatch('[0-9a-f]{64}',seal[0]['sha256']) and not seal[0]['unconsumed'],'missing/dirty stderr seal')
def checkgame(p,i):
    score,issue=OLD[3](p,i)
    if issue or score is None:return score,issue
    try:
        rows=rawrows(p)
        for role in ('A','B'):setup_rows(rows,role)
        stats=[r for r in rows if r.get('t')=='policy_decision' and r['scored']]
        g=rows[-1]['game'];hist=list(OPENS[i//2]);total=0;children=0
        need(len(stats)==len(g['moves']),'missing timed telemetry')
        for row,(x,y,ns) in zip(stats,g['moves']):
            role='A' if 1+len(hist)%2==g['candidate_color'] else 'B';block=has_block(hist)
            need(row['side']==role and row['opponent_immediate_five']==block,'wrong decision ownership/threat')
            val=parse_vals(row['stats'],role,'move',block);total+=val[0];children+=val[1];hist.append((x,y))
        need(total>0 and children>0,'no actual scored policy usage')
    except (ValueError,TypeError,KeyError) as ex:return None,str(ex)
    return score,None
@contextlib.contextmanager
def profile():
    oldopen=d.OPEN
    d.OPEN,d.policy,d.codepins,d.instrument,d.checkgame=OPENS,policy,pins,instrument,checkgame
    try:yield
    finally:d.OPEN=oldopen;d.policy,d.codepins,d.instrument,d.checkgame=OLD
def manifest(closure):
    return dict(policy=policy(),**pins(),A_sha256=A,B_sha256=B,cpu=3,platform=platform.platform(),elf_edges=closure,created_utc=d.now())
def preflight_stage(a):
    e=a.state/'evidence';graph=layout(a)
    save(e/'preflight-manifest.json',dict(purpose='NONCOMPETITIVE; exactly one actual process per side; no fixtures',**manifest(graph)))
    return sha(e/'preflight-manifest.json')
def validate_pre(e,sc):
    m=obj(e/'preflight-manifest.json');need(sha(e/'preflight-manifest.json')==sc and m['policy']==policy() and all(m[k]==v for k,v in pins().items()),'preflight manifest/method changed')
    rec=obj(e/'preflight-receipt.json');p=e/'preflight.jsonl'
    need(rec['scope']==sc and rec['journal_sha256']==sha(p) and rec['status']=='VERIFIED','preflight not verified')
    for role in ('A','B'):
        graph=m['elf_edges'][role];need(sorted(n['sha256'] for n in graph.values())==elf.expected(role),'preflight transitive hashes')
        rows=rawrows(p);setup_rows(rows,role)
        rq=[v['cmd'] for v in rows if v.get('t')=='request' and v['side']==role]
        need(rq==['START 15',WARM,'RESTART'] and [v['code'] for v in rows if v.get('t')=='exit' and v['side']==role]==[0],'unverified preflight handshake or exit')
    need(not any(v.get('scored') for v in rows),'competition in preflight')
    return rec
def preflight(a):
    e=a.state/'evidence';p=a.state/'private';m=obj(e/'preflight-manifest.json')
    need(sha(e/'preflight-manifest.json')==a.scope and m['elf_edges']==runtime(p) and m['policy']==policy() and all(m[k]==v for k,v in pins().items()),'preflight scope changed')
    os.sched_setaffinity(0,{3});paths=game_roles(p);journal=e/'preflight.jsonl'
    with journal.open('xb') as j:
        try:
            with instrument(j,paths):
                for role in ('A','B'):
                    br=ref.Brain([str(paths[role])],str(paths[role].parent))
                    try:
                        need(ref.req(br,'START 15',d.SETUP)[0]=='OK','preflight START failed')
                        for x in ['rule 1','timeout_turn 200','timeout_match 0',*d.OPTIONS]:br.send('INFO '+x)
                        need(ref.req(br,WARM,d.SETUP)[0] in ('6,7','11,7'),'missed symmetric warmup')
                        need(ref.req(br,'RESTART',d.SETUP)[0]=='OK','reset failed')
                    finally:br.close()
            for role in ('A','B'):setup_rows(rawrows(journal),role)
            state='VERIFIED'
        except (OSError,ValueError,ref.MatchError) as ex:
            write(j,dict(t='preflight_stop',reason=str(ex) if not isinstance(ex,OSError) else 'local process I/O error'));state='STOPPED'
    save(e/'preflight-receipt.json',dict(scope=a.scope,journal_sha256=sha(journal),status=state))
    if state=='VERIFIED':validate_pre(e,a.scope)
    return state
PREFILES=['preflight-manifest.json','preflight.jsonl','preflight-receipt.json']
def stage(a):
    validate_pre(a.preflight,a.preflight_scope)
    graph=layout(a);e=a.state/'evidence';need(graph==obj(a.preflight/PREFILES[0])['elf_edges'],'preflight and actual release differ')
    for n in PREFILES:freeze(a.preflight/n,e/n,sha(a.preflight/n),0o400)
    save(e/'manifest.json',dict(**manifest(graph),preflight_scope=a.preflight_scope,preflight_receipt=sha(e/PREFILES[-1])))
    return sha(e/'manifest.json')
def checked(e,s):
    m=d.checked(e,s);need(m['A_sha256']==A and m['B_sha256']==B and m['cpu']==3 and sha(e/PREFILES[-1])==m['preflight_receipt'],'different candidates or preflight')
    validate_pre(e,m['preflight_scope']);return m
def main():
    ap=argparse.ArgumentParser(description=__doc__);sp=ap.add_subparsers(dest='action',required=True)
    for name in ['preflight-stage','preflight','stage','run','audit']:
        q=sp.add_parser(name)
        if name=='audit':q.add_argument('--evidence',type=Path,required=True)
        else:q.add_argument('--state',type=Path,required=True)
        if name in ('preflight-stage','stage'):
            q.add_argument('--bundle',type=Path,required=True);q.add_argument('--weights',type=Path,required=True)
            if name=='stage':q.add_argument('--preflight',type=Path,required=True);q.add_argument('--preflight-scope',required=True)
        else:q.add_argument('--scope',required=True)
    a=ap.parse_args()
    with profile():
        if a.action=='preflight-stage':print(preflight_stage(a));return 0
        if a.action=='preflight':
            status=preflight(a);print(status);return 0 if status=='VERIFIED' else 2
        if a.action=='stage':print(stage(a));return 0
        if a.action=='run':
            m=checked(a.state/'evidence',a.scope);need(m['elf_edges']==runtime(a.state/'private'),'dynamic closure changed after staging');return d.run(a)
        checked(a.evidence,a.scope);print(json.dumps(d.audit(a.evidence,a.scope),indent=2));return 0
if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,TypeError,KeyError,OSError,ref.MatchError) as ex:print('refused:',ex,file=sys.stderr);sys.exit(2)
