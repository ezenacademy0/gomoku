"""Prepare D4 identities from preregistered training file; emit audit of release-wide exclusions without reading outcomes."""
import json,hashlib,sys
from pathlib import Path
from generate import canonical
p=Path(sys.argv[1]);h=hashlib.sha256(p.read_bytes()).hexdigest()
assert h=='f3d1b283ce956ac4554ea0e2383d8b506fdf17e722581b10ee4d4640fadd5b2e'
a=json.loads(p.read_bytes());test=json.loads(Path(sys.argv[2]).read_bytes());T={x['d4sha'] for x in test}
splits={}
for r in a:splits.setdefault(r['split'],[]).append(canonical(r['moves']))
for k,ids in splits.items():print(k,len(ids),len(set(ids)),len(T.intersection(ids)))
hips=set(splits['train']);print('highest prefix collision',max((j for r in test for j in range(1,len(r['moves'])+1) if canonical(r['moves'][:j]) in hips),default=0))
data=(json.dumps(sorted(hips))+'\n').encode();path=Path(sys.argv[3])
if path.exists():assert path.read_bytes()==data
else:path.write_bytes(data)
