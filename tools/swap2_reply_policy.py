"""Independent controller replay and opening-only proxy for Swap2 Reply v1."""
from hashlib import shake_256

from check_pro import check, coord

DOMAIN = b"gomoku-lab/swap2-reply-v1/"
COUNT, EXTRA_CAP = 64, 128
DEPTH, JUDGE = 10, 14


def board_key(h):
    """Board D4 only. Keep edges and colors; no translation or color exchange."""
    images = []
    for t in range(8):
        cells = []
        for i, (x, y) in enumerate(h):
            if t >= 4:
                x = 14-x
            for _ in range(t % 4):
                x, y = 14-y, x
            cells.append((i % 2, x, y))
        images.append(tuple(sorted(cells)))
    return min(images)


def fixtures(book, coverage=False):
    """Deterministic geometry, never score-filtered. Distinct B/W/B prefixes."""
    used = {board_key(h) for h in book}
    rows = []
    for phase in ("paired", "coverage"):
        rows = []
        for i in range(COUNT if phase == "paired" else EXTRA_CAP):
            n = 3 if phase == "coverage" or i < 48 else 5
            attempt = 0
            while True:
                # Three geometric strata: whole board; local 7x7 box (including
                # edges); separated Black points with White near the middle.
                key = DOMAIN + f"{phase}/{i}/{attempt}".encode()
                data = shake_256(key).digest(16)
                x0, y0 = data[14] % 9, data[15] % 9
                h = []
                for k in range(n):
                    a, b = data[2*k], data[2*k+1]
                    if i % 3 == 1:
                        p = (x0 + a % 7, y0 + b % 7)
                    elif i % 3 == 2 and k == 1:
                        p = (5 + a % 5, 5 + b % 5)
                    else:
                        p = (a % 15, b % 15)
                    h.append(p)
                attempt += 1
                if len(set(h)) != n or board_key(h[:3]) in used:
                    continue
                if i % 3 == 2 and max(abs(a-b) for a, b in zip(h[0], h[2])) < 4:
                    continue
                used.add(board_key(h[:3]))
                rows.append(tuple(h))
                break
        if phase == "paired" and not coverage:
            break
    return rows


def cell(p):
    return 15*p[1]+p[0]


def decode(n):
    check(type(n) is int and 0 <= n < 225, "invalid reply coordinate")
    return n % 15, n // 15


def moves(h, answer):
    if answer == "SWAP":
        return ()
    placed = tuple(coord(m) for m in answer.split())
    check(" ".join("%d,%d" % p for p in placed) == answer, "noncanonical reply")
    check(len(placed) == 1 or len(placed) == 2 and len(h) == 3, "illegal extension")
    check(len(set(h+placed)) == len(h) + len(placed), "reused occupied point")
    return placed


def unpack_window(event, name, target):
    check(len(event) == 14 and event[0] == name and event[1] == str(target), "bad trace width")
    row = list(map(int, event[2:]))
    return [row[i:i+3] for i in range(0, 12, 3)]


def direct_policy(h, d, window):
    """Mirror documented inequalities, not a second native board evaluation."""
    check(len(window) == 4 and all(len(r) == 3 for r in window), "incomplete root history")
    values = [r[0] for r in window]
    white = [r[1] for r in window]
    for _, w, b in window:
        check(decode(w) not in h, "white root occupied")
        check(b == -1 or decode(b) not in h+(decode(w),), "bad PV reply")
    swap = values[-1] < 0
    if any(abs(v) >= 29500 for v in values):
        return swap, None, None
    low, high = min(values), max(values)
    if sum(v < 0 for v in values) >= 3 and low + high < 0:
        swap = True
    elif sum(v > 0 for v in values) >= 3 and low + high > 0 and len(set(white)) == 1:
        swap = False
    pair = None
    if len(h) == 3 and d >= 7 and low < 0 < high:
        valid = [(abs(v), -i, (w, b)) for i, (v, w, b) in enumerate(window) if b >= 0]
        if valid:
            pair = min(valid)[2]
    return swap, max(low, -high), pair


def validate(h, base, off, on, confirm, depth=DEPTH):
    """Compare equal-depth, cleared, one-thread decisions, including disabled mode."""
    check(not base["events"] and not off["events"], "option-off invoked receiver")
    check(base["window"] == off["window"] == on["window"]
          and base["answer"] == off["answer"], "direct search or option-off drift")
    check(all(r["depth"] == depth and 0 < r["ns"] <= 20_000_000_000
              for r in (base, off, on)), "unequal depth or expired actor clock")
    native = base["window"][-1]
    check(moves(h, base["answer"]) == (() if native[0] < 0 else (decode(native[1]),)),
          "native sign or move mismatch")
    return validate_action(h, on, confirm, depth)


def validate_action(h, on, confirm, depth=DEPTH):
    """Replay one candidate action, including the non-scored coverage stream."""
    check(on["depth"] == depth and 0 < on["ns"] <= 20_000_000_000, "invalid observation depth/clock")
    w = on["window"]
    native = w[-1]
    swap, lower, pair = direct_policy(h, depth, w)
    events = on["events"]
    check(len(events) in (2, 4) and unpack_window(events[0], "SWAP2_DIRECT", depth) == w,
          "inconsistent search telemetry")
    chosen = () if swap else (decode(native[1]),)
    reason = "native" if lower is None else "direct"
    if pair is not None:
        check(len(events) == 4 and len(events[1]) == 5 and events[1][0] == "SWAP2_PROBE"
              and list(map(int, events[1][1:4])) == [depth-2, *pair],
              "missing or unexpected confirmation candidate")
        check(0 < int(events[1][4]) < 20_000, "new or missing clock on confirmation")
        q = unpack_window(events[2], "SWAP2_EXTRA", depth-2)
        check(confirm and confirm["window"] == q and confirm["depth"] == depth-2,
              "confirmation did not reproduce with clean Lab 1")
        hp = h + tuple(map(decode, pair))
        check(tuple(map(tuple, confirm["pos"])) == hp and not confirm["events"]
              and moves(hp, confirm["answer"]) == (decode(q[-1][1]),)
              and 0 < confirm["ns"] <= 20_000_000_000, "wrong confirmation root or budget")
        direct_policy(hp, depth-2, q)
        check(on["empty_tt"], "speculative transposition data survived")
        danger = max(abs(v) for v, _, _ in q)
        reason = "incomplete" if danger >= 29500 else "decline"
        if -danger > lower:
            chosen, reason = tuple(map(decode, pair)), "better"
    else:
        check(len(events) == 2 and confirm is None, "probe without ambiguity")
    check(moves(h, on["answer"]) == chosen, "wrong final action")
    kind = ("swap", "keep", "offer")[len(chosen)]
    check(events[-1] == ["SWAP2_REPLY", str(len(h)), reason, kind], "wrong action trace")
    return kind


def judge_target(h, answer):
    """One recipient's utility. After its offer the opponent chooses either color."""
    extra = moves(h, answer)
    return h+extra, JUDGE-len(extra)


def utility(h, answer, judge, shift=0):
    pos, expected = judge_target(h, answer)
    check(judge["depth"] == expected and tuple(map(tuple, judge["pos"])) == pos,
          "judge position or horizon mismatch")
    score = judge["window"][-1-shift][0]
    return -abs(score) if len(pos) == len(h)+2 else -score


def compare(rows):
    check(len(rows) == COUNT, "partial fixed set")
    changed = [r for r in rows if r["base"]["answer"] != r["on"]["answer"]]
    result = {}
    for shift in (0, 1):
        delta = []
        for row in changed:
            h = tuple(map(tuple, row["h"]))
            values = [utility(h, row[role]["answer"], row["judge"][role], shift)
                      for role in ("base", "on")]
            delta.append(values[1]-values[0])
        result[str(JUDGE-shift)] = dict(better=sum(x > 0 for x in delta),
                                        worse=sum(x < 0 for x in delta),
                                        equal=COUNT-sum(x != 0 for x in delta),
                                        net=sum(delta), mean_delta=sum(delta)/COUNT)
    primary = result[str(JUDGE)]
    # A screening criterion, not a strength certificate. Never enable by default.
    favorable = len(changed) >= 4 and primary["better"] > primary["worse"] \
        and primary["net"] > 0 and result[str(JUDGE-1)]["net"] >= 0
    return dict(changed=len(changed), by_depth=result, positive_screen=favorable)
