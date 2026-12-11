"""Compile against the pinned candidate's reusable window geometry/score portion."""
import hashlib,subprocess,sys,tempfile
from pathlib import Path
src=Path('analysis/rif-policy/rif_actor.cpp').read_bytes()
if hashlib.sha256(src).hexdigest()!='7766c8449a99313e84c5524f3da0c667571b75d9457fa64a29928460c3136d7e':raise ValueError('changed Classic source; revalidate the shared geometry first')
with tempfile.TemporaryDirectory() as tmp:
 prefix,mark,_=src.partition(b'int main(int argc,char**argv){')
 if not mark:raise ValueError('missing boundary before original CLI')
 Path(tmp,'classic_core.hpp').write_bytes(prefix)
 subprocess.run(['c++','-std=c++17','-O3','-Wall','-Wextra','-Werror','-I'+tmp,str(Path(__file__).with_name('variant_actor.cpp')),'-o',sys.argv[1]],check=True)
