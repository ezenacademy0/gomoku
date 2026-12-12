"""Independent Renju placement adjudicator, RIF sections 3 and 9.1–9.3.

This is a host-side referee; it never calls a competitor or reuses its board
code. The caller arbitrates clock, opening, color, draw and terminal state.
Public grid is board[y][x]: 0 empty, 1 black, 2 white.
https://www.renju.net/rifrules/
"""
from functools import lru_cache

AXES = ((1, 0), (0, 1), (1, 1), (1, -1))


def classify(board, x, y, color):
    """Classify one proposed placement without mutating the source position."""
    n = len(board)
    if n < 1 or any(len(row) != n for row in board):
        raise ValueError("square nonempty board required")
    if color not in (1, 2):
        raise ValueError("color must be 1 or 2")
    if not (0 <= x < n and 0 <= y < n):
        return "out_of_bounds"
    if board[y][x]:
        return "occupied"
    black = frozenset((xx, yy) for yy, row in enumerate(board)
                      for xx, stone in enumerate(row) if stone == 1)
    white = frozenset((xx, yy) for yy, row in enumerate(board)
                      for xx, stone in enumerate(row) if stone == 2)

    def step(p, d, t):
        return p[0] + d[0]*t, p[1] + d[1]*t

    def span(stones, p, d):
        lo, hi = -1, 1
        while step(p, d, lo) in stones:
            lo -= 1
        while step(p, d, hi) in stones:
            hi += 1
        return frozenset(step(p, d, i) for i in range(lo+1, hi))

    def valid_blank(p, stones):
        return (0 <= p[0] < n and 0 <= p[1] < n
                and p not in white and p not in stones)

    def nearby_blanks(p, d, stones, radius):
        return (q for k in range(-radius, radius+1) if k and
                valid_blank(q := step(p, d, k), stones))

    @lru_cache(maxsize=4096)
    def adjudicate(existing, p):
        made = existing | {p}
        runs = [len(span(made, p, d)) for d in AXES]
        if 5 in runs:
            return "win"      # Exact five takes precedence over simultaneous foul
        if max(runs) >= 6:
            return "overline"
        # A four is identified by its four stones (not winning endpoint).
        # Complete every nearby blank, see whether the resulting *exact* five
        # includes our just-played p, and keep the four supporting stones.
        fours = set()
        for d in AXES:
            for q in nearby_blanks(p, d, made, 4):
                group = span(made | {q}, q, d)
                if len(group) == 5 and p in group:
                    fours.add(group - {q})
        if len(fours) >= 2:
            return "double_four"

        # An extension must produce an actual contiguous straight four with
        # two distinct exact-five endpoints. A completion making any exact
        # five NOW is not an extension of a three (RIF definition of THREE).
        threes = {}
        for d in AXES:
            for q in nearby_blanks(p, d, made, 3):
                trial = made | {q}
                line = span(trial, q, d)
                if len(line) != 4 or p not in line:
                    continue
                ends = {step(s, d, t) for s in line for t in (-1, 1)} - line
                if (len(ends) == 2 and all(valid_blank(e, trial) and
                        len(span(trial | {e}, e, d)) == 5 for e in ends)):
                    threes.setdefault(line - {q}, set()).add(q)
        if len(threes) >= 2:
            # A visually open three can be fake. Test its extensions using the
            # *same* complete rule recursively. Every level increases occupancy.
            actual = 0
            for choices in threes.values():
                if any(adjudicate(made, q) == "legal" for q in choices):
                    actual += 1
                if actual >= 2:
                    return "double_three"
        return "legal"

    if color == 2:
        made = white | {(x,y)}
        return "win" if any(len(span(made, (x,y), d)) >= 5 for d in AXES) else "legal"
    return adjudicate(black, (x,y))


def judge_move(board, x, y, color):
    """Simple host result: 'continue', 'win', or 'illegal'."""
    return {"legal": "continue", "win": "win"}.get(classify(board,x,y,color), "illegal")
