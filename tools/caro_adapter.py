"""Exact, symmetric, 15x15 Caro adjudication and two root policies.

All coordinates are [x, y], zero based; the history is chronological, Black first.
The caller supplies exactly one legal proposal, e.g. from Rapfi Standard. That
proposal is not a Caro evaluation. No engine judgement can terminate the game.
"""
from __future__ import annotations

RULE = "caro-exact5-enemy-caps"
SIZE = 15
CELLS = SIZE * SIZE
ALL = (1 << CELLS) - 1
POLICIES = ("forced", "fork3")


def _check(ok, why):
    if not ok:
        raise ValueError(why)


def _at(x, y):
    if 0 <= x < SIZE and 0 <= y < SIZE:
        return 1 << (y * SIZE + x)
    return 0  # The board edge is not an opposing stone.


def _bit(xy):
    _check(type(xy) is list and len(xy) == 2 and
           all(type(i) is int and 0 <= i < SIZE for i in xy), "bad coordinate")
    return _at(*xy)


def _xy(bit):
    i = bit.bit_length() - 1
    return [i % SIZE, i // SIZE]


def _bits(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


def _coords(mask):
    return [_xy(bit) for bit in _bits(mask)]


def _windows():
    for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
        for x in range(SIZE):
            for y in range(SIZE):
                if not _at(x + 4 * dx, y + 4 * dy):
                    continue
                five = sum(_at(x + k * dx, y + k * dy) for k in range(5))
                ends = _at(x - dx, y - dy) | _at(x + 5 * dx, y + 5 * dy)
                yield five, ends


WINDOWS = tuple(_windows())
THROUGH = {p: [] for p in _bits(ALL)}
for _five, _ends in WINDOWS:
    for _p in _bits(_five):
        THROUGH[_p].append((_five, _ends))


def _capped(ends, enemy):
    return (ends & enemy).bit_count() == 2


def _classify(own, enemy, p):
    """A legal move may be an overline, a dead five, or both on different axes."""
    won = capped = overline = False
    stones = own | p
    for five, ends in THROUGH[p]:
        if five & stones != five:
            continue
        if ends & stones:
            overline = True
        elif _capped(ends, enemy):
            capped = True
        else:
            won = True
    return {"win": won, "capped_five": capped, "overline": overline}


def position(history):
    """Return stones from the next player's perspective. Refuse finished inputs."""
    _check(type(history) is list and len(history) < CELLS, "bad or full history")
    own, enemy = 0, 0
    for xy in history:
        p = _bit(xy)
        _check(not (p & (own | enemy)), "occupied history point")
        _check(not _classify(own, enemy, p)["win"], "terminal history")
        own, enemy = enemy, own | p
    return own, enemy


def _live(own, enemy, missing):
    """Yield a gap mask and the possible additional single-stone cap."""
    for five, ends in WINDOWS:
        if five & enemy or ends & own or _capped(ends, enemy):
            continue
        gaps = five & ~own
        if gaps.bit_count() != missing:
            continue
        # A single cap works iff the opposite end already has an enemy stone.
        cap = (ends & ~enemy) if ends.bit_count() == 2 and ends & enemy else 0
        yield gaps, cap


def _threats(own, enemy):
    wins, replies = 0, ALL & ~(own | enemy)
    # A non-winning defender can only occupy the gap or add the second cap.
    # Intersect the sets per LINE, not just per distinct gap. Adding a defender
    # cannot create a new completion for the attacker.
    for gap, cap in _live(own, enemy, 1):
        wins |= gap
        replies &= gap | cap
    return wins, replies


def _forks(own, enemy, allowed):
    """Exact win in three plies, assuming no immediate win for 'own'.

    The first move must neutralize every immediate enemy win. A subsequent
    completion has to contain that new stone (otherwise it already existed).
    Enumerate windows two stones short and intersect all valid second-ply
    defences against each first move. No defence means at least one completion
    survives EVERY legal reply, including an outer cap rather than a gap.
    """
    defences = {}
    for gaps, cap in _live(own, enemy, 2):
        for first in _bits(gaps & allowed):
            defences[first] = defences.get(first, ALL) & ((gaps ^ first) | cap)
    return sum(first for first, replies in defences.items() if not replies)


def _choose(mask, proposal):
    if proposal & mask:
        return proposal

    def rank(bit):
        x, y = _xy(bit)
        return (x - 7) ** 2 + (y - 7) ** 2, y, x

    return min(_bits(mask), key=rank)


def decide(history, proposal, policy):
    """Check a proposal before any possible override. Return a JSON-safe record."""
    _check(policy in POLICIES, "unknown Caro policy")
    own, enemy = position(history)
    raw = _bit(proposal)
    _check(not (raw & (own | enemy)), "occupied proposal")
    win, _ = _threats(own, enemy)
    threats, safe = _threats(enemy, own)
    forks = _forks(own, enemy, safe) if policy == "fork3" and not win and safe else 0
    if win:
        selected, reason = _choose(win, raw), "win-now"
    elif forks:
        selected, reason = _choose(forks, raw), "forced-win-in-three"
    elif threats and safe:
        selected, reason = _choose(safe, raw), "parry"
    else:
        # No defence is not itself a terminal result. Play the proposal and
        # wait until a genuine five is actually placed. Dead fives are legal.
        selected, reason = raw, "no-parry" if threats else "proposal"
    placed = _classify(own, enemy, selected)
    _check(placed["win"] == bool(win), "inconsistent Caro adjudication")
    return {"policy": policy, "proposal": _xy(raw), "xy": _xy(selected),
            "reason": reason, "override": raw != selected, "placed": placed,
            "proposal_self": _classify(own, enemy, raw),
            "proposal_opponent": _classify(enemy, own, raw),
            "winning_moves": _coords(win), "enemy_wins": _coords(threats),
            "parries": _coords(safe) if threats else None, "fork3": _coords(forks)}
