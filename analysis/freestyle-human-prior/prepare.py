"""GomokuParty FF4 subset, no branching/setup/escaped delimiter confusion."""
import collections,datetime,gzip,hashlib,json,re,sys,uuid
from pathlib import Path
D=Path(__file__).resolve().parent
FILES={'aug':('08','a8bae64137a70f3ad1ce7dfa532fbd9f96efb644d655e9f7c3e7942bfc644302'), 'sep':('09','ff1b4e52567990651530fbe43aabf092b7149cf8da34b2e078a2042bbb44e61d'),'oct':('10','25580455a306a6d77e185bf3392a0a8c67b3a4027fc010a0cc789017b2a8dd5e')}
def parse(s):
 s=s.strip();p=1;nodes=[];assert s.startswith('(;')
 while p<len(s) and s[p]==';':
  p+=1;node={};nodes.append(node)
  while p<len(s) and 'A'<=s[p]<='Z':
   j=p
   while p<len(s)and 'A'<=s[p]<='Z':p+=1
   k=s[j:p];assert k not in node;v=[];node[k]=v
   while p<len(s)and s[p]=='[':
    p+=1;buf=[]
    while p<len(s)and s[p]!=']':
     if s[p]=='\\':p+=1
     assert p<len(s);buf.append(s[p]);p+=1
    assert p<len(s)and s[p]==']';p+=1;v.append(''.join(buf))
   assert len(v)>0
 assert s[p:]==')';return nodes
MAP=[]
for d in range(8):
 row=[]
 for i in range(225):
  x,y=i%15,i//15
  if d>=4:x=14-x
  for t in range(d%4):x,y=14-y,x
  row.append(15*y+x)
 MAP.append(row)
def canon(m,ordered=False):
 return min(bytes([q[i] for i in m]if ordered else sorted(q[i]for i in m[::2])+sorted(q[i]for i in m[1::2]))for q in MAP)
def five(b,i,c):
 x,y=i%15,i//15
 for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
  v=1
  for sign in (-1,1):
   a=x+dx*sign;z=y+dy*sign
   while 0<=a<15 and 0<=z<15 and b[15*z+a]==c:
    v+=1;a+=dx*sign;z+=dy*sign
  if v>=5:return True
 return False
def validate(nodes,mon):
 h=nodes[0];v=lambda k:h[k][0]if len(h[k])==1 else ''
 if v('XR')!='FREESTYLE':return None
 assert all(v(k)==x for k,x in [('FF','4'),('GM','4'),('CA','UTF-8'),('SZ','15'),('RU','Gomoku Freestyle'),('XR','FREESTYLE'),('XGP','gomoku-party-sgf-2'),('CP','CC0-1.0')]);assert not any(k in h for k in ('AB','AW','AE','PL','XCP'))
 ident=v('GN');assert str(uuid.UUID(ident))==ident;xst=v('XST');xet=v('XET');assert xst.endswith('Z')and xet.endswith('Z') and xet[:7]=='2026-'+mon and datetime.datetime.fromisoformat(xst)<=datetime.datetime.fromisoformat(xet)
 moves=[];b=[0]*225;won=False
 for j,n in enumerate(nodes[1:]):
  k='BW'[j%2];assert set(n)=={k}and len(n[k])==1 and re.fullmatch(r'[a-o]{2}',n[k][0]);x,y=map(lambda z:ord(z)-97,n[k][0]);i=y*15+x
  assert not won and not b[i];b[i]=j%2+1;won=five(b,i,b[i]);moves.append(i)
 assert int(v('XMC'))==len(moves)>=5;reason=v('XER');re0=v('RE')
 if reason=='FIVE_IN_ROW':assert won and re0=='BW'[(len(moves)-1)%2]+'+'
 elif reason in ('RESIGNATION','TIMEOUT'):assert not won and re0 in {'B+'+('R'if reason=='RESIGNATION'else'T'),'W+'+('R'if reason=='RESIGNATION'else'T')}
 elif reason=='DRAW':assert not won and re0=='0'and len(moves)==225
 else:raise ValueError('reason')
 return xet,ident,moves
def main():
 seen=[set()for _ in range(4)];boardseen=set();rows=[];stats={}
 for key,(mon,sha)in FILES.items():
  path=D/'raw'/f'{key}.gz';assert hashlib.sha256(path.read_bytes()).hexdigest()==sha;b=collections.Counter();valid=[]
  for text in gzip.open(path,'rt'):
   nodes=parse(text); 
   if nodes[0].get('XR')!=['FREESTYLE']:continue
   b['freestyle']+=1
   try:g=validate(nodes,mon)
   except (ValueError,KeyError,AssertionError,IndexError):b['invalid']+=1;continue
   assert g;valid.append(g)
  for xet,ident,m in sorted(valid):
   keys=[ident,canon(m,True),canon(m[:8],True)if len(m)>=8 else None,canon(m[:8])if len(m)>=8 else None]
   clash=any(v in s for v,s in zip(keys,seen) if v is not None)
   for v,s in zip(keys,seen):
    if v is not None:s.add(v)
   if clash:b['family_duplicate']+=1;continue
   b['admitted_games']+=1;grid=[0]*225;ng=0
   for j,move in enumerate(m[:25]):
    if j>=8:
     keyb=canon(m[:j])
     if keyb in boardseen:b['position_duplicate']+=1
     elif any(five(grid,i,c)for i in range(225)if not grid[i]for c in (1,2)):b['immediate']+=1
     else:
      boardseen.add(keyb);ng+=1;rows.append(dict(id=f'{ident}:{j}',game=ident,month=mon,moves=[[p%15,p//15]for p in m[:j]],label=[move%15,move//15]))
    grid[move]=1+j%2
   b['eligible_games']+=bool(ng);b['rows']+=ng
  stats[key]=dict(b)
 print(stats);(D/'dev-rows.private.json').write_text(json.dumps(rows,separators=(',',':')));(D/'corpus-audit.json').write_text(json.dumps(stats,indent=1))
if __name__=='__main__':main()
