"""Verify on-disk weights, then take exactly one static Standard snapshot; never make a move."""
import hashlib, json, re, subprocess, sys
from pathlib import Path
bin=Path(sys.argv[1]).resolve()
run=Path(sys.argv[2]).resolve()
files={
'config.toml':('c7ef3facb3fa25394b24726270e656bf86cc4ca0','32b9180c91247541d399ceef62906d5ffeb48e34eb5f261612987633820d5d3c'),
'model210901.bin':('c244f527544e18b1efb1958b5c064122b8b9041c','b3425ab5dbb73b25aad6f1c816e4700438c1fca265bf7a9c42aa3c2c006444af'),
'mix9svqfreestyle_bsmix.bin.lz4':('af04ad2bbb1d95aa5721921627294ef30fdbb0b2','6bc0d1b0ff8e1d857f7f412923cd458f38f1a435087c91ae71fec3676c23ef62'),
'mix9svqstandard_bs15.bin.lz4':('2be689a99baa98c3dc9a95d3211c5c0bb54ee11d','84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d'),
'mix9svqrenju_bs15_black.bin.lz4':('cf62d3ce5d31fa8e2a516ee06752b39314670a3f','7ab8c974c30da07717ce6a504616a62ac8c981500503f0ced0fadefd3f46c5ec'),
'mix9svqrenju_bs15_white.bin.lz4':('e90bde41d7d4d4d77d86e033c1c633ff9ce1bbbd','a31f318518d3b5630489054d9eb013fd5353c553999640c2bcfd8d95e6fe4e4e')}
for name,(gitsha,sha256) in files.items():
    data=(run/name).read_bytes()
    if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=gitsha or hashlib.sha256(data).hexdigest()!=sha256:
        raise ValueError('input does not match pinned Networks gitlink: '+name)
commands='ABOUT\nSTART 15\nINFO rule 1\nYXBOARD\n7,7,1\n8,7,2\nDONE\nTRACESEARCH\nEND\n'
result=subprocess.run([bin,'--config','config.toml'],cwd=run,input=commands,capture_output=True,text=True,timeout=12)
out=result.stdout
print(json.dumps(dict(schema=1,scope='single static standard evaluation, no games',binary_sha256=hashlib.sha256(bin.read_bytes()).hexdigest(),commands=commands.splitlines(),stdout=out.splitlines(),stderr=result.stderr.splitlines(),exit=result.returncode),indent=2))
if (result.returncode or 'name="Rapfi"' not in out or '0.44.01' not in out or 'OK' not in out.splitlines()
    or 'Evaluator Eval[Black]:' not in out or 'Static Eval[Black]:' not in out
    or re.search(r'^\s*(?:ERROR|UNKNOWN|\d+,\d+\s*$)|disabled:|Failed to load|internal config',out+'\n'+result.stderr,re.M|re.I)):
    sys.exit('live handshake did not verify Standard NNUE; do not use as result')
