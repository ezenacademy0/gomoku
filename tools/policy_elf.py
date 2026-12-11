"""Closed transitive ELF tree of the private static-policy experiment. No ldd or target execution."""
import hashlib,os,re,subprocess
from pathlib import Path

A='24680073922049be5b5733e3146ef7350c75484639537b428a05c881bf74afad'
B='915a3e3adbc5865287a0c0a690c581fca1435d4eaeb0d53ce03816faa25b6cc6'
HELPER='4bdaeb593f0cbe7bdc18ba007a1fff5e4bb574a6f39b5ccc847aec474013a567'
SYSTEM={'ld-linux-x86-64.so.2':'8642358c60bdf4579911381070c69cc7b1a447809b73d483ce799c4421609d21',
'liblz4.so.1':'67bf8b84af77e962e09be661944f7c61393c4806746734e36db9fbdaebc1de36',
'libxxhash.so.0':'7dd49b353facbee50c371d0559ce29db5afee5ac33249ca5c7068420fb642762',
'libstdc++.so.6':'972bb2a18b71140dab0240f8a1f68ab3fb1d56bcd4c4f824a91b70888faf5a00',
'libgcc_s.so.1':'30c61ab012a4241bed033725a09b61f5fdd3bb7df95ee852d0b096520524c7af',
'libc.so.6':'cc7377e8816cefadbb4ee083f5387f67a4a883d90bc273160842a6ac075af662',
'libm.so.6':'6d567d53e895273ca14a1f9dc164fc6c8d39aed2f60aa46a733c2784228915f3'}
READELF='4a387d80a70e6e97ef940a666fab59d5c38e7cf19ff907192fa983cb8505a7de'
def need(value,msg):
    if not value:raise ValueError(msg)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def expected(role):
    return sorted([A,HELPER,*SYSTEM.values()] if role=='A' else
                  [B,*(h for n,h in SYSTEM.items() if n not in ('libxxhash.so.0','liblz4.so.1'))])
def closure(exe,helper,role):
    tool=Path('/usr/bin/readelf')
    need(sha(tool)==READELF,'readelf tool changed')
    names={'engine':(exe,A if role=='A' else B),'static-policy':(helper,HELPER),
           **{n:(Path('/usr/lib/x86_64-linux-gnu')/n,h) for n,h in SYSTEM.items()}}
    todo=['engine']+(['static-policy'] if role=='A' else []);out={}
    while todo:
        name=todo.pop()
        if name in out:continue
        need(name in names,'unexpected transitive ELF dependency')
        p,h=names[name];need(sha(p)==h,'transitive runtime fingerprint changed')
        data=subprocess.check_output([str(tool),'-W','-d','-l',str(p)],text=True,env={'LANG':'C','LC_ALL':'C'})
        need(not re.search(r'\((RPATH|RUNPATH|AUDIT|DEPAUDIT|FILTER|AUXILIARY)\)',data),'unexpected ELF loader directive')
        edges=re.findall(r'\(NEEDED\)\s+Shared library: \[([^\]]+)\]',data)
        interp=re.findall(r'Requesting program interpreter: ([^\]]+)',data)
        need(not interp or interp==['/lib64/ld-linux-x86-64.so.2'],'unexpected dynamic interpreter')
        if interp:edges.append('ld-linux-x86-64.so.2')
        need(all(n in SYSTEM for n in edges),'unexpected transitive system object')
        out[name]={'sha256':h,'requires':sorted(set(edges))};todo.extend(edges)
    need(sorted(v['sha256'] for v in out.values())==expected(role),'incomplete ELF dependency closure')
    return out
def mapped(pid,role):
    paths=set();kernel=set()
    for row in Path('/proc',str(pid),'maps').read_text().splitlines():
        v=row.split(None,5)
        if 'x' not in v[1]:continue
        need(len(v)==6,'anonymous executable mapping')
        if v[5].startswith('/'):paths.add(Path(v[5]))
        else:kernel.add(v[5])
    need(kernel=={'[vdso]'} and os.sched_getaffinity(pid)=={3},'unexpected executable mapping type or CPU affinity')
    got=sorted(sha(p) for p in paths);need(got==expected(role),'actual executable mappings differ from transitive pins')
    return got
