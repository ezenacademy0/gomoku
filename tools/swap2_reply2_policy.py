"""Reproducible seed construction, cold-root price replay and independent gates."""
from hashlib import shake_256

from check_pro import check
from swap2_reply_policy import (DEPTH, JUDGE, board_key, cell, compare, decode,
                                fixtures as legacy, moves, unpack_window, utility)

DOMAIN = b"gomoku-lab/swap2-reply-v2/"
MIX = ("geometry", "stock-balanced")
PER, H3, CAP, GENERATE, WHITE = 32, 24, 128, 7, 8
BUDGET, RESERVE = 20_000, 15


def coords(h):
    return tuple(map(tuple, h))


def pairkeys(h):
    # Earlier B1 and B3 are interchangeable for *exclusion*, never for play.
    return {board_key((h[k], h[1])) for k in (0, 2)}


class Design:
    """Each stock query is fixed before seeing its response; no score filtering."""
    def __init__(self, book):
        self.seen, self.pairs = set(), set()
        for h in book + legacy(book) + legacy(book, coverage=True):
            self.include(h)
        check(len(self.seen) == 201, "unexpected predecessor corpus")

    def include(self, h):
        k = board_key(h[:3])
        check(len(set(h)) == len(h) and k not in self.seen, "duplicate or invalid diagram")
        self.seen.add(k)
        self.pairs.update(pairkeys(h))

    def prefix(self, phase, index):
        check(phase in MIX+("coverage",), "stratum")
        raw = phase == MIX[0]
        n = (3 if index < H3 else 5) if raw else 2
        for attempt in range(10000):
            data = shake_256(DOMAIN + f"{phase}/{index}/{attempt}".encode()).digest(16)
            x0, y0 = data[14] % 9, data[15] % 9
            h = []
            for k in range(n):
                a, b = data[2*k:2*k+2]
                p = (x0 + a % 7, y0 + b % 7) if index % 2 else (a % 15, b % 15)
                h.append(p)
            h = tuple(h)
            if len(set(h)) != n:
                continue
            # For generated triples exclude even a possible D4 collision
            # *before* asking stock to supply B3. Never discard a bad score.
            if (board_key(h[:3]) in self.seen if raw else board_key(h) in self.pairs):
                continue
            return h
        raise ValueError("no legal geometric prefix")


def schedule():
    for group in MIX+("coverage",):
        for i in range(CAP if group == "coverage" else PER):
            yield group, i


def statuses(root, lock):
    """Scores are side-to-move, so negate at the committed White child."""
    final_white = root[-1][1]
    whites, blacks = [], []
    for (a, w, _), (r, _, _) in zip(root, lock):
        k = -r
        whites.append(min(a, k) if w == final_white else k)
        blacks.append(-max(a, k))
    low_w, low_b = min(whites), min(blacks)
    swap = root[-1][0] < 0
    if low_b > low_w and sum(b > w for b, w in zip(blacks, whites)) >= 3:
        swap = True
    if low_w > low_b and sum(w > b for b, w in zip(blacks, whites)) >= 3:
        swap = False
    return low_w, low_b, swap


def ordinary(w):
    return len(w) == 4 and all(abs(v) < 29500 for v, _, _ in w)


def audit(w):
    values = [s[0] for s in w]
    return ordinary(w) and (len({s[1] for s in w}) > 1 or min(values) < 0 < max(values))


def price_action(h, on, ref):
    """Reconstruct the decision without trusting native floors or pair flags.

    ref(step, position, depth) returns the corresponding cold unpatched Lab 1 trace.
    It is called only for the stages the public rule requires.
    """
    root = on["window"]
    events = iter(on["events"])
    check(unpack_window(next(events), "SWAP2_DIRECT", DEPTH) == root, "primary mismatch")
    white = decode(root[-1][1])
    fixed = h + (white,)
    native = () if root[-1][0] < 0 else (white,)
    chosen, reason = native, "native"
    last, previous = 0, BUDGET
    used = []

    def stage(key, tag, position, depth):
        nonlocal last, previous
        row = ref(key, position, depth)
        used.append(key)
        launch = next(events)
        black = cell(position[-1]) if key == "confirm" else -1
        check(len(launch) == 7 and launch[:5] == ["SWAP2_START", key, str(depth),
              str(cell(white)), str(black)], "wrong speculative root")
        elapsed, left = map(int, launch[5:])
        check(last <= elapsed <= on["ns"]//1_000_000 + 2 and 40 <= left < previous
              and left + elapsed <= BUDGET-RESERVE, "not a shared residual clock")
        last, previous = elapsed, left
        win = unpack_window(next(events), tag, depth)
        check(row["window"] == win and row["depth"] == depth and coords(row["pos"]) == position,
              "cold engine replay mismatch")
        check(not row["events"] and moves(position, row["answer"]) == (decode(win[-1][1]),),
              "wrong cold move")
        return win

    if audit(root):
        locked = stage("lock", "SWAP2_LOCK", fixed, DEPTH-1)
        reason = "incomplete"
        if ordinary(locked):
            low_w, low_b, swap = statuses(root, locked)
            check(next(events) == ["SWAP2_FLOORS", str(low_w), str(low_b), str(int(swap))],
                  "floor or direct decision")
            chosen, reason = (() if swap else (white,)), "locked"
            if len(h) == 3 and max(low_w, low_b) < 0:
                generated = stage("balance", "SWAP2_BALANCE", fixed, max(5, DEPTH//2))
                if not ordinary(generated):
                    chosen, reason = native, "incomplete"
                else:
                    black = decode(generated[-1][1])
                    q = stage("confirm", "SWAP2_EXTRA", fixed+(black,), DEPTH-2)
                    if not ordinary(q):
                        chosen, reason = native, "incomplete"
                    elif -max(abs(t[0]) for t in q) > max(low_w, low_b):
                        chosen, reason = (white, black), "better"
                    else:
                        reason = "decline"
        check(on["empty_tt"] is True, "scratch TT not cleared")
    kind = ("swap", "keep", "offer")[len(chosen)]
    check(list(events) == [["SWAP2_REPLY", str(len(h)), reason, kind]], "wrong action trace")
    check(moves(h, on["answer"]) == chosen, "action and ownership mismatch")
    return kind, used


def side(h, answer, other):
    """Actual candidate seat and final color. Opponent chooses after a pair."""
    r = moves(h, answer)
    if len(r) == 2:
        color = "white" if other == "SWAP" else "black"
    else:
        color = "white" if r else "black"
    return dict(seat=2 if len(h) == 3 else 1, final_color=color)


def stratum(rows):
    changed = [r for r in rows if r["base"]["answer"] != r["on"]["answer"]]
    out = dict(n=len(rows), changed=len(changed), locks=sum("lock" in r["ref"] for r in rows),
               balances=sum("balance" in r["ref"] for r in rows),
               confirmations=sum("confirm" in r["ref"] for r in rows),
               offers=sum(r["kind"] == "offer" for r in rows))
    out["ownership"] = {f"seat{s}_{c}": sum(x["owner"] == dict(seat=s, final_color=c) for x in rows)
                        for s in (1,2) for c in ("black","white")}
    for shift in (0, 1):
        deltas = []
        for r in changed:
            h = coords(r["h"])
            old, new = [utility(h, r[k]["answer"], r["judge"][k], shift) for k in ("base","on")]
            deltas.append(new-old)
        out[f"d{JUDGE-shift}"] = dict(better=sum(x > 0 for x in deltas),
                                        worse=sum(x < 0 for x in deltas),
                                        equal=len(rows)-sum(x != 0 for x in deltas),
                                        net=sum(deltas))
    return out


def result(rows, anchors, coverage, colors):
    primary = compare(rows)
    strata = {g:stratum([r for r in rows if r["group"] == g]) for g in MIX}
    check(all(a["n"] == PER for a in strata.values()), "incomplete primary stratum")
    primary["pooled_gate_only"] = primary.pop("positive_screen")
    screen = primary["pooled_gate_only"] and strata[MIX[0]]["d14"]["net"] >= 0
    return dict(t="result", games=0, qualification=False, primary=primary,
                strata=strata, positive_screen=screen,
                anchors=dict(n=len(anchors), offers=sum(r["kind"] == "offer" for r in anchors),
                             changed=sum(r["base"]["answer"] != r["on"]["answer"] for r in anchors)),
                coverage=dict(n=len(coverage), offers=sum(r["kind"] == "offer" for r in coverage)),
                witnessed_pair_colors=sorted(colors))
