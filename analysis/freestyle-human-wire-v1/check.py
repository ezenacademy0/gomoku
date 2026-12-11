#!/usr/bin/env python3
"""Bounded independent synthetic protocol/chronology QA. No opponent, dataset, network or complete game."""
import argparse,hashlib,json,os,re,selectors,subprocess,sys,tempfile,time
from pathlib import Path
SHA='6c756081b4ae91e6a3f24d7e3f516442ed69de25b95bd969ac65d549184dc35c'
MODEL='1ae87ade406119bb71f086d57b0f9f7ede9b056204916810fc79340897fd181e'
COEF='a342d44c0eb3f32f37e98be9873bfd4029b6a91e19a4558362da10785ba6e3d0'
QUIET=[(7,7),(8,7),(6,9),(9,8),(10,6),(5,6),(6,4),(10,10)]
WIN=[(3,7),(2,7),(4,7),(0,0),(5,7),(0,2),(6,7),(0,4)]
BLOCK=[(2,7),(3,7),(0,0),(4,7),(0,2),(5,7),(0,4),(6,7)]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(ok,why):
    if not ok:raise ValueError(why)
def setup(history,name='YXHISTORYBOARD',order=None):
    rr=[f'{x},{y},{1+i%2}' for i,(x,y) in enumerate(history)]
    if order is not None:rr=[rr[i] for i in order]
    return '\n'.join([name,*rr,'DONE'])
class Actor:
    def __init__(self,exe,cpu,tf):
        self.err=tf;self.offset=0;self.rows=[]
        self.p=subprocess.Popen([str(exe.resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=tf,
                env={'PATH':os.defpath,'LANG':'C','LC_ALL':'C','GOMOKU_HUMAN_STATS':'1'},
                bufsize=0,preexec_fn=lambda:os.sched_setaffinity(0,{cpu}))
        self.sel=selectors.DefaultSelector();self.sel.register(self.p.stdout,selectors.EVENT_READ);self.buf=b''
    def q(self,name,cmd):
        start=time.monotonic_ns();self.p.stdin.write((cmd+'\n').encode('ascii'))
        while b'\n' not in self.buf:
            need(self.sel.select(max(0,(start+2_000_000_000-time.monotonic_ns())/1e9)),'missing reply: '+name)
            chunk=os.read(self.p.stdout.fileno(),4096);need(chunk,'pipe closed');self.buf+=chunk
        line,self.buf=self.buf.split(b'\n',1);end=time.monotonic_ns();answer=line.decode('ascii')
        size=os.fstat(self.err.fileno()).st_size;delta=os.pread(self.err.fileno(),size-self.offset,self.offset).decode('ascii').splitlines();self.offset=size
        record=dict(case=name,reply=answer,wall_ns=end-start,telemetry=delta);self.rows.append(record);return record
    def close(self):
        if self.p.poll() is None:self.p.stdin.write(b'END\n')
        try:x=self.p.wait(timeout=2)
        except subprocess.TimeoutExpired:self.p.kill();self.p.wait();raise ValueError('unexpected hang on clean exit')
        need(x==0 and not self.buf and not self.p.stdout.read(),'unclean process end');self.sel.close();self.p.stdin.close();self.p.stdout.close()
def expect(r,pattern):
    need(re.fullmatch(pattern,r['reply']),'unexpected '+r['case']+': '+r['reply']);return r
def state(a,name,request,trusted,n):
    return expect(a.q(name,'YXHUMANORDERINFO'),f'HUMAN_ORDER v1 requested={request} trusted={trusted} stones={n}')
def decision(r,occupied,enabled,trusted,size,active,gate=None,square=None):
    expect(r,r'(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])');xy=tuple(map(int,r['reply'].split(',')));need(xy not in occupied,'occupied '+r['case'])
    if square is not None:need(xy==square,'lost forced placement '+r['case'])
    z=r['telemetry'];need(z and z[0]==f'HUMANSESSION enabled={enabled} trusted={trusted} size={size} active={active}','wrong trust/active telemetry: '+r['case'])
    if not active:need(len(z)==1,'unexpected orderer use: '+r['case'])
    else:
        need(len(z)==2 and re.fullmatch(r'HUMAN1 gate=\w+ eligible=\d+ core=\d+ promoted=\d+ extra=\d+ chosen_extra=[01]',z[1]),'missing prior verdict: '+r['case'])
        kv=dict(x.split('=') for x in z[1].split()[1:]);need(int(kv['promoted'])<=3 and int(kv['extra'])<=2,'mix width')
        if gate:need(kv['gate']==gate,'wrong tactical branch: '+r['case'])
    return xy
def run(exe,model,coef,cpu):
    need(sha(exe)==SHA and sha(model)==MODEL and sha(coef)==COEF,'not frozen research inputs')
    text=model.read_text();a=[float(i) for i in re.search(r'array<double,49> weights=\{([^}]+)\}',text).group(1).split(',')]
    ref=json.loads(coef.read_bytes());need(len(a)==49 and a==ref['raw_coef'],'numeric weights differ')
    need(cpu in os.sched_getaffinity(0),'requested cpu unavailable');checks=[]
    with tempfile.TemporaryFile('w+b',buffering=0) as tf:
        w=Actor(exe,cpu,tf)
        try:
            expect(w.q('initial','START 15'),'OK')
            state(w,'default_before_info',0,1,0)
            controls='INFO rule 0\nINFO timeout_turn 250\nINFO time_left 1000000\nINFO thread_num 1\n'
            expect(w.q('silent_configuration',controls+'YXHUMANORDERINFO'),r'HUMAN_ORDER v1 requested=0 trusted=1 stones=0')
            # Identical eight explicit absolute-color placements in one process for off/on/off rollback.
            for label,flag in [('default_history',0),('enabled_same_history',1),('disabled_same_history',0)]:
                q=w.q(label,f'INFO human_order {flag}\n'+setup(QUIET));decision(q,QUIET,flag,1,8,flag)
                checks.append(label)
            expect(w.q('malformed_disarms','INFO human_order 1\nINFO human_order 1 extra\nYXHUMANORDERINFO'),r'HUMAN_ORDER v1 requested=0 trusted=1 stones=9')
            # Same colored board but deliberately *nonalternating arbitrary input order*:
            # absolute equal-count colors also happen to be correct relative fields for Black to play.
            q=w.q('unordered_board','INFO human_order 1\n'+setup(QUIET,'BOARD',[2,6,4,0,7,5,3,1]));p=decision(q,QUIET,1,0,0,0);state(w,'opaque_snapshot',1,0,0)
            q=w.q('invalid_cannot_restore_trust',setup(QUIET,order=[1,0,2,3,4,5,6,7]));expect(q,'ERROR .*');state(w,'still_opaque',1,0,0)
            stone=next(pt for pt in [(0,13),(14,1)] if pt!=p)
            q=w.q('incremental_after_untrusted',f'TURN {stone[0]},{stone[1]}');decision(q,QUIET+[p,stone],1,0,0,0)
            expect(w.q('reset','RESTART'),'OK');state(w,'fresh_empty_trust',1,1,0)
            # Declared chronology restores trust. A subsequent real TURN appends one real opponent placement.
            q=w.q('below_ply_gate',setup(QUIET[:6]));p=decision(q,QUIET[:6],1,1,6,0)
            stone=next(pt for pt in [(0,13),(14,1)] if pt!=p)
            q=w.q('incremental_after_known',f'TURN {stone[0]},{stone[1]}');decision(q,QUIET[:6]+[p,stone],1,1,8,1)
            state(w,'incremental_history',1,1,9)
            # Wrong counts, reversed chronology, duplicate, terminal and out-of-bounds; commit must not occur.
            bad={'duplicate':[(7,7),(7,7)],'outside':[(16,5)],'terminal_history':WIN+[(7,7)],'after_win':WIN+[(7,7),(12,9)]}
            for k,h in bad.items():expect(w.q('reject_'+k,setup(h)),'ERROR .*');state(w,'unchanged_'+k,1,1,9)
            expect(w.q('reject_wrong_counts','YXHISTORYBOARD\n7,7,2\nDONE'),'ERROR .*');state(w,'unchanged_counts',1,1,9)
            expect(w.q('reject_wrong_start',setup(QUIET,order=[1,0,2,3,4,5,6,7])),'ERROR .*');state(w,'unchanged_alternation',1,1,9)
            expect(w.q('old_occupied_stone_still_there','TURN 7,7'),'ERROR .*');state(w,'unchanged_occupancy',1,1,9)
            for k,h,branch in [('win',WIN,'immediate_win'),('block',BLOCK,'forced_block'),('odd_white_to_win',BLOCK+[(0,11)],'immediate_win')]:
                q=w.q(k,setup(h));decision(q,h,1,1,len(h),1,branch,square=(7,7))
            for rule in (1,4,9):
                q=w.q('foreign_rule_'+str(rule),f'INFO rule {rule}\n'+setup(QUIET));expect(q,'ERROR chronological command requires ordinary Freestyle 15')
            q=w.q('standard_regular_board','INFO rule 1\n'+setup(QUIET,'BOARD'));decision(q,QUIET,1,0,0,0)
            expect(w.q('wrong_size','START 13'),'OK');expect(w.q('reject_wrong_size','INFO rule 0\n'+setup(QUIET)),'ERROR chronological command requires ordinary Freestyle 15')
        finally:w.close()
    turns=[q for q in w.rows if re.fullmatch(r'\d+,\d+',q['reply'])];worst=max(q['wall_ns'] for q in turns);late=[q['case'] for q in turns if q['wall_ns']>250_000_000]
    return dict(scope='synthetic protocol/setup-only, no games or blinded positions',binary=SHA,model=MODEL,coefficients=COEF,numeric_coefficients_verified=len(a),
                cpu_affinity=[cpu],nominal_ms=250,scored_games=0,decision_probes=len(turns),observed_above_nominal=late,max_observed_wall_ns=worst,
                recorded_wire_replies=w.rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--engine',type=Path,required=True);p.add_argument('--model',type=Path,required=True);p.add_argument('--coefficients',type=Path,required=True);p.add_argument('--cpu',type=int,required=True);a=p.parse_args()
    print(json.dumps(run(a.engine,a.model,a.coefficients,a.cpu),indent=2))
