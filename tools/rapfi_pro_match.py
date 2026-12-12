#!/usr/bin/env python3
"""From-empty Pro/Long Pro games. Unmodified Standard opponent plus a declared B3 root mask.

Requires trusted frozen executables on Linux. This is not a native-stock score.
No openings are supplied, so repeats measure execution variability, not independent starts.
"""
import empty_series as series
import rapfi_match as core
from rapfi_match import need

MODE = "pro-adapter-diagnostic"
LAB1 = "6600175b328f9b3cec60ef4f399b29545da3473c939dbd1f24524647e649d52b"
RADIUS = {"pro": 2, "long-pro": 3}
RESET = "YXBLOCKRESET\nINFO caution_factor 3"


def setup_profile(a):
    return series.setup_profile(a, __file__, LAB1, schema=5, mode=MODE,
                                opponent="stock-standard-with-external-B3-mask",
                                candidate="lab1-native-YX")


def request(variant, role, history):
    """At B3 send the mask before BOARD; never reject a reply then ask for another."""
    need(variant in RADIUS and role in core.ROLES, "bad seat or variant")
    ply = len(history) + 1
    if ply == 1 or ply >= 4:
        return core.decision(history, False)
    placement = core.decision(history, True)
    if role == "candidate":
        return "YX" + placement + "\n" + ("YXPRO" if variant == "pro" else "YXLONGPRO")
    if ply == 2:
        return placement
    area = range(7 - RADIUS[variant], 8 + RADIUS[variant])
    return "\n".join(["INFO caution_factor 5", "YXBLOCK",
                      *(f"{x},{y}" for x in area for y in area), "DONE", placement])


def opening_check(variant, ply, coord):
    x, y = coord
    if ply == 1:
        need(coord == [7, 7], "noncentral B1")
    if ply == 3:
        need(max(abs(x - 7), abs(y - 7)) > RADIUS[variant], "central B3")


def restore(engine):
    # No game decision here: remove the B3-only mask and restore square3_line4.
    # Engine.move has already fenced the returned coordinate.
    engine.send(RESET, core.now() + 3_000 * core.NS)
    messages = []
    marker = engine.fence(messages)
    return dict(t="restore", role="baseline", after_ply=3, command=RESET, messages=messages, **marker)


def play(journal, engines):
    variant = journal.m["variant"]
    color_lab = journal.start["candidate_color"]
    for ply in (1, 2, 3):
        color = 1 + (ply-1)%2
        role = "candidate" if color == color_lab else "baseline"
        info = dict(ply=ply, color=color, role=role)
        command = request(variant, role, journal.moves)
        journal.intend(command, **info)
        row = engines[role].move(command)
        journal.write(dict(t="move", **info, **row))
        opening_check(variant, ply, row["xy"])
        need(not journal.put(row["xy"]), "terminal opening")
        if ply == 3 and role == "baseline":
            journal.active = "restoring stock B3 settings"
            journal.write(restore(engines[role]))
    return journal.finish(engines, color_lab, initial=core.ROLES)


if __name__ == "__main__":
    series.main(__doc__, RADIUS, setup_profile, core.Engine, play, native_stock=False)
