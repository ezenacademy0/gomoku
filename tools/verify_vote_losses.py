#!/usr/bin/env python3
"""Audit all changed Commit-v1 decisions for a short forced loss; no engine, no match."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STARTS = "e729b5659fe46b80d14b44d262b449ab43e11d9b33235f522c08e9832c4e0a4d"
REPORT = "a241e12c4a0849dcd3e135af42b30a7cf881dc75aa5e6ef66479bfd6c9b25119"
SIDE = 15
ALL = (1 << 225) - 1
LIMIT = 100_000
DIR = ((1, 0), (0, 1), (1, 1), (1, -1))


def require(test, msg):
    if not test:
        raise ValueError(msg)


def bit(x, y):
    return 1 << (x+SIDE*y) if 0 <= x < SIDE and 0 <= y < SIDE else 0


def bits(mask):
    while mask:
        q = mask & -mask
        yield q
        mask ^= q


def number(q):
    return q.bit_length()-1


def segments():
    for y in range(SIDE):
        for x in range(SIDE):
            for dx, dy in DIR:
                if bit(x+4*dx, y+4*dy):
                    window = sum(bit(x+i*dx, y+i*dy) for i in range(5))
                    tips = bit(x-dx,y-dy) | bit(x+5*dx,y+5*dy)
                    yield window, tips


WINDOWS = tuple(segments())


class LimitReached(Exception):
    pass


class Prover:
    """Threat search on integer masks. A failed or incomplete attack proves nothing."""
    def __init__(self, standard, limit=LIMIT):
        self.standard, self.limit, self.nodes = standard, limit, 0

    def threats(self, me, other):
        win = 0
        pairs = defaultdict(int)
        prep = Counter()
        for w, ends in WINDOWS:
            if other & w or (self.standard and me & ends):
                continue
            holes = w & ~me
            n = holes.bit_count()
            if n == 1:
                win |= holes
            elif n == 2:
                x = holes & -holes
                y = holes ^ x
                pairs[x] |= y
                pairs[y] |= x
            elif n == 3:
                prep.update(bits(holes))
        return win, pairs, prep

    def wins(self, me, other):
        result = 0
        for w, ends in WINDOWS:
            if not other & w and not (self.standard and me & ends) and (w & me).bit_count() == 4:
                result |= w & ~me
        return result

    def line(self, me, other, horizon):
        self.nodes += 1
        if self.nodes > self.limit:
            raise LimitReached()
        if horizon < 3:
            immediate = self.wins(me, other)
            return (number(immediate & -immediate),) if immediate else ()
        immediate, pairs, _ = self.threats(me, other)
        if immediate:
            return number(immediate & -immediate),
        forced = self.wins(other, me)
        if forced.bit_count() >= 2:
            return ()
        for x in sorted(pairs,key=lambda k:(-pairs[k].bit_count(),k)):
            if forced and x != forced:
                continue
            replies = pairs[x]
            if replies.bit_count() > 1:
                return number(x),
            if horizon >= 5:
                tail = self.line(me | x, other | replies, horizon-2)
                if tail:
                    return number(x), number(replies), *tail
        return ()

    def search(self, me, other):
        first = self.line(me, other, 7)
        if first:
            return {"line":list(first)}
        required = self.wins(other, me)
        if required.bit_count() > 1:
            return None
        _, own, preps = self.threats(me, other)
        _, enemy, their_preps = self.threats(other, me)
        vacant = sorted(bits(ALL ^ (me | other)),
                        key=lambda t:(-preps[t], -their_preps[t], t))
        # First putative attack is non-forcing. Every empty point must be proved
        # losing for the defender. Padding or filtered defensive replies forbidden.
        for x in vacant:
            if x in own or not preps[x] or (required and x != required):
                continue
            replies = sorted((p for p in vacant if p != x),
                             key=lambda p:(p not in enemy, p not in own, -preps[p],p))
            groups = defaultdict(list)
            for y in replies:
                continuation = self.line(me | x, other | y, 5)
                if not continuation:
                    break
                groups[continuation].append(number(y))
            else:
                if replies:
                    return {"quiet":number(x),
                            "groups":[{"defenses":sorted(ds),"line":list(tail)}
                                      for tail,ds in sorted(groups.items())]}
        return None


# Independent verifier: no mask-based pressure code or search. Count the run
# through each candidate point with explicit coordinates on a flat board.
def wins_at(me, p, standard):
    for dx, dy in DIR:
        n = 1
        for sign in (-1, 1):
            x, y = p % SIDE, p // SIDE
            while True:
                x += sign*dx
                y += sign*dy
                if not (0 <= x < SIDE and 0 <= y < SIDE) or x + SIDE*y not in me:
                    break
                n += 1
        if n == 5 or (n > 5 and not standard):
            return True
    return False


CELLS = frozenset(range(225))


def replay_line(a, b, path, standard, horizon):
    require(type(path) is list and path and len(path) <= horizon and len(path)%2 == 1, "length")
    p = path[0]
    require(type(p) is int and p in CELLS-a-b, "attacker")
    if wins_at(a,p,standard):
        require(len(path) == 1,"continued past a win")
        return 1
    a = a | {p}
    alternatives = CELLS-a-b
    require(horizon >= 3 and not any(wins_at(b,k,standard) for k in alternatives),
            "defender wins first")
    must = {k for k in alternatives if wins_at(a,k,standard)}
    if len(must) >= 2:
        require(len(path) == 1, "fork must end line")
        return 3
    require(len(path) >= 3 and type(path[1]) is int and must == {path[1]}, "false forced block")
    return 2 + replay_line(a,b | must,path[2:],standard,horizon-2)


def verify(a, b, certificate, standard):
    if set(certificate) == {"line"}:
        return dict(bound=replay_line(a,b,certificate["line"],standard,7),explicit_defenses=0)
    require(set(certificate) == {"quiet","groups"},"certificate")
    x = certificate["quiet"]
    require(type(x) is int and x in CELLS-a-b and not wins_at(a,x,standard),"quiet")
    a = a | {x}
    available = CELLS-a-b
    require(not any(wins_at(a,k,standard) for k in available),"not quiet")
    count = set()
    bound = 0
    for group in certificate["groups"]:
        require(set(group) == {"defenses","line"} and group["defenses"],"group")
        for p in group["defenses"]:
            require(type(p) is int and p in available-count and not wins_at(b,p,standard),
                    "omitted or winning defense")
            bound = max(bound, 2 + replay_line(a,b|{p},group["line"],standard,5))
            count.add(p)
    require(count and count == available,"incomplete defenses")
    return dict(bound=bound,explicit_defenses=len(count))


def load(path, pin):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == pin, "public input changed")
    return json.loads(data)


def positions():
    starts = load(ROOT/"openings/standard-development-v3.json", STARTS)
    fixtures = {o["id"]:o["moves"] for o in starts["openings"]}
    report = load(ROOT/"analysis/commit-vote/results.json", REPORT)
    cases = defaultdict(list)
    for i,row in enumerate(report["cases"],1):
        if not row.get("decision_changed"):
            continue
        for role in ("prior_move","picked_move"):
            cases[row["rule"], row["start"], tuple(row[role])].append([i,role])
    require(len(cases)==6 and sum(map(len,cases.values()))==8, "expected four comparisons")
    for (rule, name, move), origins in sorted(cases.items()):
        require(rule in ("standard","freestyle"),"rule")
        standard = rule=="standard"
        a, b = set(), set()
        for x,y in fixtures[name]:
            require(bit(x,y) and x+SIDE*y in CELLS-a-b and not wins_at(a,x+SIDE*y,standard),
                    "invalid opening")
            a, b = b, a|{x+SIDE*y}
        x,y = move
        p = x+SIDE*y
        require(bit(x,y) and p in CELLS-a-b and not wins_at(a,p,standard),"invalid or terminal action")
        yield dict(rule=rule,start=name,move=list(move),origins=origins), b, a|{p}, standard


def run():
    answer=[]
    for item,a,b,standard in positions():
        engine=Prover(standard)
        try:
            certificate=engine.search(sum(1<<i for i in a),sum(1<<i for i in b))
            status="proven_loss" if certificate else "unresolved"
        except LimitReached:
            certificate,status=None,"unresolved_budget"
        if certificate:
            item.update(verify(a,b,certificate,standard))
        answer.append(dict(item,status=status,nodes=engine.nodes,certificate=certificate))
    return dict(games=0, qualification=False, origin="commit-v1", horizon=7,
                node_limit=LIMIT, original_diagnostic_sha256=REPORT, positions=answer)


def replay(data):
    require(data.get("games")==0 and data.get("qualification") is False
            and data["horizon"]==7 and data["node_limit"]==LIMIT
            and data["origin"]=="commit-v1" and data["original_diagnostic_sha256"]==REPORT,
            "scope")
    require(len(data["positions"])==6,"number of unique actions")
    for row,(source,a,b,standard) in zip(data["positions"], positions()):
        require(all(row[k]==v for k,v in source.items()),"wrong position")
        if row["status"]=="proven_loss":
            expected=verify(a,b,row["certificate"],standard)
            require(all(row[k]==v for k,v in expected.items()),"bound mismatch")
        else:
            require(row["status"] in ("unresolved","unresolved_budget")
                    and row["certificate"] is None and "bound" not in row and "explicit_defenses" not in row,
                    "unknown result is not a win")


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--replay", type=Path)
    p.add_argument("--receipt-sha256")
    args=p.parse_args()
    if args.replay:
        blob=load(args.replay,args.receipt_sha256)
        replay(blob)
        print("Verified all positive certificates; no proof for unresolved actions. 0 games.")
    else:
        require(args.receipt_sha256 is None,"provide a replay file")
        data=run()
        replay(data)
        print(json.dumps(data,indent=2,sort_keys=True))
