#!/usr/bin/env python3
"""Two live SWAP2BOARD engines, first seat reversed per pair. Diagnostic, not colour-paired."""
import select

import empty_series as series
import rapfi_match as core
from rapfi_match import need

MODE = "swap2-native-diagnostic"
BINARY = "7d0b1e31848bf2819ad67ac4b921c648d57d25b782cfd071cbfcd68b722260be"


def setup_profile(a):
    return series.setup_profile(a, __file__, BINARY, schema=6, mode=MODE,
                                opponent="stock-native-swap2", candidate="lab1-ranked-swap2")


def request(role, moves):
    need(role in core.ROLES and len(moves) in (0, 3, 5), "invalid negotiation stage")
    # Only the offer search emits risks; suppress verbose search lines for both responders.
    prefix = ["INFO swap2_policy 1"] if role == "candidate" else []
    detail = 2 if role == "candidate" and not moves else 0
    tags = [f"{x},{y},{1+i%2}" for i, (x, y) in enumerate(moves)]
    return "\n".join(prefix + [f"INFO show_detail {detail}", "SWAP2BOARD", *tags, "DONE"])


def exchange(before, reply, role):
    need(before in (0, 3, 5) and role in core.ROLES, "bad stage")
    if reply == "SWAP":
        need(before > 0, "swap before any stones")
        return [], role
    tokens = reply.split(" ")
    need(len(tokens) in {0: (3,), 3: (1, 2), 5: (1,)}[before]
         and all(core.COORD.fullmatch(t) for t in tokens), "malformed Swap2 response")
    coords = [list(map(int, t.split(","))) for t in tokens]
    if len(tokens) == 1:
        # This player has just placed a white stone; the opponent takes black.
        return coords, next(r for r in core.ROLES if r != role)
    return coords, None


def reset_command(role):
    prefix = ["INFO swap2_policy 0"] if role == "candidate" else []
    return "\n".join(prefix + ["INFO show_detail 0", "INFO rule 1", "YXHASHCLEAR", "RESTART"])


class Engine(core.Engine):
    def negotiate(self, command):
        need(not self.buf and not select.select([self.out], [], [], 0)[0], "unsolicited data")
        messages = []
        start = core.now()
        end = start + self.m["turn_ms"] * core.NS
        self.send(command, end)
        row = self.receive(end, messages)
        need(row, "opening timeout")
        at, reply = row
        diag = self.fence(messages)
        need(not any("No available opening" in line for line in messages), "missing book")
        return dict(reply=reply, messages=messages, start_ns=start, read_ns=at,
                    elapsed_ns=at-start, **diag)

    def reset(self):
        # No position or player choice is sent while the clock is stopped.
        command = reset_command(self.role)
        end = core.now() + 30_000 * core.NS
        self.send(command, end)
        messages = []
        row = self.receive(end, messages)
        need(row and row[1] == "OK" and "MESSAGE Transposition table cleared." in messages,
             "unconfirmed post-opening reset")
        diag = self.fence(messages)
        return dict(t="reset", role=self.role, command=command, messages=messages, reply="OK", **diag)


def play(journal, engines):
    first = "candidate" if journal.start["candidate_seat"] == 1 else "baseline"
    second = next(r for r in core.ROLES if r != first)
    for role in (first, second, first):
        before = len(journal.moves)
        info = dict(role=role, before=before)
        command = request(role, journal.moves)
        journal.intend(command, **info)
        row = engines[role].negotiate(command)
        journal.write(dict(t="choice", **info, **row))
        points, black = exchange(before, row["reply"], role)
        for xy in points:
            need(not journal.put(xy), "terminal opening")
        if black:
            break
    need(black is not None, "unresolved ownership")
    color_lab = 1 if black == "candidate" else 2
    journal.write(dict(t="ownership", black=black, candidate_color=color_lab, plies=len(journal.moves)))
    for role in core.ROLES:
        journal.active = role + " reset"
        journal.write(engines[role].reset())
    return journal.finish(engines, color_lab)


if __name__ == "__main__":
    series.main(__doc__, ("swap2",), setup_profile, Engine, play, native_stock=True)
