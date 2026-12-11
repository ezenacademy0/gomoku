"""Build the two reviewed candidate opening policies for the local platform (no downloads)."""
import argparse,hashlib,json,os,shlex,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CLASSIC='analysis/rif-policy/rif_actor.cpp'
VARIANT='analysis/renju-declarations/variant_actor.cpp'
PINS={CLASSIC:'7766c8449a99313e84c5524f3da0c667571b75d9457fa64a29928460c3136d7e',
      VARIANT:'3ab540f01df10550bb71ae2ecf1257a0f2885c3dbff7a342f14c8b6d7f7e8156'}
SUFFIX='.exe' if os.name=='nt' else ''
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def source_digest(path):return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n",b"\n")).hexdigest()
def build(out,cxx):
    # Same source boundary as the reviewed analysis/renju-declarations/build.py.
    for src,want in PINS.items():
        if source_digest(ROOT/src)!=want:raise ValueError('unreviewed opening actor source: '+src)
    out.mkdir(mode=0o755,parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        t=Path(temp);prefix,mark,_=(ROOT/CLASSIC).read_bytes().partition(b'int main(int argc,char**argv){')
        if not mark:raise ValueError('missing classic CLI boundary')
        (t/'classic_core.hpp').write_bytes(prefix)
        cc=[cxx] if Path(cxx).is_file() else shlex.split(cxx)
        bins={}
        for name,source in [('rif-actor',CLASSIC),('declaration-actor',VARIANT)]:
            bn=name+SUFFIX
            if Path(cc[-1]).stem.lower() in ('cl','clang-cl'):
                flags=['/nologo','/std:c++17','/EHsc','/O2','/MT','/utf-8','/permissive-','/I'+str(t),str(ROOT/source),'/Fe'+str(t/bn)]
            else:flags=['-O3','-std=c++17','-Wall','-Wextra','-Werror','-I'+str(t),str(ROOT/source),'-o',str(t/bn)]
            subprocess.run([*cc,*flags],check=True,cwd=t)
            bins[name]=digest(t/bn)
        m={'schema':1,'sources':PINS,'binary_sha256':bins}
        (t/'actors.json').write_text(json.dumps(m,indent=2)+'\n',encoding='utf-8')
        for n in bins:(t/(n+SUFFIX)).replace(out/(n+SUFFIX))
        (t/'actors.json').replace(out/'actors.json')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cxx',default='c++');p.add_argument('--output',type=Path,default=ROOT/'build/opening-actors')
    a=p.parse_args();build(a.output.resolve(),a.cxx)
