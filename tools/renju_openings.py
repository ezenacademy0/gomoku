"""Host-side opening validators for Classic RIF, Yamaguchi and Soosõrv-8.

No engines are impersonated. Each method is a participant's explicit decision;
store/inspect events before handing off the resulting six stones. The players
are logical slots "A" and "B", independent of final color or engine identity.

References:
  https://www.renju.net/rifrules/  (sections 11–12, 26 canonical openings)
  https://www.renju.net/rule/1/   (classic)
  https://www.renju.net/rule/5/   (Yamaguchi)
  https://www.renju.net/rule/24/  (Soosõrv-8, not the indulgence variant)
  https://www.renju.net/tournamentrules/  (required opening decisions)
  https://www.renju.net/forum/thread/305/ (RIF expert explanation of symmetry:
    board edge distances alone do not make fifth proposals distinct)
"""
SIZE = 15
CENTER = (7, 7)


def _point(p):
    if not (isinstance(p, (tuple,list)) and len(p)==2 and
            all(type(v) is int and 0 <= v < SIZE for v in p)):
        raise ValueError("expected (x,y) integer on 15x15 board")
    return tuple(p)


def _images(points):
    for reflection in (False, True):
        for rotations in range(4):
            transformed = []
            for x, y, c in points:
                if reflection:
                    x=-x
                for _ in range(rotations):
                    x, y = -y, x
                transformed.append((x, y, c))
            yield transformed


def fifth_orbit_key(black, white, p):
    """Whole resulting colored shape up to rotations/reflections/translations."""
    points = [(*_point(q),1) for q in black] + [(*_point(q),2) for q in white]
    points.append((*_point(p),1))
    keys=[]
    for image in _images(points):
        x0=min(x for x,y,c in image); y0=min(y for x,y,c in image)
        keys.append(tuple(sorted((x-x0,y-y0,c) for x,y,c in image)))
    return min(keys)


class Opening:
    """Atomic phase/actor validation. Bad actions never partially commit."""
    def __init__(self, rule):
        if rule not in ("rif", "yamaguchi", "soosyrv8"):
            raise ValueError("unknown opening profile")
        self.rule=rule
        self.stage="triplet"
        self.black="A"
        self.white="B"
        self.board=[]          # (x,y,color) in chronological order
        self.proposals=()
        self.count=None
        self.events=[]

    @property
    def actor(self):
        return {"triplet":"A", "swap3":"B", "place4":self.white,
                "swap4":self.black, "propose":self.black, "choose":self.white,
                "complete":None}[self.stage]

    def _require(self, actor, stages):
        if self.stage not in stages or actor != self.actor:
            raise ValueError(f"expected actor {self.actor!r} in stage {self.stage!r}")

    def _free(self, p):
        p=_point(p)
        if any((x,y)==p for x,y,c in self.board):
            raise ValueError("occupied intersection")
        return p

    @staticmethod
    def _count(v, hi):
        if type(v) is not int or not (1 <= v <= hi):
            raise ValueError(f"declare a number from 1 through {hi}")
        return v

    def triplet(self, actor, coordinates, declared=None):
        self._require(actor, ("triplet",))
        a=tuple(_point(q) for q in coordinates)
        if (len(a)!=3 or len(set(a))!=3 or a[0]!=CENTER or
            max(abs(i-7) for i in a[1])!=1 or max(abs(i-7) for i in a[2])>2):
            raise ValueError("not among the 26 opening classes")
        if self.rule=="yamaguchi":
            # The rules prescribe a positive count, no 8-offer cap. 221 is
            # the physical number of vacant points after four placements.
            count=self._count(declared, SIZE*SIZE-4)
        elif declared is not None:
            raise ValueError("no declaration at triplet in this rule")
        else:
            count=2 if self.rule=="rif" else None
        self.board=[(*q,1 + i%2) for i,q in enumerate(a)]
        self.count=count
        self.events.append(("triplet",actor,a,declared)); self.stage="swap3"

    def swap(self, actor, take):
        self._require(actor, ("swap3","swap4"))
        if not isinstance(take,bool):
            raise ValueError("explicit boolean swap decision required")
        stage=self.stage
        if take:
            self.black,self.white=self.white,self.black
        self.events.append((stage,actor,take))
        self.stage="place4" if stage=="swap3" else "propose"

    def fourth(self, actor, point, declared=None):
        self._require(actor, ("place4",))
        p=self._free(point)
        if self.rule=="soosyrv8":
            count=self._count(declared,8)
        elif declared is not None:
            raise ValueError("unexpected fourth-move declaration")
        else:
            count=self.count
        self.board.append((*p,2)); self.count=count
        self.events.append(("place4",actor,p,declared))
        self.stage="swap4" if self.rule=="soosyrv8" else "propose"

    def offer(self, actor, options):
        self._require(actor, ("propose",))
        choices=tuple(self._free(p) for p in options)
        if len(choices)!=self.count:
            raise ValueError("wrong number of fifth proposals")
        black=[(x,y) for x,y,c in self.board if c==1]
        white=[(x,y) for x,y,c in self.board if c==2]
        if len({fifth_orbit_key(black,white,q) for q in choices})!=self.count:
            raise ValueError("duplicate or positionally equivalent fifth proposal")
        self.proposals=choices
        self.events.append(("propose",actor,choices)); self.stage="choose"

    def select(self, actor, fifth, sixth):
        self._require(actor, ("choose",))
        p=_point(fifth); q=self._free(sixth)
        if p not in self.proposals or p==q:
            raise ValueError("choose an offered fifth and a different empty sixth")
        self.board.extend([(*p,1),(*q,2)])
        self.events.append(("choose",actor,p,q)); self.stage="complete"
