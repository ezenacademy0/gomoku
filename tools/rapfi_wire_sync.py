"""Fail-closed FIFO transport for the pinned native Rapfi (not a scoring harness)."""
import hashlib,os,re,select,time
now=time.monotonic_ns
NS=1_000_000
class WireError(ValueError):pass
def need(c,msg):
    if not c:raise WireError(msg)
class Wire:
    def __init__(self,brain,log=lambda _:None):
        self.b=brain;self.log=log;self.identity=None;self.broken=False
        os.set_blocking(brain.p.stdin.fileno(),False)
    def send(self,cmd,end):
        data=memoryview((cmd+'\n').encode('ascii'));fd=self.b.p.stdin.fileno()
        while data:
            rem=(end-now())/1e9
            need(rem>0 and select.select([],[fd],[],max(0,rem))[1],'command write timeout')
            try:n=os.write(fd,data)
            except BlockingIOError:continue
            need(n>0,'closed command pipe');data=data[n:]
    def line(self,end):
        while now()<end:
            pos=self.b.buf.find(b'\n')
            if pos>=0:
                raw=bytes(self.b.buf[:pos]);del self.b.buf[:pos+1]
                return raw.decode('utf8','strict').strip()
            need(len(self.b.buf)<2**16,'line too long')
            s=self.b.sel.select(max(0,(end-now())/1e9))
            if not s:break
            chunk=os.read(self.b.p.stdout.fileno(),4096);need(chunk,'closed response pipe');self.b.buf.extend(chunk)
        return None
    def get(self,end):
        while now()<end:
            x=self.line(end)
            if x is None:return None
            if not x:continue
            if x.startswith('MESSAGE Transposition table full:'):return x
            if x.split(None,1)[0] in ('MESSAGE','DEBUG','SUGGEST'):
                self.log(dict(kind='info',text=x))
                need(not any(w in x.lower() for w in ('failed','fallback','cannot load','unable to load')),'engine warning');continue
            return x
        return None
    def identity_line(self,s):
        if not s or not s.startswith('name="Rapfi"'):return False
        if self.identity is None:self.identity=s
        return self.identity==s
    def ready(self,end):
        # Only idempotent single-token ABOUT may be retried. The next, different
        # marker fences ALL queued probes because stdin/stdout are FIFO.
        sent=seen=0
        while now()<end:
            self.send('ABOUT',end);sent+=1
            s=self.get(min(end,now()+5*NS))
            if s is None:continue
            need(self.identity_line(s),'stale/unexpected response before readiness: '+s)
            seen+=1;break
        need(seen>0,'no acknowledged idle identity')
        self.send('YXSHOWHASHUSAGE',end)
        while now()<end:
            s=self.get(end);need(s is not None,'missing read-only queue fence')
            if self.identity_line(s):
                seen+=1;need(seen<=sent,'unmatched duplicate identity');continue
            need(re.fullmatch(r'MESSAGE Transposition table full: (?:[0-9]{1,2}|100)\.[0-9]%',s),'wrong queue fence: '+s)
            self.log(dict(kind='ready',sent=sent,seen=seen,hashusage=s));return
        raise WireError('readiness deadline expired')
    def transaction(self,move,wall_ms=500,configure='',restore='',reserve_ms=45):
        """Send a position decision exactly once. On ANY anomaly discard process."""
        need(not self.broken,'wire permanently invalid after failure')
        lo=now();end=lo+wall_ms*NS;issued=False
        try:
            self.ready(end)
            # Allocate only remaining time, reserving measurable transport+postfence
            # time. No command below gets a new deadline or a second decision.
            engine_ms=(end-now())//NS-reserve_ms
            need(engine_ms>=1,'no decision budget left')
            self.send(f'INFO timeout_turn {engine_ms}'+('\n'+configure if configure else '')+'\n'+move,end);issued=True
            value=self.get(end);need(value is not None and re.fullmatch(r'(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])',value),'invalid move: '+str(value))
            self.ready(end) # accepts no stale coordinates or extraneous replies
            if restore:
                self.send(restore+'\nABOUT',end);s=self.get(end)
                need(self.identity_line(s),'mask cleanup acknowledgement failed')
            hi=now();need(hi<=end,'whole transaction deadline exceeded')
            rec=dict(kind='decision',command=move,digest=hashlib.sha256(move.encode()).hexdigest(),answer=value,
                wall_limit_ms=wall_ms,engine_limit_ms=engine_ms,total_ns=hi-lo,issued_once=True,
                configuration=configure,restoration=restore)
            self.log(rec);return tuple(map(int,value.split(','))),rec
        except BaseException:
            self.broken=True;self.log(dict(kind='invalid',issued=issued,total_ns=now()-lo));raise
