"""One fresh native process per admitted diagram; reset and replay the same valid sequence per arm, single-shot."""
import hashlib,json,os,select,subprocess,sys,tempfile,time,re
from pathlib import Path
from verify import validate
ELF='6c756081b4ae91e6a3f24d7e3f516442ed69de25b95bd969ac65d549184dc35c'
def offer(p,s):p.stdin.write(s.encode());p.stdin.flush()
def line(p,start,dt):
    b=bytearray();end=start+dt
    while b'\n' not in b:
        timeout=end-time.monotonic()
        if timeout<=0 or not select.select([p.stdout],[],[],max(0,timeout))[0]:return None
        x=os.read(p.stdout.fileno(),4096)
        if not x:return None
        b+=x
    if time.monotonic()>end:return None
    if b.count(b'\n')!=1:raise RuntimeError('extra output')
    return b.decode().strip()
def ask(p,s,dt):
    t=time.monotonic();offer(p,s);a=line(p,t,dt)
    return a,(time.monotonic()-t)*1000
def pair(binary,key,row,order):
    results=[];h=row['moves'];labels={v[0]:v[1] for v in row['actions']}
    packet='YXHISTORYBOARD\n'+''.join(f'{m%15},{m//15},{1+j%2}\n'for j,m in enumerate(h))+'DONE\n'
    env={'GOMOKU_HUMAN_STATS':'1','LANG':'C','TZ':'UTC'}
    with tempfile.TemporaryFile() as log:
        p=subprocess.Popen([str(binary.resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,env=env,bufsize=0)
        try:
            for j,mode in enumerate(order):
                row_out={'mode':mode,'history_packet_sha256':hashlib.sha256(packet.encode()).hexdigest()};results.append(row_out)
                a,t=ask(p,'START 15\n'if j==0 else 'RESTART\n',1);assert a=='OK'
                a,t=ask(p,f'INFO rule 0\nINFO timeout_turn 250\nINFO thread_num 1\nINFO human_order {mode}\nYXHUMANORDERINFO\n',1)
                row_out['profile']=a
                assert a==f'HUMAN_ORDER v1 requested={mode} trusted=1 stones=0'
                end=log.seek(0,os.SEEK_END); a,t=ask(p,packet,.250);row_out.update(response=a,milliseconds=t)
                if a is None:row_out.update(status='TIMEOUT',grade=None);break
                body=os.pread(log.fileno(),log.seek(0,os.SEEK_END)-end,end).decode().splitlines();row_out['stderr']=body
                assert body[0]==f'HUMANSESSION enabled={mode} trusted=1 size={len(h)} active={mode}'
                if mode:
                    assert len(body)==2;patt=r'HUMAN1 gate=(\w+) eligible=(\d+) core=(\d+) promoted=(\d+) extra=(\d+) chosen_extra=(\d+)'
                    m=re.fullmatch(patt,body[1]);assert m
                    gate=m.group(1);assert gate in ('applied','immediate_win','forced_block','own_vcf','no_vetted','not_screened','clock')
                    row_out['gate']=gate
                    if gate=='applied':assert int(m.group(2))>0 and 0<=int(m.group(5))<=2
                else:assert len(body)==1
                assert re.fullmatch(r'\d+,\d+',a)
                x,y=map(int,a.split(','));cell=15*y+x;assert 0<=x<15 and 0<=y<15 and cell in labels
                if key=='C' and mode:assert gate=='immediate_win'
                row_out.update(status='OK',cell=cell,grade=labels[cell])
            if len(results)==1:results.append({'mode':order[1],'status':'NOT_RUN_AFTER_FAILURE','grade':None})
        except Exception as exc:results[-1].update(status='PROTOCOL_OR_INSTRUMENTATION_FAILURE',error=repr(exc))
        finally:
            if p.poll() is None:
                try:offer(p,'END\n');p.wait(timeout=.5)
                except Exception:p.kill();p.wait()
    return results
if __name__=='__main__':
    binary,data,target=map(Path,sys.argv[1:]);assert not target.exists() and hashlib.sha256(binary.read_bytes()).hexdigest()==ELF
    oracle=validate(data);slots=[];j=0
    for key,row,rej in json.loads(data.read_bytes()):
        if row:
            order=[0,1] if j%2==0 else [1,0];slots.append({'id':key,'order':order,'runs':pair(binary,key,row,order)});j+=1
        else:slots.append({'id':key,'status':'INELIGIBLE','fixed_reasons':rej})
    doc={'binary_sha256':ELF,'config':'same process per board, new START then RESTART; single-thread 250ms elapsed incl chronological packet, no repeats','data_sha256':hashlib.sha256(data.read_bytes()).hexdigest(),'independent_oracle':oracle,'slots':slots}
    target.write_text(json.dumps(doc,indent=2)+'\n');print(target.read_text())
