"""Call the frozen, opponent-free model once; preserve exact output before scoring."""
from pathlib import Path
import json,hashlib,os,sys,subprocess
root,board,output=map(Path,sys.argv[1:])
hashes={'model.json':'d71757ab2ec6bec275c1868810eccf6740dff50b69d3dd5b6ce19d92cb295027','geom.hpp':'4b70d993ff87c4294e058719d8d503b71f280257188bfda4c7e0ee361f0b584a','feature':'854a4dfe6d933839f92ba0f9739b7eb5e115a1938b0db7ea5776e303f22ecdb6','predict.py':'a06245bfa3b2f6471c273fe55e4c746fa2a65e6c18fcecd57d5f0fb9168815ad'}
for n,h in hashes.items():assert hashlib.sha256((root/n).read_bytes()).hexdigest()==h
assert hashlib.sha256(board.read_bytes()).hexdigest()=='956bc0788f40d8ff487defc2e6be0dc35aa6e4376bb1027e31f5a5a3bf58ff68'
raw=subprocess.run([sys.executable,'-B',root/'predict.py',board],capture_output=True,env={**os.environ,'OPENBLAS_NUM_THREADS':'1'},check=True)
rows=[{'id':r['id'],'simple':r['tempo'],'inherited':r['incumbent'],'fitted':r['student']} for r in json.loads(raw.stdout)];data=(json.dumps(rows,indent=2)+'\n').encode()
if output.exists():assert output.read_bytes()==data
else:output.write_bytes(data)
