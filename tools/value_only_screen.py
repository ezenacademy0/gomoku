#!/usr/bin/env python3
"""Private, one-shot static-value vs instrumented control; evidence contains no executables."""
import argparse,contextlib,hashlib,json,os,platform,re,subprocess,sys
from pathlib import Path
from types import SimpleNamespace
import development_ladder as base
import match as ref
from development_ladder import need,sha,write,save,obj,pack,rawrows
OPENS=(((6,7),(7,7),(8,8),(6,8),(8,6),(7,9)),((7,6),(7,7),(5,8),(8,6),(9,7),(6,9)),((6,6),(7,7),(8,5),(7,4),(6,8),(8,8)),((8,6),(7,7),(5,7),(6,5),(9,8),(7,9)))
A='85a23307a29ad16ed7a93b61f8e00bbc547f54005420ee016621769130f7643b'
B='38f7a6c9e55388c5263b676d0a9b2fb1a7040b37fee25218aa23ac20f269b919'
HELPER='f27aab091c95e9a72a6400b24c37aed7c615004485517330a3340743b78b68cd'
MARKERS={'files.sha256':'1e96d1ffcdae8be34b4984b94a062eb8d5920a005a2521c5b5fedebde06f66a9','PRIVATE-NOTICE.txt':'2ef5b88b77e1dbcdbe330350caab8daaa37dd5e123b6bb2b410af09dfc806350','native/COPYING':'6bab265559d5ebe9f259f2f54e9640bb4c8c8535bacd37c18125231f6fa9acf7','evidence/rights-manifest.json':'f0b9b4cea35e897622a214c3c31fbeac06e06113895f063b08d761608691acc6'}
WEIGHTS={'mix9svqfreestyle_bsmix.bin.lz4':'6bc0d1b0ff8e1d857f7f412923cd458f38f1a435087c91ae71fec3676c23ef62','mix9svqrenju_bs15_black.bin.lz4':'7ab8c974c30da07717ce6a504616a62ac8c981500503f0ced0fadefd3f46c5ec','mix9svqrenju_bs15_white.bin.lz4':'a31f318518d3b5630489054d9eb013fd5353c553999640c2bcfd8d95e6fe4e4e','mix9svqstandard_bs15.bin.lz4':'84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d'}
SYSTEM={'ld-linux-x86-64.so.2':'8642358c60bdf4579911381070c69cc7b1a447809b73d483ce799c4421609d21','liblz4.so.1':'67bf8b84af77e962e09be661944f7c61393c4806746734e36db9fbdaebc1de36','libstdc++.so.6':'972bb2a18b71140dab0240f8a1f68ab3fb1d56bcd4c4f824a91b70888faf5a00','libgcc_s.so.1':'30c61ab012a4241bed033725a09b61f5fdd3bb7df95ee852d0b096520524c7af','libc.so.6':'cc7377e8816cefadbb4ee083f5387f67a4a883d90bc273160842a6ac075af662','libm.so.6':'6d567d53e895273ca14a1f9dc164fc6c8d39aed2f60aa46a733c2784228915f3'}
CAL='BOARD\n7,7,1\n8,6,2\n8,8,1\n5,7,2\nDONE'
BP,BC,BI,BG=base.policy,base.codepins,base.instrument,base.checkgame
def policy():
    p=BP();p.update(protocol='private-static-value-ab-v1',cpu=3,hybrid=A,control=B,value_helper_sha256=HELPER,weight_hashes=sorted(WEIGHTS.values()),system_code_hashes=sorted(SYSTEM.values()),release='250615',helper_source='1be1551ced57e38d53ed58f6d74bf6f8b4bdc230',network_source='918b757a129258e9e765f77fe17d507c2bb1a60b',source_manifest_sha256=MARKERS['files.sha256'],rights_manifest_sha256=MARKERS['evidence/rights-manifest.json'],private_notice_sha256=MARKERS['PRIVATE-NOTICE.txt'],input_licenses='CC0-1.0 weights; GPL-3.0-or-later private inference; no redistribution in evidence',injection={'GOMOKU_VALUE_LIB':'verified private static-value helper','GOMOKU_VALUE_DIR':'verified private four-file model directory','GOMOKU_STATS':'1','GOMOKU_FIXED_DEPTH':'unset','LD_PRELOAD':'unset','LD_LIBRARY_PATH':'unset','PATH':os.defpath,'LANG':'C','LC_ALL':'C','OMP_NUM_THREADS':'1'},calibration=CAL,admission='same live calibrated process; positive hybrid static leaves per game; no fallback or unidentified executable mapping')
    # Avoid even machine-local search paths in published evidence.
    p['injection']['PATH']='system default executable search path (engines invoked directly)'
    return p
def pins():return {**BC(),'supervisor_sha256':sha(Path(__file__))}
def bundle_proof(d):
    for n,h in MARKERS.items():need(sha(d/n)==h,'private source/license manifest mismatch')
    for line in (d/'files.sha256').read_text().splitlines():
        h,n=line.split('  ',1);q=(d/n).resolve();need(q.is_relative_to(d.resolve()) and sha(q)==h,'source or build provenance mismatch')
    rights=obj(d/'evidence/rights-manifest.json')
    need(rights['upstream']==policy()['helper_source'] and rights['net']==policy()['network_source'] and {v['file']:v['local_sha256'] for v in rights['weights']}==WEIGHTS,'external source/weight rights mismatch')
def verify_system():
    for n,h in SYSTEM.items():need(sha(Path('/usr/lib/x86_64-linux-gnu')/n)==h,'system runtime fingerprint changed')
def freeze(p,q,expected,mode):
    data=p.read_bytes();need(hashlib.sha256(data).hexdigest()==expected,'wrong private runtime input')
    with q.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    q.chmod(mode)
def stage(a):
    need(3 in os.sched_getaffinity(0) and platform.system()=='Linux','required CPU 3 unavailable')
    bundle_proof(a.bundle);verify_system();s=a.state;s.mkdir(mode=0o700);e=s/'evidence';e.mkdir();p=s/'private';p.mkdir()
    for n in ('A','B','runtime','stderr'):(p/n).mkdir()
    freeze(a.bundle/'host/pbrain-1',p/'A/engine',A,0o500);freeze(a.bundle/'host/pbrain-0',p/'B/engine',B,0o500)
    freeze(a.bundle/'native/value-private.so',p/'runtime/value.so',HELPER,0o400)
    for n,h in WEIGHTS.items():freeze(a.weights/n,p/'runtime'/n,h,0o400)
    save(e/'manifest.json',dict(policy=policy(),**pins(),A_sha256=A,B_sha256=B,cpu=3,platform=platform.platform(),cpu_model=next((l.split(':',1)[1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')),'unknown'),created_utc=base.now()))
    return sha(e/'manifest.json')
def mapped(pid,role):
    paths=set()
    for line in Path('/proc',str(pid),'maps').read_text().splitlines():
        v=line.split(None,5)
        if len(v)==6 and 'x' in v[1] and v[5].startswith('/'):paths.add(Path(v[5]))
    got=sorted(sha(p) for p in paths);expected=expected_maps(role)
    need(got==expected,'unexpected executable or shared-library mapping');return got
def expected_maps(role):
    return sorted([A,HELPER,*SYSTEM.values()] if role=='A' else [B,*(v for k,v in SYSTEM.items() if k!='liblz4.so.1')])
def classify(lines,role,kind):
    if kind=='init':
        need(lines==(['NNLAB loaded 1 1 1'] if role=='A' else []),'missing/unexpected value-loader or fallback at startup');return None
    need(len(lines)==1,'missing, extra, or fallback stderr at decision')
    m=re.fullmatch(r'NNSTAT (\d+) (\d+) (\d+) (-?\d+) ([01])',lines[0]);need(m,'unknown/fallback stderr at decision')
    n,leaves,d,val,on=map(int,m.groups())
    need(leaves<=n and (role=='A' or (not leaves and not on)),'control using neural value or invalid counters')
    if role=='A':
        need(on or (n==0 and leaves==0 and d==0),'hybrid silently fell back on searched position')
        if kind=='calibration':need(on and leaves>0,'nonforced calibration did not use neural value')
    elif kind=='calibration':need(n>0,'control calibration did not search')
    return [n,leaves,d,val,on]
@contextlib.contextmanager
def instrument(j,paths):
    p=paths['A'].parent.parent;raw=p/'stderr';rt=p/'runtime';fixture=Path(j.name).stem;st={};offset={};procs={}
    def consume(role):
        q=raw/(fixture+'-'+role);f=st[role];f.flush()
        with q.open('rb') as v:v.seek(offset.get(role,0));data=v.read();offset[role]=v.tell()
        need(not data or data.endswith(b'\n'),'partial stderr control line')
        return data.decode('ascii','strict').splitlines()
    actual_req=ref.req
    with contextlib.ExitStack() as stack,BI(j,paths):
        core_req,core_sub=ref.req,ref.subprocess
        class Spawn:
            def __getattr__(self,k):return getattr(subprocess,k)
            def Popen(self,argv,**kw):
                role='A' if argv==[str(paths['A'])] else 'B';need(argv==[str(paths[role])],'unknown executable')
                st[role]=stack.enter_context((raw/(fixture+'-'+role)).open('xb',buffering=0))
                env={'PATH':os.defpath,'LANG':'C','LC_ALL':'C','OMP_NUM_THREADS':'1','GOMOKU_STATS':'1','GOMOKU_VALUE_LIB':str(rt/'value.so'),'GOMOKU_VALUE_DIR':str(rt)}
                parent=os.getpid();kw.update(stderr=st[role],env=env,preexec_fn=lambda:base.pdeath(parent))
                proc=subprocess.Popen(argv,**kw);procs[role]=proc;return proc
        def tracked(br,cmd,ms):
            role=br.side;r=core_req(br,cmd,ms)
            try:
                if cmd.startswith('START '):
                    classify(consume(role),role,'init')
                    write(j,{'t':'value_init','side':role,'loaded':[1,1,1] if role=='A' else [],'maps':mapped(br.p.pid,role)})
                elif cmd=='RESTART':
                    need(not consume(role),'unexpected restart stderr')
                    reply,ns=actual_req(br,CAL,base.SETUP)
                    stats=classify(consume(role),role,'calibration')
                    need(re.fullmatch(r'\d{1,2},\d{1,2}',reply) and tuple(map(int,reply.split(','))) not in ((7,7),(8,6),(8,8),(5,7)) and all(0<=int(v)<15 for v in reply.split(',')),'illegal calibration reply')
                    ok,reset=actual_req(br,'RESTART',base.SETUP);need(ok.upper()=='OK' and not consume(role),'calibration reset failed')
                    write(j,{'t':'value_calibration','side':role,'reply':reply,'ns':ns,'reset_ns':reset,'stats':stats})
                elif cmd.startswith(('BOARD','TURN','BEGIN')):
                    stats=classify(consume(role),role,'move')
                    write(j,{'t':'value_decision','side':role,'scored_request':ms==base.TURN,'stats':stats})
            except (ValueError,OSError,UnicodeError) as ex:
                # Never publish unknown raw stderr strings or paths.
                why=str(ex) if isinstance(ex,ValueError) and not isinstance(ex,UnicodeError) else 'private runtime verification failed'
                write(j,{'t':'value_failure','side':role,'reason':why});raise ref.MatchError(why) from ex
            return r
        ref.subprocess,ref.req=Spawn(),tracked
        try:yield
        finally:
            ref.subprocess,ref.req=core_sub,core_req
            for role in st:
                q=raw/(fixture+'-'+role);write(j,{'t':'stderr_seal','side':role,'sha256':sha(q),'unconsumed_bytes':q.stat().st_size-offset.get(role,0)})
def checkgame(p,i):
    score,issue=BG(p,i)
    if issue or score is None:return score,issue
    rows=rawrows(p)
    try:
        for role in ('A','B'):
            init=[v for v in rows if v.get('t')=='value_init' and v['side']==role];need(len(init)==1 and init[0]['maps']==expected_maps(role) and init[0]['loaded']==([1,1,1] if role=='A' else []),'unverified loader/mappings')
            cal=[v for v in rows if v.get('t')=='value_calibration' and v['side']==role];need(len(cal)==1 and all(0<cal[0][k]<=base.SETUP*1000000 for k in ('ns','reset_ns')),'uncalibrated game')
            classify(['NNSTAT '+' '.join(map(str,cal[0]['stats']))],role,'calibration')
            stats=[v for v in rows if v.get('t')=='value_decision' and v['side']==role and v['scored_request']]
            moves=[r for r in rows if r.get('t')=='request' and r['side']==role and r['limit_ms']==base.TURN];need(len(moves)==len(stats),'missing per-move stats')
            for v in stats:classify(['NNSTAT '+' '.join(map(str,v['stats']))],role,'move')
            need(role!='A' or sum(v['stats'][1] for v in stats)>0,'no actual neural leaves in scored game')
            seals=[v for v in rows if v.get('t')=='stderr_seal' and v['side']==role];need(len(seals)==1 and seals[0]['unconsumed_bytes']==0 and re.fullmatch('[0-9a-f]{64}',seals[0]['sha256']),'missing/unclean stderr digest')
    except (ValueError,TypeError,KeyError) as ex:return None,str(ex)
    return score,None
@contextlib.contextmanager
def profile():
    old=base.OPEN,base.policy,base.codepins,base.instrument,base.checkgame
    base.OPEN,base.policy,base.codepins,base.instrument,base.checkgame=OPENS,policy,pins,instrument,checkgame
    try:yield
    finally:base.OPEN,base.policy,base.codepins,base.instrument,base.checkgame=old
def go(a):
    e=a.state/'evidence';m=base.checked(e,a.scope);need(m['A_sha256']==A and m['B_sha256']==B and m['cpu']==3,'candidate/CPU mismatch')
    verify_system();rt=a.state/'private/runtime';need(sha(rt/'value.so')==HELPER and all(sha(rt/n)==d for n,d in WEIGHTS.items()),'helper/weights changed')
    return base.run(a)
def main():
    ap=argparse.ArgumentParser(description=__doc__);sp=ap.add_subparsers(dest='act',required=True)
    q=sp.add_parser('stage');q.add_argument('--state',type=Path,required=True);q.add_argument('--bundle',type=Path,required=True);q.add_argument('--weights',type=Path,required=True)
    q=sp.add_parser('run');q.add_argument('--state',type=Path,required=True);q.add_argument('--scope',required=True)
    q=sp.add_parser('audit');q.add_argument('--evidence',type=Path,required=True);q.add_argument('--scope',required=True)
    a=ap.parse_args()
    with profile():
        if a.act=='stage':print(stage(a));return 0
        if a.act=='run':return go(a)
        print(json.dumps(base.audit(a.evidence,a.scope),indent=2));return 0
if __name__=='__main__':
    try:sys.exit(main())
    except (OSError,ValueError,KeyError,TypeError,IndexError) as ex:print('refused:',ex,file=sys.stderr);sys.exit(2)
