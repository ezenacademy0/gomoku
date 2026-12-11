"""Offline trace replay and red-flag checks; does not launch Rapfi."""
import json,re,sys
from pathlib import Path
import rif_terminal as r
def replay(z):
 s=r.fixture()
 r.need(z['status']=='complete' and z['exit_code']==0,'partial evidence or wrong exit')
 r.need(z['official']==r.OFFICIAL and z['cpu']==2 and z['root_depth']==r.DEPTH,'provenance or affinity')
 r.need(z['shared_budget_ms']==500 and 0<z['shared_elapsed_ns']<=500_000_000,'reported deadline')
 cmds=[];responses=[]
 for tag,line in z['transcript']:
  if tag=='send':cmds.append(line);responses.append([]);continue
  r.need(tag=='recv' and cmds and not re.search(r'\b(ERROR|UNKNOWN|failed|fallback)\b',line,re.I),'unexpected response/error')
  responses[-1].append(line)
 mask='\n'.join(['YXBLOCK']+[f'{x},{y}' for y in range(15) for x in range(15) if (x,y) not in r.OFFERS]+['DONE'])
 first=['START 15','INFO rule 4','INFO strength 100','INFO thread_num 1','INFO pondering 0','INFO timeout_turn 200','INFO timeout_match 0',r.WARM,'RESTART','YXHASHCLEAR','ABOUT','INFO caution_factor 5','INFO show_detail 2','INFO max_depth 3','INFO start_depth 3','INFO timeout_turn 200',r.packboard(r.BOARD4,1,'YXBOARD'),mask,'YXNBEST 2','YXBLOCKRESET','INFO caution_factor 3','YXHASHCLEAR']
 r.need(len(cmds)==len(first)+3 and cmds[:len(first)]==first,'offer search protocol, count or mask mismatch')
 r.need(r.EXPECTED<={l for rr in responses[:11] for l in rr} and responses[7][-1] in ('6,7','11,7') and responses[8][-1]=='OK','setup confirmation')
 L=responses[18];roots=r.read_pvs(L[:-1],r.BOARD4,r.OFFERS,2,1);selected=r.choose(s,roots,r.xy(L[-1]))
 r.need(bool(re.fullmatch(r'INFO timeout_turn [0-9]+',cmds[-3])) and 0<int(cmds[-3].split()[-1])<=220 and cmds[-2:]==[r.packboard(r.BOARD4+(selected,),2,'BOARD'),'END'],'incorrect W6 reload')
 L=responses[-2];r.need('MESSAGE Transposition table cleared.' in L,'missing W6 reset')
 white=r.read_pvs(L[:-1],r.BOARD4+(selected,),None,1,2);sixth=r.xy(L[-1]);r.need(set(white)=={sixth},'not actual W6')
 s.select(s.white,selected,sixth)
 norm=lambda v:json.loads(json.dumps(v))
 r.need(z['events']==norm(s.events) and z['white_selects_black_fifth']==list(selected) and z['white_sixth']==list(sixth),'claimed transition diverges from trace')
 r.need(z['fifth_black_pov']==norm([{'point':p,**v} for p,v in roots.items()]) and z['white_search']==norm(white[sixth]) and z['rapfi_black_best']==list(r.xy(responses[18][-1])),'stored scores disagree')
 return dict(verified=True,scope='terminal policy only',common_root_depth=3,offered_nodes=[v['nodes'] for v in roots.values()],equal_nodes=len({v['nodes'] for v in roots.values()})==1,fifth=selected,sixth=sixth)
if __name__=='__main__':print(json.dumps(replay(json.loads(Path(sys.argv[1]).read_bytes())),indent=2))
