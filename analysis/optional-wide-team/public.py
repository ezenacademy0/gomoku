"""No match, no strength/timing claims. Affinity required; never expand it."""
import subprocess,sys,os,json,resource,hashlib
from pathlib import Path
here=Path(__file__).resolve().parent
def digest(x):return hashlib.sha256(Path(x).read_bytes()).hexdigest()
def main():
 p,s,probe=(Path(v).resolve() for v in sys.argv[1:4])
 aff=sorted(os.sched_getaffinity(0));assert set(aff)<={2,7,8}
 def cap(n):return lambda:resource.setrlimit(resource.RLIMIT_AS,(n<<20,n<<20))
 info={}
 for asmb in (None,128,256,1024):
    z=list(map(int,subprocess.check_output([probe],text=True,preexec_fn=cap(asmb) if asmb else None).split()))
    n,quota,cgmem,mem,vm,stack,potential=z
    assert n==len(aff) and 0<mem and stack>0 and potential<=len(aff)
    if asmb is not None:assert 0<vm<asmb<<20
    info[str(asmb)]=z
 assert info['128'][4]<info['256'][4]<info['1024'][4]
 cases=[('unrequested',[],1),('2',['INFO thread_num 2'],2),('3',['INFO thread_num 3'],3),('4',['INFO thread_num 4'],3),('6',['INFO thread_num 6'],3),('9',['INFO thread_num 9'],3),('999',['INFO thread_num 999'],3),('invalid',['INFO thread_num 9 x'],1),('negative',['INFO thread_num -3'],1),('overflow',['INFO thread_num 9999999999999999999999999'],1),('short-left',['INFO thread_num 9','INFO time_left 100'],1),('short-turn',['INFO thread_num 9','INFO timeout_turn 199'],1),('renju',['INFO thread_num 9','INFO rule 4'],1),('pro',['INFO thread_num 9','INFO opening pro'],1),('swap',['INFO thread_num 9','SWAP2BOARD','DONE'],1),('deep-explicit',['INFO deep_search 1','INFO thread_num 9'],3)]
 out={'host_rows_columns':['affinity','v2_cpu','v2_mem_headroom','host_mem_available','rlimit_as_minus_vmsize','thread_stack_guard','profile_potential'],'host_by_AS_MiB':info,'affinity':aff,'executables':{'stock':digest(s),'wide':digest(p)},'cases':[]}
 for name,option,mx in cases:
    cmd='\n'.join(['START 15','INFO rule 1','INFO timeout_turn 20000',*option,'YXSEARCHPROFILE','END',''])
    x=[subprocess.check_output([b],input=cmd,text=True,timeout=3).splitlines() for b in (s,p)]
    assert x[0]==x[1];pr=x[1][-1];d=dict(v.split('=') for v in pr.split()[2:])
    assert int(d['team_limit'])==min(mx,len(aff));out['cases'].append([name,pr])
 print(json.dumps(out,indent=2))
if __name__=='__main__':main()
