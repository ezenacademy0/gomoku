"""Bounded Linux pipe recorder. Entire transaction stays in RAM until the caller returns to durable storage."""
from __future__ import annotations
import base64,collections,hashlib,os,re,select,time
from rapfi_wire_sync import NS
import formal_setup_gate_v2 as gate
from formal_standard_series import AP,BP
now=time.monotonic_ns
MAX_BYTES=2<<20;MAX_CHUNKS=8192;MAX_SENDS=128;MAX_LINE=65536
XY=re.compile(r'(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])')
def need(v,why):
    if not v:raise ValueError(why)
def b64(b):return base64.b64encode(b).decode('ascii')
def unb64(s):return base64.b64decode(s,validate=True)
def new_window(phase):
    return dict(phase=phase,rx=[],tx=[],start_ns=now(),raw_bytes=0,terminal=None,finish_ns=None)
class BufferedWire:
    def __init__(self,proc,side):
        self.proc=proc;self.side=side
        self.inp=proc.stdin.fileno();self.out=proc.stdout.fileno()
        os.set_blocking(self.inp,False);os.set_blocking(self.out,False)
        self.buf=bytearray();self.pending=collections.deque()
    def send(self,cmd,end,w):
        data=(cmd+'\n').encode('ascii');need(len(w['tx'])<MAX_SENDS,'send record cap')
        rec=dict(command=cmd,start=now(),finish=None,bytes=0);w['tx'].append(rec)
        while rec['bytes']<len(data):
            rem=end-now();need(rem>0 and select.select([],[self.inp],[],rem/1e9)[1],'write deadline')
            try:k=os.write(self.inp,memoryview(data)[rec['bytes']:])
            except BlockingIOError:continue
            need(k>0,'closed input');rec['bytes']+=k
        rec['finish']=now()
    def read_once(self,end,w):
        rem=end-now()
        if rem<=0 or not select.select([self.out],[],[],rem/1e9)[0]:return False
        # Never issue an unlimited read. Account for all bytes actually removed from the pipe.
        need(w['raw_bytes']<MAX_BYTES and len(w['rx'])<MAX_CHUNKS,'capture cap')
        try:b=os.read(self.out,min(8192,MAX_BYTES-w['raw_bytes']))
        except BlockingIOError:return True
        at=now();w['rx'].append([at,b]);w['raw_bytes']+=len(b)
        need(bool(b),'closed stdout')
        self.buf.extend(b)
        while True:
            pos=self.buf.find(b'\n')
            if pos<0:break
            need(pos<=MAX_LINE,'line cap')
            raw=bytes(self.buf[:pos]);del self.buf[:pos+1]
            self.pending.append((at,raw))
        need(len(self.buf)<=MAX_LINE,'line cap');return True
    def line(self,end,w):
        while now()<end:
            if self.pending:
                at,raw=self.pending.popleft()
                return at,raw.decode('utf8','strict').strip()
            if not self.read_once(end,w):break
        return None
    def filtered(self,end,w):
        while now()<end:
            v=self.line(end,w)
            if v is None:return None
            _,s=v
            if not s:continue
            if re.fullmatch(gate.HASH,s):return v
            if s.startswith(('MESSAGE ','DEBUG ','SUGGEST ')):
                need(gate.safe_detail(s) if not s.startswith('SUGGEST ') else not any(x in s.lower() for x in ('failed','fallback','error')),'engine indicated failure')
                continue
            return v
        return None
    def fence(self,end,w):
        if self.side=='candidate':
            self.send('ABOUT',end,w);v=self.filtered(end,w);need(v and v[1]==AP,'candidate fence failed')
            return dict(about_sent=1,about_seen=1,reply=v[1],marker=None,marker_read_ns=v[0])
        sent=seen=0
        while now()<end:
            self.send('ABOUT',end,w);sent+=1
            v=self.filtered(min(end,now()+25*NS),w)
            if not v:continue
            need(v[1]==BP,'Rapfi identity unexpected');seen+=1;break
        need(seen,'Rapfi identity deadline');self.send('YXSHOWHASHUSAGE',end,w)
        while now()<end:
            v=self.filtered(end,w);need(v,'Rapfi marker deadline')
            if v[1]==BP:
                seen+=1;need(seen<=sent,'duplicate identity');continue
            need(re.fullmatch(gate.HASH,v[1]),'bad Rapfi marker');return dict(about_sent=sent,about_seen=seen,reply=BP,marker=v[1],marker_read_ns=v[0])
        raise ValueError('Rapfi marker deadline')
    def move(self,cmd,hard_ms):
        """No disk I/O, logger, callback, fsync or encoding-to-disk in this time window. No repeat decision."""
        w=new_window('move');w.update(pre=None,post=None,coordinate=None,coordinate_read_ns=None,decision_issued=False)
        end=w['start_ns']+hard_ms*NS
        try:
            need(not self.buf and not self.pending,'pending data before move')
            w['pre']=self.fence(end,w);self.send(cmd,end,w);w['decision_issued']=True
            coord=self.filtered(end,w);need(coord and XY.fullmatch(coord[1]),'no accepted coordinate by deadline')
            w['coordinate_read_ns'],w['coordinate']=coord;w['post']=self.fence(end,w)
            need(not self.buf and not self.pending,'pending data after post-fence')
            w['finish_ns']=now();need(w['finish_ns']<=end,'hard deadline after post-fence');w['terminal']='ok'
        except (ValueError,OSError,UnicodeError) as ex:
            w['finish_ns']=now();w['terminal']='fault';w['reason']=str(ex) if type(ex) is ValueError else type(ex).__name__
        return w
def pack(w):
    return {**w,'rx':[[n,b64(b)] for n,b in w['rx']]}
def wire_lines(w,errors="strict"):
    """Return complete text lines and their actual last-byte host-read timestamp (not engine emission)."""
    partial=b'';out=[];prev=w['start_ns'];size=0
    for item in w['rx']:
        need(isinstance(item,list) and len(item)==2,'bad chunk');ts,b=item[0],unb64(item[1])
        need(type(ts) is int and prev<=ts<=w['finish_ns'] and len(b)<=8192,'bad host-read chronology')
        prev=ts;size+=len(b);q=(partial+b).split(b'\n');partial=q.pop()
        for v in q:out.append((ts,v.decode('utf8',errors).strip()))
    need(size==w['raw_bytes'] and size<=MAX_BYTES and len(w['rx'])<=MAX_CHUNKS,'byte count')
    return out,partial
def replay_move(w,cmd,ms,side):
    need(w['phase']=='move' and type(w['start_ns']) is int and w['start_ns']<=w['finish_ns'] and len(w['tx'])<=MAX_SENDS,'bad transaction')
    lines,tail=wire_lines(w,errors='strict' if w['terminal']=='ok' else 'replace');tx=w['tx'];prev=w['start_ns']
    for t in tx:
        need(prev<=t['start']<=w['finish_ns'] and t['command'] in ('ABOUT','YXSHOWHASHUSAGE',cmd) and 0<=t['bytes']<=len((t['command']+'\n').encode('ascii')),'unknown transmit')
        if t['finish'] is not None:need(t['start']<=t['finish']<=w['finish_ns'],'send time');prev=t['finish']
    commands=[t['command'] for t in tx];need(commands.count(cmd)<=1,'multiple decisions')
    if w['terminal']!='ok':
        need(w['terminal']=='fault' and isinstance(w.get('reason'),str),'unknown wire terminal');return
    need(w['finish_ns']<=w['start_ns']+ms*NS and not tail and w['decision_issued'] is True and commands.count(cmd)==1 and all(t['finish'] is not None and t['bytes']==len((t['command']+'\n').encode('ascii')) for t in tx),'late or incomplete success')
    audible=[]
    for ts,s in lines:
        if not s:continue
        if re.fullmatch(gate.HASH,s):audible.append((ts,s));continue
        if s.startswith(('MESSAGE ','DEBUG ','SUGGEST ')):
            need(gate.safe_detail(s) if not s.startswith('SUGGEST ') else not any(x in s.lower() for x in ('failed','fallback','error')),'recorded diagnostic failure');continue
        audible.append((ts,s))
    exp=[];sends=[];ci=commands.index(cmd)
    for phase,f in (('pre',w['pre']),('post',w['post'])):
        need(type(f['about_sent']) is int and type(f['about_seen']) is int and 1<=f['about_seen']<=f['about_sent'],'wrong identity counts')
        ident=AP if side=='candidate' else BP;need(f['reply']==ident,'wrong identity');sends+=['ABOUT']*f['about_sent'];exp += [ident]*f['about_seen']
        if side=='rapfi':
            need(re.fullmatch(gate.HASH,f['marker'] or ''),'wrong queue marker');exp.append(f['marker']);sends.append('YXSHOWHASHUSAGE')
        else:need(f['about_sent']==f['about_seen']==1 and f['marker'] is None,'wrong candidate fence')
        need(len(audible)>=len(exp) and audible[len(exp)-1][0]==f['marker_read_ns'],'unmatched raw marker timestamp')
        if phase=='pre':
            need(w['pre']['marker_read_ns']<=tx[ci]['start']<=tx[ci]['finish']<=w['coordinate_read_ns'] and XY.fullmatch(w['coordinate']),'coordinate issued/reply times')
            exp.append(w['coordinate']);sends.append(cmd)
            need(audible[len(exp)-1]==(w['coordinate_read_ns'],w['coordinate']),'raw coordinate mismatch')
        else:need(w['coordinate_read_ns']<=tx[ci+1]['start']<=f['marker_read_ns'],'post-fence ordering')
    need(commands==sends and [p[1] for p in audible]==exp and tx[0]['finish']<=w['pre']['marker_read_ns'],'extra, missing or reordered wire evidence')
