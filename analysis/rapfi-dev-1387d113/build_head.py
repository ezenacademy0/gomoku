"""Local Linux x86_64/GCC14 protocol build of unmodified Rapfi at a fixed Git Merkle tree.
Point SRC to its unmodified full source archive content and OUT to a fresh scratch directory.
No network calls. No external files, weights, or binaries distributed with this recipe.
"""
import hashlib, os, re, subprocess, sys
from pathlib import Path
src=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
commit='1387d11312190ec66665d361ff07a7c70221b78a'
tree='3be7dcee9a5fad9236e72b24299a5c3c56615207'
links={'Gomocalc':'7710eddd34a8761fb183fb77b1bc685cdda1619c','Networks':'7eeb19b55219a48138756293f92211a1539bab4d','Trainer':'3641196344856432c599d1c59e314e345dc7d1dd'}
def gh(typ,data):
    return hashlib.sha1(typ+b' '+str(len(data)).encode()+b'\0'+data).digest()
def verify(d):
    entries=[]
    for p in d.iterdir():
        n=os.fsencode(p.name)
        if d==src and p.name=='.git': continue
        if d==src and p.name in links:
            assert p.is_dir() and not p.is_symlink()
            mode='160000'; b=bytes.fromhex(links[p.name])
        elif p.is_symlink():
            mode='120000'; b=gh(b'blob',os.fsencode(os.readlink(p)))
        elif p.is_dir(): mode='40000'; b=verify(p)
        elif p.is_file():
            mode='100755' if p.stat().st_mode & 0o111 else '100644'; b=gh(b'blob',p.read_bytes())
        else: raise ValueError(p)
        entries.append((n+(b'/' if mode=='40000' else b''),mode.encode()+b' '+n+b'\0'+b))
    return gh(b'tree',b''.join(v for k,v in sorted(entries)))
if verify(src).hex()!=tree: raise ValueError('full upstream Git tree mismatch')
print('VERIFIED',commit,tree,flush=True)
os.chdir(src/'Rapfi')
if out.exists(): raise FileExistsError(out)
out.mkdir()
# NO_COMMAND_MODULES=ON disables standalone data collection/training tools; NOT the
# piskvork protocol and NOT threading. NO_MULTI_THREADING=OFF. CMake default LTO=OFF.
cxx=['/usr/bin/g++-14','-std=gnu++17','-O3','-DNDEBUG','-DMULTI_THREADING',
     '-DUSE_SSE','-DUSE_AVX2','-DUSE_AVX512','-DUSE_BMI2','-DUSE_VNNI',
     '-ffp-contract=off','-mavx512f','-mavx512dq','-mavx512bw','-mavx512vnni','-mavx512vl','-mbmi2']
incs=['-Iexternal/'+i+'/include' for i in ['cpptoml','cxxopts','lz4','simde']]
core=re.search(r'^set\(CORE_SOURCES\s+(.*?)\)',Path('CMakeLists.txt').read_text(),re.M|re.S).group(1).split()
if len(core)!=42 or any(not p.endswith('.cpp') for p in core): raise ValueError(core)
def run(args):
    print('+',' '.join(map(str,args)),flush=True); subprocess.run(args,check=True)
objects=[]
for f in ['external/lz4/src/lz4_all.c','external/lz4/src/xxhash.c',*core]:
    obj=out/(f.replace('/','_')+'.o')
    cc=(['/usr/bin/gcc-14','-O3','-DNDEBUG'] if f.endswith('.c') else cxx)
    run([*cc,*incs,'-c',f,'-o',obj]); objects.append(obj)
bin=out/'pbrain-rapfi'
run(['/usr/bin/g++-14','-O3',*objects,'-lpthread','-latomic','-o',bin])
print('BINARY_SHA256',hashlib.sha256(bin.read_bytes()).hexdigest(),flush=True)
