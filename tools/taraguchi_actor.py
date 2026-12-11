"""Local candidate opening policy for explicit Taraguchi-10. No engine or match subprocess."""
import argparse,copy,json,time
from dataclasses import dataclass
from taraguchi import Taraguchi10,replay
from renju_openings import fifth_orbit_key
NS=1_000_000;N=15
def need(c,m):
    if not c:raise ValueError(m)
def alive(end):
    if time.monotonic_ns()>=end:raise TimeoutError('opening action deadline; no action committed')
def xy(p):return (p%N,p//N)
def num(p):return p[1]*N+p[0]
def radius(p):return max(abs(p%N-7),abs(p//N-7))
def ties(p):return (radius(p),p)
W=tuple(tuple((y+i*dy)*N+x+i*dx for i in range(5)) for y in range(N) for x in range(N)
        for dx,dy in [(1,0),(0,1),(1,1),(1,-1)] if 0<=x+4*dx<N and 0<=y+4*dy<N)
INC=tuple(tuple(j for j,w in enumerate(W) if p in w) for p in range(225))
WEIGHTS=(0,1,10,70,500,5000)
def utility(b,w):return (0 if w else WEIGHTS[b])-(0 if b else WEIGHTS[w])
@dataclass(frozen=True)
class View:
    moves:tuple;phase:str;black:str;white:str;actor:str;offers:tuple
    @classmethod
    def of(cls,s):return cls(s.moves,s.phase,s.black,s.white,s.actor,s.offers)
class Values:
    """Black POV unblocked-five-window value; exactly update after each hypothetical pair."""
    def __init__(self,moves):
        self.cells=[0]*225
        for x,y,c in moves:self.cells[N*y+x]=c
        self.count=[(sum(self.cells[p]==1 for p in w),sum(self.cells[p]==2 for p in w)) for w in W]
        self.base=sum(utility(b,w) for b,w in self.count)
        self.open=[p for p in range(225) if not self.cells[p]]
        self.g=[[0]*225 for _ in range(3)]
        self.cross=[]
        for j,(b,w) in enumerate(self.count):
            u=utility(b,w);bn=utility(b+1,w);wn=utility(b,w+1)
            self.cross.append(utility(b+1,w+1)-bn-wn+u)
            for p in W[j]:
                self.g[1][p]+=bn-u;self.g[2][p]+=wn-u
    def forecasts(self,options,c,n,end):
        """Value after placement then opponent's best allowed response (zero response at sixth)."""
        reply=[q for q in self.open if n+1>=5 or radius(q)<=n+1]
        out={}
        for p in options:
            alive(end);z=self.base+self.g[c][p]
            if n==5:out[p]=z;continue
            corr={}
            for j in INC[p]:
                d=self.cross[j]
                if d:
                    for q in W[j]:corr[q]=corr.get(q,0)+d
            # c=1 => next is White and minimizes Black value; c=2 => Black maximizes.
            vals=(self.g[3-c][q]+corr.get(q,0) for q in reply if q!=p)
            out[p]=z+(min(vals) if c==1 else max(vals))
        return out
def best(items,key):return min(items,key=lambda p:(-key(p),*ties(p)))
def single_utility(z,me,them):
    # Opponent has color choice after our placement. Predict their preferred
    # role from their neutral/published prior, then score OUR resulting color.
    return -(z+me) if z+them>=0 else z+me
@dataclass(frozen=True)
class Policy:
    # Priors describe play-style utility, not true seat strength. The forecast
    # of the other participant is an explicit assumption, not privileged access.
    black_prior:int=0
    other_prior:int=0
    def decide(self,v,seat,end):
        alive(end);need(v.actor==seat and v.phase!='done','wrong actor or terminal')
        n=len(v.moves);c=1+n%2;val=Values(v.moves);a=self.black_prior;o=self.other_prior
        normal=[p for p in val.open if n>=5 or radius(p)<=n]
        if v.phase=='select': # white selects BLACK's fifth; then that same white seat places sixth
            need(seat==v.white and n==4 and len(v.offers)==10,'invalid selection state')
            opts=[num(q) for q in v.offers];z=val.forecasts(opts,1,4,end)
            p=best(opts,lambda p:-z[p]-a)
            return ('select',xy(p),dict(value=-z[p]-a,black_after_white_reply=list((xy(t),z[t]) for t in opts)))
        # At the four-stone decision the ten-offer branch ranges over the
        # whole board, unlike single B5 which is confined to the central 9×9.
        opts=val.open if n==4 and v.phase=='decision' else normal
        z=val.forecasts(opts,c,n,end)
        if n==5:
            w=best(normal,lambda p:-z[p]);black=z[w]
            if v.phase=='place':return ('place',xy(w),dict(value=-black-a,placements=len(normal)))
            scores={'keep':-black-a,'swap':black+a}
        else:
            # The next participant has a color choice after a single placement;
            # optimize for how that assignment affects this *person*. This is
            # a short lookahead, not minimax over every future negotiated stage.
            mine=best(normal,lambda p:single_utility(z[p],a,o))
            if v.phase=='place':return ('place',xy(mine),dict(value=single_utility(z[mine],a,o),placements=len(normal)))
            theirs=best(normal,lambda p:single_utility(z[p],o,a))
            # Swapping hands this placement to the other person; we become
            # the subsequent chooser and take our preferred resulting role.
            scores={'keep':single_utility(z[mine],a,o),'swap':abs(z[theirs]+a)}
            if n==4:
                blacks=tuple((x,y) for x,y,k in v.moves if k==1);whites=tuple((x,y) for x,y,k in v.moves if k==2)
                offer=[];keys=set()
                for p in sorted(opts,key=lambda q:(-z[q],*ties(q))):
                    alive(end);k=fifth_orbit_key(blacks,whites,xy(p))
                    if k in keys:continue
                    keys.add(k);offer.append(p)
                    if len(offer)==10:break
                need(len(offer)==10,'not enough inequivalent fifths')
                # White can take the least favorable to Black and choose the best W6.
                scores['offer10']=min(z[p] for p in offer)+a
        alive(end);act=max(scores,key=scores.get) # deterministic ties: keep, then swap
        explain=dict(utilities=scores,placements=len(normal))
        if n==4:
            explain.update(offers_considered=len(opts),ten_scores=[(xy(p),z[p]) for p in offer])
        return (act,[xy(p) for p in offer] if act=='offer10' else None,explain)
def transact(ref,actors,ms):
    need(type(ms)is int and ms>0,'positive action clock required')
    t=time.monotonic_ns();end=t+ms*NS;v=View.of(ref);seat=v.actor
    need(seat in actors,'no policy for requested seat')
    act,data,evidence=actors[seat].decide(v,seat,end);alive(end)
    # Validate on a fresh state, then commit only while still in time.
    after=copy.deepcopy(ref);after.apply(seat,act,data);alive(end);elapsed=time.monotonic_ns()-t
    if elapsed>ms*NS:raise TimeoutError('opening action deadline; no action committed')
    return after,dict(seat=seat,action=act,data=data,prior_black=v.black,black_after=after.black,
        phase_before=v.phase,phase_after=after.phase,elapsed_ns=elapsed,hard_ms=ms,policy=evidence)
def play(initial=None,actors=None,ms=200):
    actors=actors or {'A':Policy(),'B':Policy()};ref=replay(initial or []);trace=[]
    while ref.actor:
        ref,z=transact(ref,actors,ms);trace.append(z)
    black=ref.final_colors[1];white=ref.final_colors[2]
    cmd='BOARD\n'+'\n'.join(f'{x},{y},{1 if c==1 else 2}' for x,y,c in ref.moves)+'\nDONE'
    return dict(scope='two candidate opening policies only; not a match or stock Rapfi support',initial=initial or [],
        trace=trace,moves=ref.moves,final_colors={1:black,2:white},handoff=dict(next_seat=black,next_color=1,base_rule=4,relative_board_command=cmd))
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--budget-ms',type=int,default=200)
    p.add_argument('--a-prior',type=int,default=0);p.add_argument('--b-prior',type=int,default=0)
    p.add_argument('--events',help='Optional preexisting legal JSON events, not chosen by this policy')
    a=p.parse_args();events=[]
    if a.events:
        with open(a.events) as f:events=json.load(f)
    print(json.dumps(play(events,{'A':Policy(a.a_prior,a.b_prior),'B':Policy(a.b_prior,a.a_prior)},a.budget_ms),indent=2))
if __name__=='__main__':main()
