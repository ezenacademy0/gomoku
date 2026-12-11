"""Run from repo root, pass preexisting pbrain executables as positional arguments."""
import json,sys,hashlib,re,subprocess,os
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tools'))
from match import req,Brain
import audit_standard_vcf as v
frozen=Path(__file__).with_name('holdout.json').read_bytes()
assert hashlib.sha256(frozen).hexdigest()=='7ea3ec9842dbe7399609aa04c1d62e25538946f46986f9b67a696326a95b54d6'
def query(e,f):
 b=Brain([str(e)],str(e.parent))
 try:
  assert req(b,'START 15',5000)[0]=='OK'
  b.send('INFO rule 1');b.send('INFO timeout_turn 200');assert 'name=' in req(b,'ABOUT',5000)[0]
  text,t=req(b,'\n'.join(['BOARD']+[f'{x},{y},{n}' for n,src in [(1,f['own']),(2,f['op'])] for x,y in src]+['DONE']),200)
  if not re.fullmatch(r'\d+,\d+',text):raise ValueError(text)
  return list(map(int,text.split(','))),t
 finally:b.close()
def classify(f,point,only_named=False):
 a=sum(v.from_xy(p) for p in f['op']);pr=sum(v.from_xy(p) for p in f['own']);m=v.from_xy(point)
 if m&(a|pr):raise ValueError('nonempty!')
 d=pr|m
 if v.ray_win(d,m):return 'own_exact_five',None
 dire=v.shortest(a,d,7)
 if dire:v.verify(a,d,dire);return 'direct_refutation',v.encode(dire)
 cand=[v.from_xy(f['intersection'])] if only_named else list(v.members(v.FULL&~(a|d)))
 for q in cand:
  if (q&(a|d) or v.ray_win(a|q,q) or v.direct(a|q,d) or v.direct(d,a|q)):continue
  checked=0
  for w in v.members(v.FULL&~(a|d|q)):
   if v.ray_win(d|w,w):break
   line=v.solve(a|q,d|w,7)
   if not line:break
   v.verify(a|q,d|w,line);checked+=1
  else:
   if checked:return 'quiet_refutation',{'setup':v.xy(q),'all_defenses':checked}
 return 'unrefuted_in_tested_family',None
ret=[]
for f in json.loads(frozen):
 row={'fixture':f['id'],'results':[]};ret.append(row)
 # Named setup against a quiet distant tempo. This control is not an engine move.
 row['tempo_control']=classify(f,[14,14],True)
 for e in map(Path,sys.argv[1:]):
  m,t=query(e.resolve(),f)
  label,evidence=classify(f,m)
  row['results'].append({'sha':hashlib.sha256(e.read_bytes()).hexdigest(),'choice':m,'ns':t,'label':label,'evidence':evidence})
 print(f['id'],row,file=sys.stderr,flush=True)
print(json.dumps(ret,indent=2))
