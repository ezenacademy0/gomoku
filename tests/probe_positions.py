"""Read actual observations; use global 1-based ply, counting any preset opening."""
import argparse,json
p=argparse.ArgumentParser(description=__doc__);p.add_argument("game_file");p.add_argument("--earlier",action="store_true",help="predeclared first potential escape positions");args=p.parse_args()
target={1:57,2:20,3:43,4:20,5:41,6:20,7:51,8:20}
if args.earlier: target={1:55,2:20,3:41,4:20,5:35,6:20,7:49,8:20}
for line in open(args.game_file,encoding='utf-8'):
 g=json.loads(line)
 if g['type']!='game' or g['id'] not in target:continue
 seq=[p[:2] for p in g['opening']]+[p[:2] for p in g['moves']]
 i=target[g['id']]-1
 assert g['candidate_color']==1+i%2
 print(g['id'],i,*seq[i],g['candidate_color'],*(v for p in seq[:i] for v in p))
