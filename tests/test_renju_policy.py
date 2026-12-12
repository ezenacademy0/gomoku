"""Synthetic protocol-independent policy tests. Not engine evidence."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from renju_negotiate import audit, live_event, metadata, pack, settlement
from renju_openings import fifth_orbit_key
from renju_policy import (CENTER, RULES, apply, board_ok, decide, fresh, number, phase, point,
                          regions, snapshot, triples)


class Synthetic:
    """Unambiguous conditional engine scores, including selectable exchange paths."""
    def __init__(self, mode):
        self.mode = mode
        self.calls = []

    def query(self, h, limit, count, handoff, deadline):
        self.calls.append((h, limit, count, handoff, deadline))
        rows, seen = [], set()
        for p, orbit in regions(h, limit).items():
            if len(h) == 4 and limit is None:
                orbit = fifth_orbit_key(h[::2], h[1::2], p)
            if orbit in seen:
                continue
            seen.add(orbit)
            i = len(rows)
            if len(h) == 4 and limit is None:
                if self.mode == "yamaguchi":
                    v = 8-i  # ninth option is closest to zero
                elif self.mode == "soosyrv8":
                    v = 13-2*i  # +1/-1, earlier declaration 7
                elif self.mode == "offer10":
                    v = 100-i
                else:
                    v = -20-i
            elif self.mode == "allswap":
                v = 5 if len(h) % 2 else -5
            elif len(h) == 5:
                v = -number(h[-1])
            else:
                v = 0
            if len(h) == 6:
                try:
                    board_ok(tuple((*q, 1+j%2) for j, q in enumerate(h+(p,))))
                except ValueError:
                    continue
            rows.append([number(p), -v if len(h) % 2 else v, 8+i])
            if len(rows) == count:
                break
        assert len(rows) == count
        return [max(rows, key=lambda r: r[1])[0], rows]


def receipt(rule, mode=None):
    ids = {s: dict(role="candidate" if s == "A" else "baseline", sha256=s.lower()*64,
                   about='name="Rapfi", version="0.44.01", author="fixture", country="XX"')
           for s in ("A", "B")}
    record = metadata(rule, "A", 20_000, ids)
    engines = {s: Synthetic(mode or rule) for s in ids}
    state, events = fresh(rule), []
    while state is not None:
        if state.actor is None:
            record["handoff"] = settlement(state, "A")
        proc = engines[state.actor or state.black]
        previous = len(proc.calls)
        ev, state = live_event(state, proc, 20_000)
        calls = proc.calls[previous:]
        assert len({c[-1] for c in calls}) <= 1  # shared absolute deadline
        assert len(calls) == len(ev["queries"])
        events.append(ev)
    assert all(engine.calls for engine in engines.values())
    assert engines[record["handoff"]["black"]].calls[-1][3]
    record["events"] = events
    return json.loads(pack(record))


class Policy(unittest.TestCase):
    def test_geometry_and_bounds(self):
        self.assertEqual(len(triples()), 26)
        self.assertEqual(len(set(regions((CENTER,), 1).values())), 2)
        self.assertEqual(len(regions((CENTER,), 1)), 8)
        self.assertEqual([point(i) for i in (0, 112, 224)], [(0, 0), CENTER, (14, 14)])
        for p in (-1, 225, True):
            with self.assertRaises(ValueError):
                point(p)

    def test_actor_selection_and_all_profiles(self):
        for rule in RULES:
            with self.subTest(rule=rule):
                record = receipt(rule)
                summary = audit(record)
                self.assertEqual(summary["games"], 0)
                self.assertIs(summary["qualification"], False)
                events = record["events"]
                self.assertEqual(len(record["handoff"]["board"]), 6)
                self.assertEqual(events[-1]["actor"], record["handoff"]["black"])
                self.assertEqual(events[-1]["actions"][0][0], "B7")
                self.assertFalse(any(a["actor"] == b["actor"]
                                     for a, b in zip(events, events[1:])))
                if rule != "taraguchi10":
                    self.assertEqual(len(events[0]["queries"]), 26*4)
                    count = dict(rif=2, yamaguchi=9, soosyrv8=7)[rule]
                    self.assertEqual(events[-2]["before"]["declaration"], count)
                    self.assertEqual(len(events[-2]["before"]["offers"]), count)
                    self.assertEqual(len(events[-2]["queries"]), count)
                if rule == "soosyrv8":
                    self.assertEqual(events[1]["actions"], [["swap3", True]])
                    self.assertEqual(events[3]["actions"][0], ["swap4", False])
                    self.assertEqual(events[3]["actions"][1][0], "propose")
                if rule == "rif":
                    self.assertEqual(events[1]["actions"][0], ["swap3", False])
                    self.assertEqual(events[1]["actions"][1][0], "place4")

    def test_offer10_terminal_selection(self):
        r = receipt("taraguchi10", "offer10")
        audit(r)
        stages = [ev["actions"] for ev in r["events"]]
        self.assertEqual(stages[-3][0][0], "offer10")
        choices = stages[-3][0][1]
        self.assertEqual(len(choices), 10)
        self.assertEqual([action[0] for action in stages[-2]], ["select", "place"])
        self.assertEqual(stages[-2][0][1], max(choices, key=number))
        self.assertEqual(len(r["events"][-2]["queries"]), 10)
        self.assertEqual(stages[-1][0][0], "B7")

    def test_tar_single_can_execute_all_five_swaps(self):
        r = receipt("taraguchi10", "allswap")
        audit(r)
        self.assertEqual(sum(ev["actions"] == [["swap"]] for ev in r["events"]), 5)
        self.assertEqual(r["handoff"]["black"], "B")
        self.assertEqual(len(r["events"]), 12)

    def test_second_swap_can_be_taken_after_white_declares(self):
        state = fresh("soosyrv8")
        state = apply(state, [("triplet", triples()[0], None)])
        state = apply(state, [("swap3", False), ("place4", (14, 14), 8)])
        self.assertEqual(phase(state), "swap4")
        def negative(h, limit, count):
            return [(p, -100) for p in regions(h, limit)][:count]
        actions, _ = decide(state, negative)
        self.assertEqual(actions, [("swap4", True)])
        self.assertEqual(apply(state, actions).actor, "B")

    def test_keep_and_place_are_one_atomic_action(self):
        state = apply(fresh("taraguchi10"), [("place", CENTER)])
        old = snapshot(state)
        with self.assertRaises(ValueError):
            apply(state, [("keep",), ("place", (4, 4))])
        with self.assertRaises(ValueError):
            apply(state, [("swap",), ("place", (8, 7))])
        self.assertEqual(snapshot(state), old)

    def test_deadline_is_not_renewed_per_query(self):
        state = fresh("rif")
        with patch("renju_negotiate.now", side_effect=[0, 1, 3, 500_000, 1_100_000]):
            with self.assertRaisesRegex(ValueError, "timeout"):
                live_event(state, Synthetic("rif"), 1)
        self.assertEqual(phase(state), "triplet")

    def test_receipt_rejects_tampering(self):
        r = receipt("taraguchi10", "offer10")
        cases = [
            lambda a: a.update(qualification=True),
            lambda a: a.update(games=False),
            lambda a: a["events"][-2].update(actor=a["events"][-3]["actor"]),
            lambda a: a["events"][-2]["before"].update(offers=[]),
            lambda a: a["events"][-1].update(ns=1),
            lambda a: a["events"][-1].update(ns=20_000_000_001),
            lambda a: a["events"][-3]["queries"].pop(),
            lambda a: a["events"][-2]["queries"].append(a["events"][-1]["queries"][0]),
            lambda a: a["events"][-2]["queries"][0][0][0].reverse(),
            lambda a: a["events"][-2]["actions"].reverse(),
            lambda a: a["events"][-3]["actions"][0][1].pop(),
            lambda a: a["events"][-1]["queries"][0][1][1][0].__setitem__(2, 0),
            lambda a: a["handoff"].update(candidate_color="white"),
            lambda a: a["events"].pop(),
        ]
        for i, change in enumerate(cases):
            with self.subTest(case=i):
                bad = deepcopy(r)
                change(bad)
                with self.assertRaises(ValueError):
                    audit(bad)


if __name__ == "__main__":
    unittest.main()
