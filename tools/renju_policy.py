"""Role-aware, Rapfi-backed opening policies. Pure decisions, no subprocesses.

The caller supplies a separate ranks() function for each actor. Every returned
score is from Black's perspective. No opponent scores are provided as inputs.
"""
from copy import deepcopy
from functools import lru_cache

from renju_openings import CENTER, Opening, fifth_orbit_key
from renju_referee import classify
from taraguchi import Taraguchi10

RULES = ("rif", "yamaguchi", "soosyrv8", "taraguchi10")
W4_WIDTH = 3
Y_MENU = 12  # policy limit, not a Yamaguchi rule
GRID = tuple((x, y) for y in range(15) for x in range(15))
POLICY = "rapfi-negotiated-multipv-v1"


def check(ok, why):
    if not ok:
        raise ValueError(why)


def number(p):
    return p[1]*15 + p[0]


def point(n):
    check(type(n) is int and 0 <= n < 225, "out-of-board move")
    return n % 15, n // 15


def transform(p, variant):
    x, y = p
    if variant >= 4:
        x = 14-x
    for _ in range(variant % 4):
        x, y = 14-y, x
    return x, y


def radius(p):
    return max(abs(z-7) for z in p)


@lru_cache(maxsize=1)
def triples():
    """Canonical representatives of 184 ordered openings modulo board D4."""
    forms = set()
    for w in GRID:
        if radius(w) != 1:
            continue
        for b in GRID:
            if b in (CENTER, w) or radius(b) > 2:
                continue
            forms.add(min((number(transform(w, t)), number(transform(b, t))) for t in range(8)))
    check(len(forms) == 26, "opening geometry")
    return tuple((CENTER, point(w), point(b)) for w, b in sorted(forms))


def regions(history, limit):
    """Exact board symmetries for the native root; NOT fifth-shape equivalence."""
    check(1 <= len(history) <= 6 and len(set(history)) == len(history), "bad history")
    check(all(p in GRID for p in history), "bad point")
    check(limit is None or type(limit) is int and 1 <= limit <= 4, "bad root region")
    color = [set(history[c::2]) for c in (0, 1)]
    sym = [t for t in range(8) if all({transform(p, t) for p in g} == g for g in color)]
    return {p: min(number(transform(p, t)) for t in sym) for p in GRID
            if p not in history and (limit is None or radius(p) <= limit)}


def board_ok(stones):
    grid = [[0]*15 for _ in range(15)]
    for i, (x, y, c) in enumerate(stones):
        check(all(type(v) is int for v in (x, y, c)) and c == 1 + i % 2
              and classify(grid, x, y, c) == "legal", "invalid Renju placement")
        grid[y][x] = c
    return grid


def fresh(rule):
    check(rule in RULES, "unknown negotiation")
    return Taraguchi10() if rule == "taraguchi10" else Opening(rule)


def placements(state):
    return tuple(state.moves if isinstance(state, Taraguchi10) else state.board)


def phase(state):
    return state.phase if isinstance(state, Taraguchi10) else state.stage


def snapshot(state):
    tar = isinstance(state, Taraguchi10)
    return dict(phase=phase(state), actor=state.actor, black=state.black, white=state.white,
                board=placements(state), declaration=None if tar else state.count,
                offers=state.offers if tar else state.proposals)


def apply(state, actions):
    """Apply one person's possibly composite action atomically on a copy."""
    before = state.actor
    check(before and actions and len(actions) <= 2, "bad transaction")
    updated = deepcopy(state)
    for action in actions:
        name, *args = action
        check(updated.actor == before, "transaction cannot play both seats")
        if isinstance(updated, Taraguchi10):
            check(len(args) == (0 if name in ("keep", "swap") else 1), "Taraguchi action arity")
            updated.apply(before, name, *args)
        else:
            check(name == updated.stage, "wrong negotiation phase")
            {"triplet": updated.triplet, "swap3": updated.swap, "swap4": updated.swap,
             "place4": updated.fourth, "propose": updated.offer,
             "choose": updated.select}[name](before, *args)
    board_ok(placements(updated))
    return updated


def frontier(h, n, ranks):
    """N distinct actual B5 alternatives, scored by one participant's engine."""
    check(len(h) == 4 and 1 <= n <= 221, "wrong fifth stage/count")
    width = max(8, n + 4)
    max_width = len(set(regions(h, None).values()))
    while True:
        # Broaden if translation-equivalent shapes survived board-D4 pruning.
        # Each expansion is part of the SAME actor clock. Never retry a failed search.
        wanted = min(max_width, width)
        candidates = ranks(h, None, wanted)
        chosen, seen = [], set()
        for p, v in sorted(candidates, key=lambda q: (-q[1], number(q[0]))):
            orbit = fifth_orbit_key(h[::2], h[1::2], p)
            if orbit in seen:
                continue
            chosen.append((p, v))
            seen.add(orbit)
            if len(chosen) == n:
                return chosen
        check(wanted < max_width, "not enough inequivalent choices")
        width *= 2


def fourth_plan(rule, three, count, ranks):
    """Forecast White's W4 and the Black value after the offer/selection right."""
    second_swap = rule == "soosyrv8"
    if second_swap:
        menu = range(1, 9)
    elif rule == "yamaguchi" and count is None:
        menu = range(1, Y_MENU+1)
    else:
        menu = (count,)
    rows = []
    for p, _ in ranks(three, None, W4_WIDTH):
        values = frontier(three+(p,), max(menu), ranks)
        rows.extend((p, n, values[n-1][1]) for n in menu)
    if second_swap:
        # The current Black may take either side AFTER W4+N.
        p, n, v = min(rows, key=lambda r: (abs(r[2]), number(r[0]), r[1]))
        return [(p, n, abs(v))]
    # White minimizes Black's expected score for each fixed declaration.
    return [min((r for r in rows if r[1] == n), key=lambda r: (r[2], number(r[0]))) for n in menu]


def choose_white(h, choices, ranks):
    """Evaluate each offered B5 from the selector's own W6-to-move position."""
    candidates = []
    for p in choices:
        (w6, black_value), = ranks(h+(p,), None, 1)
        candidates.append((p, w6, black_value))
    return min(candidates, key=lambda r: (r[2], number(r[0])))


def classic_decision(state, h, ranks):
    rule, stage = state.rule, state.stage
    if stage == "triplet":
        choices = []
        for three in triples():
            for w, n, v in fourth_plan(rule, three, 2 if rule == "rif" else None, ranks):
                choices.append((three, n, v))
        three, n, v = min(choices, key=lambda r: (abs(r[2]), tuple(map(number, r[0])), r[1]))
        return [("triplet", three, n if rule == "yamaguchi" else None)], {
            "classes": 26, "pairs": len(choices), "predicted_black": v}
    if stage in ("swap3", "place4"):
        (w, n, v), = fourth_plan(rule, h, state.count, ranks)
        placement = ("place4", w, n if rule == "soosyrv8" else None)
        if stage == "swap3":
            actions = [("swap3", True)] if v > 0 else [("swap3", False), placement]
        else:
            actions = [placement]
        return actions, {"predicted_black": v}
    if stage in ("swap4", "propose"):
        rows = frontier(h, state.count, ranks)
        v = rows[-1][1]
        proposal = ("propose", tuple(p for p, _ in rows))
        if stage == "swap4":
            actions = [("swap4", True)] if v < 0 else [("swap4", False), proposal]
        else:
            actions = [proposal]
        return actions, {"nth_black": v}
    check(stage == "choose", "bad Classic-family phase")
    b, w, value = choose_white(h, state.proposals, ranks)
    return [("choose", b, w)], {"selected_black": value}


def taraguchi_decision(state, h, ranks):
    n = len(h)
    if not h:
        return [("place", CENTER)], {"forced": "center"}
    if state.phase == "select":
        b, w, value = choose_white(h, state.offers, ranks)
        return [("select", b), ("place", w)], {"selected_black": value}
    check(1 <= n <= 5 and state.phase in ("place", "decision"), "bad Taraguchi phase")
    if n == 5:
        (w, value), = ranks(h, None, 1)
        if state.phase == "decision" and value > 0:
            return [("swap",)], {"black": value}
        move = w
    else:
        # The next seat can swap after a single placement. Prefer the most
        # balanced legal move, considering one root per exact board symmetry.
        options = ranks(h, n, len(set(regions(h, n).values())))
        move, value = min(options, key=lambda r: (abs(r[1]), number(r[0])))
        if state.phase == "decision" and n == 4:
            offers = frontier(h, 10, ranks)
            # Keeping Black and offering ten lets White take the worst for
            # Black. A single B5 instead gives the next participant color choice.
            utilities = {"keep": -abs(value), "swap": abs(value), "offer10": offers[-1][1]}
            action = max(utilities, key=utilities.get)
            if action == "offer10":
                return [("offer10", tuple(p for p, _ in offers))], utilities
            if action == "swap":
                return [("swap",)], utilities
            return [("keep",), ("place", move)], utilities
        # At W2/B3/W4 evaluate taking this role at the forecast balanced point.
        # This is a one-step heuristic, not a solution of every future swap.
        if state.phase == "decision" and ((value > 0 and n % 2) or (value < 0 and not n % 2)):
            return [("swap",)], {"black": value}
    prefix = [("keep",)] if state.phase == "decision" else []
    return prefix + [("place", move)], {"black": value}


def decide(state, ranks):
    """Action list and rationale; never place a stone for the other participant."""
    check(state.actor is not None, "negotiation already complete")
    h = tuple((x, y) for x, y, _ in placements(state))
    if isinstance(state, Taraguchi10):
        return taraguchi_decision(state, h, ranks)
    return classic_decision(state, h, ranks)
