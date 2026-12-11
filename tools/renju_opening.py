"""Run or verify one offline two-candidate 15x15 Renju opening. No match or opponent."""
import argparse,hashlib,json,re,subprocess,sys,time
from pathlib import Path
from build_renju_actors import ROOT,CLASSIC,VARIANT,PINS,SUFFIX,digest,source_digest
from renju_openings import Opening
from renju_referee import classify
from taraguchi import Taraguchi10
import taraguchi_actor as tar
sys.path.insert(0,str(ROOT/'analysis/rif-policy'))
import negotiated_rif as classic
sys.path.insert(0,str(ROOT/'analysis/renju-declarations'))
import negotiate_variants as dec
RULES=('rif','yamaguchi','soosyrv8','taraguchi10')
MS=500
TAR='tools/taraguchi_actor.py'
ACTORS={'rif':('candidate-rif-window-v1',CLASSIC,'rif-actor'),
        'yamaguchi':('candidate-window-declaration-v1',VARIANT,'declaration-actor'),
        'soosyrv8':('candidate-window-declaration-v1',VARIANT,'declaration-actor'),
        'taraguchi10':('candidate-taraguchi-window-v1',TAR,None)}
CHECK={**PINS,TAR:'3430923f038581297109687aef3cfa026cf79450ad909c57cfc5b1d9cc4ce228',
       'tools/renju_openings.py':'731acf02d2af501c36a7f72e37f304b99c0cc817c8ab120c42ff7b0af4b75f16',
       'tools/taraguchi.py':'882c2957c7bd7c36062708c1acbd12f139273dd8a588e0894c2c894f274cdac0',
       'tools/renju_referee.py':'f47e0120d69bb1bb7e5adf153990842d0c329e9c0572cd17b83cc8082de40e58',
       'analysis/rif-policy/negotiated_rif.py':'9a2bf9c61651a3ac36f0cb1167e4bf931402f3ead23cf36abf09567acce17c21',
       'analysis/renju-declarations/negotiate_variants.py':'54aead22cb78e571990ea617f83cdd287304a9f9dcd7aa143b8b0b31b09b02eb'}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def freeze_sources():
    for path,h in CHECK.items():need(source_digest(ROOT/path)==h,'unreviewed source: '+path)
def wire(board,side=1):
    return 'BOARD\n'+''.join(f'{x},{y},{1 if c==side else 2}\n' for x,y,c in board)+'DONE'
def record(op,seat,args,ns):return dict(action=op,seat=seat,args=args,ns=ns)
def common(board,b,w):
    need(sorted([b,w])==['A','B'] and len(board)==6,'incomplete color/stone handoff')
    g=[[0]*15 for _ in range(15)]
    for i,(x,y,c) in enumerate(board):
        need(all(type(t) is int for t in (x,y,c)) and c==1+i%2 and classify(g,x,y,c)=='legal','unreachable or nonchronological board')
        g[y][x]=c
    return {'stones':[list(m) for m in board],'colors':{'Black':b,'White':w},'next':{'ply':7,'color':'Black','seat':b},
            'pbrain':{'size':15,'rule':4,'relative_to':b,'board_command':wire(board)}}
def replay(rule,ev):
    need(rule in RULES and type(ev) is list and 1<=len(ev)<=16,'unknown rule or event length')
    s=Taraguchi10() if rule=='taraguchi10' else Opening(rule)
    for e in ev:
        need(type(e) is dict and set(e)=={'action','seat','args','ns'} and type(e['ns']) is int and 0<e['ns']<=MS*1_000_000,'invalid event or elapsed time')
        op,seat,args=e['action'],e['seat'],e['args'];need(seat==s.actor and type(args) is list,'illegal turn or args')
        if rule=='taraguchi10':
            need(len(args)==(0 if op in ('keep','swap') else 1),'wrong Taraguchi action arity');s.apply(seat,op,*args)
        else:
            need(op==s.stage and op in ('triplet','swap3','place4','swap4','propose','choose'),'wrong phase')
            {'triplet':s.triplet,'swap3':s.swap,'swap4':s.swap,'place4':s.fourth,'propose':s.offer,'choose':s.select}[op](seat,*args)
            classic.checked_history(s)
    if rule=='taraguchi10':
        need(s.phase=='done','Taraguchi incomplete');return common(s.moves,s.black,s.white)
    need(s.stage=='complete','opening incomplete');return common(s.board,s.black,s.white)
def identity(rule,build):
    policy,source,name=ACTORS[rule];e=None;bh=None
    if name:
        d=build/'opening-actors';fp=d/'actors.json'
        need(fp.is_file(),'opening actors missing; run make opening-actors')
        man=json.loads(fp.read_text(encoding='utf-8'));e=d/(name+SUFFIX);bh=digest(e)
        need(man.get('schema')==1 and man.get('sources')==PINS and bh==man['binary_sha256'][name],'unexpected actor binary or build manifest')
    return e,dict(policy=policy,source=source,source_sha256=CHECK[source],binary_sha256=bh)
def play(rule,build):
    freeze_sources();exe,ident=identity(rule,build);ev=[]
    if rule=='taraguchi10':
        s=Taraguchi10();actors={'A':tar.Policy(),'B':tar.Policy()}
        while s.actor:
            s,rr=tar.transact(s,actors,MS)
            ev.append(record(rr['action'],rr['seat'],[] if rr['data'] is None else [rr['data']],rr['elapsed_ns']))
        direct=common(s.moves,s.black,s.white)
    else:
        s=Opening(rule);isclassic=rule=='rif'
        while s.actor:
            t=time.monotonic_ns();seat=s.actor
            req=classic.profile_input(s) if isclassic else dec.quest(s)
            response=subprocess.run([str(exe),seat],input=req+'\nEND\n',text=True,capture_output=True,timeout=MS/1000,check=True)
            lines=response.stdout.splitlines();need(len(lines)==1 and len(lines[0])<64000,'missing or unsolicited actor output')
            decision=json.loads(lines[0]);(classic.dispatch if isclassic else dec.commit)(s,seat,decision)
            ns=time.monotonic_ns()-t;need(ns<=MS*1_000_000,'opening decision exceeded deadline')
            op,who,*data=s.events[-1];ev.append(record(op,who,data,ns))
        direct=common(s.board,s.black,s.white)
    out={'schema':'gomoku.renju-opening.v1','rule':rule,'scope':'candidate-only six placements; no opponent, game or competition result',
         'participants':{seat:dict(seat=seat,**ident) for seat in ('A','B')},'events':ev,'handoff':direct}
    # Normalize tuples into the portable JSON representation before replay.
    out=json.loads(json.dumps(out));verify(out,build);return out
def validate_b7(out):
    a=out['b7'];r=out['handoff'];b=[[0]*15 for _ in range(15)]
    for x,y,c in r['stones']:b[y][x]=c
    need(type(a) is dict and set(a)=={'seat','xy','engine_sha256','about','elapsed_ns','clock_ms'} and
         a['seat']==r['next']['seat'] and isinstance(a['xy'],list) and len(a['xy'])==2 and all(type(z) is int for z in a['xy']) and
         a['about']=='name="Gomoku baseline", version="0.1"' and re.fullmatch(r'[0-9a-f]{64}',a['engine_sha256']) and a['clock_ms']==MS and
         type(a['elapsed_ns']) is int and 0<a['elapsed_ns']<=MS*1_000_000 and classify(b,*a['xy'],1)=='legal','invalid/unowned B7')
def verify(out,build=None):
    freeze_sources()
    need(isinstance(out,dict) and set(out)-{'b7'}=={'schema','rule','scope','participants','events','handoff'} and out['schema']=='gomoku.renju-opening.v1'
         and out['scope']=='candidate-only six placements; no opponent, game or competition result' and out['rule'] in RULES,'unrecognized record')
    r=out['rule'];name,src,exe=ACTORS[r];p=out['participants'];need(isinstance(p,dict) and set(p)=={'A','B'},'missing participant')
    for seat in ('A','B'):
        x=p[seat];need(type(x) is dict and set(x)=={'seat','policy','source','source_sha256','binary_sha256'} and
             (x['seat'],x['policy'],x['source'],x['source_sha256'])==(seat,name,src,CHECK[src]),'actor identity mismatch')
        h=x['binary_sha256'];need((isinstance(h,str) and re.fullmatch(r'[0-9a-f]{64}',h)) if exe else h is None,'malformed actor identity')
    need(p['A']['binary_sha256']==p['B']['binary_sha256'],'different policies masquerading as same binary')
    if build is not None:need(identity(r,build)[1]['binary_sha256']==p['A']['binary_sha256'],'not the locally built actor')
    # Serialized comparison distinguishes JSON true from the integer 1.
    need(json.dumps(replay(r,out['events']),sort_keys=True)==json.dumps(out['handoff'],sort_keys=True),'handoff inconsistent with replay')
    if 'b7' in out:
        validate_b7(out)
        if build is not None:need(digest(build/('pbrain-gomoku'+SUFFIX))==out['b7']['engine_sha256'],'not the local placement engine')
def take_b7(out,build):
    exe=build/('pbrain-gomoku'+SUFFIX);need(exe.is_file(),'placement engine missing; run make')
    r=out['handoff'];stream=wire_stream(r);t=time.monotonic_ns()
    proc=subprocess.run([str(exe)],input=stream,text=True,capture_output=True,timeout=MS/1000,check=True)
    ns=time.monotonic_ns()-t;need(ns<=MS*1_000_000,'B7 exceeded shared deadline')
    lines=proc.stdout.strip().splitlines();need(len(lines)==3 and lines[0]=='OK' and re.fullmatch(r'[0-9]{1,2},[0-9]{1,2}',lines[2]),'invalid placement response')
    out['b7']=dict(seat=r['next']['seat'],xy=list(map(int,lines[2].split(','))),engine_sha256=digest(exe),about=lines[1],elapsed_ns=ns,clock_ms=MS)
    validate_b7(out)
def wire_stream(h):
    return f'START 15\nINFO rule 4\nINFO thread_num 1\nINFO timeout_turn {MS}\nABOUT\n'+h['pbrain']['board_command']+'\nEND\n'
def emit(out,fmt):
    h=out['handoff']
    if fmt=='wire':return wire_stream(h)
    if fmt=='json':return json.dumps(out,ensure_ascii=False,indent=2)+'\n'
    title=f"{out['rule']} | Black={h['colors']['Black']}  White={h['colors']['White']}"
    stones=' '.join(f"{'B' if c==1 else 'W'}{i}({x},{y})" for i,(x,y,c) in enumerate(h['stones'],1))
    return title+'\n'+stones+f"\nNext: B7, seat {h['next']['seat']} (ordinary Renju, rule 4)\n"+(f"B7 = {tuple(out['b7']['xy'])}\n" if 'b7' in out else '')+'Candidate opening only; not a match.\n'
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='rule',required=True)
    for k in (*RULES,'verify'):
        q=s.add_parser(k);q.add_argument('--format',choices=('summary','json','wire'),default='summary')
        q.add_argument('--out',type=Path,help='write UTF-8 output to a NEW file instead of stdout')
        if k=='verify':
            q.add_argument('file',type=Path);q.add_argument('--check-local-build',type=Path,help='also compare local executable bytes')
        else:q.add_argument('--build-dir',type=Path,default=ROOT/'build');q.add_argument('--b7',action='store_true',help='ask only the local placement engine for B7')
    argv=list(sys.argv[1:] if argv is None else argv)
    if argv and not argv[0].startswith('-'):argv[0]=argv[0].casefold().replace('-','').replace('õ','y').replace('soosorv8','soosyrv8')
    a=p.parse_args(argv)
    try:
        if a.rule=='verify':
            need(a.file.stat().st_size<128_000,'record too large')
            out=json.loads(a.file.read_text(encoding='utf-8-sig'));verify(out,a.check_local_build.resolve() if a.check_local_build else None) # No commands from a file.
        else:
            need(not(a.b7 and a.format=='wire'),'choose --b7 or --format wire, not both')
            build=a.build_dir.resolve();out=play(a.rule,build)
            if a.b7:take_b7(out,build)
        rendered=emit(out,a.format)
        if a.out:
            with a.out.open('x',encoding='utf-8',newline='\n') as f:f.write(rendered)
        else:print(rendered,end='')
        return 0
    except (ValueError,TypeError,KeyError,IndexError,OSError,subprocess.SubprocessError) as e:
        print('opening rejected: '+str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
