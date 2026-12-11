"""Immutable case-only move grader; rejects substitutions and never calls an engine."""
import argparse,hashlib,json
from pathlib import Path
HASH='4d3144072577b26a77ee5a9138d3e261fd89d1b9e3038de2ccb2cd7476d6c652'
def grade(data_path,choices):
 raw=data_path.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=HASH:raise ValueError('frozen eligibility data changed')
 fixed=json.loads(raw);wanted={str(g['slot']):g['selected']for g in fixed['games']if g['selected'] is not None}
 if set(choices)!=set(wanted):raise ValueError('selected slots only: missing, malformed, or substitute BOARD input')
 rows=[]
 for k,selected in wanted.items():
  p=choices[k]
  if not isinstance(p,list)or len(p)!=2 or not all(type(i)==int and 0<=i<15 for i in p):raise ValueError('invalid coordinate')
  matches=[r for r in selected['actions'] if r[0]==15*p[1]+p[0]]
  if len(matches)!=1:raise ValueError('not a legal action at this board')
  rows.append({'slot':k,'move':p,'label':matches[0][1]})
 return {'eligible':len(wanted),'rows':rows,'rate':None,'meaningful_comparison_possible':bool(wanted),
         'note':'Empty denominator: no move, no observed activation, and no performance inference.' if not wanted else 'U is not a safe defense.'}
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('data',type=Path);a.add_argument('choices',type=Path,nargs='?')
 p=a.parse_args();print(json.dumps(grade(p.data,json.loads(p.choices.read_text()) if p.choices else {}),indent=2))
