#!/usr/bin/env python3
"""Native Swap2 Reply-v2 vs frozen development stock. Empty boards, seats 1/2, no qualification."""
from pathlib import Path
import select

import empty_series as series
import rapfi_match as core
from rapfi_match import need

BINARY = "f6e9198208de5c909abfa60b2e04a8b78c8d4ebad77348262249fa4bd50d415e"
MODE = "swap2-reply2-native-500ms"
SERIES_PIN = "4da55144fb5cc801e161fb41935c3851fef30a1bb8492d366a369501a280b039"


def setup_profile(a):
    need(a.variant == "swap2" and a.pairs == 1 and a.stop_after is None, "exactly two seats")
    need((a.threads, a.hash_kib, a.turn_ms, a.margin_ms) == (1,16384,500,150),
         "one fixed common profile")
    need(core.filehash(Path(series.__file__)) == SERIES_PIN, "changed series driver")
    m, raw = series.setup_profile(a, __file__, BINARY, schema=42, mode=MODE,
                                  opponent="stock-native-swap2", candidate="lab1-reply2-native")
    need(len(m["cpus"]) == 1, "pin to exactly one logical CPU")
    if not a.prepare_only:
        # A torn or already started trial is retained, not replaced or reopened.
        out = a.output
        need(not list(out.glob("game-*")) and not (out/"summary.json").exists()
             and (out/".lock").stat().st_size == 0, "this pair already started")
    return m, raw


def opening_command(role, moves):
    need(role in core.ROLES and len(moves) in (0,3,5), "bad negotiation stage")
    # Equal verbosity. No seed, policy, node limit or depth restriction for either side.
    opts = ["INFO swap2_reply 2"] if role == "candidate" else []
    return "\n".join([*opts, "INFO show_detail 2", "SWAP2BOARD",
                     *[f"{x},{y},{1+i%2}" for i,(x,y) in enumerate(moves)], "DONE"])


def reset_command(role):
    opts = ["INFO swap2_reply 0"] if role == "candidate" else []
    return "\n".join([*opts, "INFO show_detail 0", "INFO rule 1", "YXHASHCLEAR", "RESTART"])


def exchange(h, text, actor):
    need(h in (0,3,5) and actor in core.ROLES, "unexpected choice")
    if text == "SWAP":
        need(h > 0, "initial swap")
        return [], actor
    words = text.split(" ")
    need(len(words) in {0:(3,), 3:(1,2), 5:(1,)}[h] and all(core.COORD.fullmatch(s) for s in words),
         "malformed placement")
    points = [list(map(int, word.split(","))) for word in words]
    # All three initial stones or a two-stone extension leave final ownership open.
    if len(points) == 1:
        return points, ("baseline" if actor == "candidate" else "candidate")
    return points, None


class Engine(core.Engine):
    def negotiate(self, command):
        need(not self.buf and not select.select([self.out], [], [], 0)[0], "unsolicited opening data")
        info, messages = [], []
        start = core.now()
        deadline = start + self.m["turn_ms"]*core.NS
        self.send(command, deadline)
        while True:
            row = self.receive(deadline, messages)
            need(row, "opening timeout")
            at, text = row
            if not text.startswith("INFO "):
                break
            need(len(info) < 4096 and len(text) < 4096, "excessive detail")
            info.append(text)
        # No per-search write, fence, logging or clock reset before the actionable line.
        diag = self.fence(messages)
        need(not any("No available opening" in line for line in messages), "missing book")
        return dict(reply=text, info=info, messages=messages, start_ns=start, read_ns=at,
                    elapsed_ns=at-start, idle_ns=core.now(), **diag)

    def reset_opening(self):
        command = reset_command(self.role)
        messages = []
        start = core.now()
        end = start+30_000*core.NS
        self.send(command, end)
        row = self.receive(end, messages)
        need(row and row[1] == "OK" and "MESSAGE Transposition table cleared." in messages,
             "unconfirmed symmetric clear")
        diag = self.fence(messages)
        return dict(t="reset", role=self.role, command=command, messages=messages, reply="OK",
                    start_ns=start, read_ns=row[0], elapsed_ns=row[0]-start, idle_ns=core.now(), **diag)

    def move(self, command):
        record = super().move(command)
        return dict(record, idle_ns=core.now())


def play(journal, engines):
    seat = journal.start["candidate_seat"]
    first, second = ("candidate","baseline") if seat == 1 else ("baseline","candidate")
    black = None
    for actor in (first, second, first):
        before = len(journal.moves)
        meta = dict(role=actor, before=before)
        command = opening_command(actor, journal.moves)
        journal.intend(command, **meta)
        rec = engines[actor].negotiate(command)
        journal.write(dict(t="choice", **meta, **rec))
        points, black = exchange(before, rec["reply"], actor)
        for xy in points:
            need(not journal.put(xy), "terminal negotiation")
        if black is not None:
            break
    need(black is not None, "unresolved colors")
    color = 1 if black == "candidate" else 2
    journal.write(dict(t="ownership", black=black, candidate_color=color,
                       candidate_seat=seat, plies=len(journal.moves)))
    for role in core.ROLES:
        journal.active = role + " reset"
        journal.write(engines[role].reset_opening())
    # Both players receive the complete true chronology on their first ordinary
    # turn (inside that clock), never a preselected continuation or a stale TURN.
    return journal.finish(engines, color)


if __name__ == "__main__":
    series.main(__doc__, ("swap2",), setup_profile, Engine, play, native_stock=True)
