"""Synthetic controller and wire tests; no engine runs or real results."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/"tools")]
from test_renju_policy import Synthetic
import renju_negotiate as op
import verify_renju_bridge as audit
import verify_rapfi as wire
from renju_trace import Position, packed

if sys.platform == "linux":
    import renju_bridge as live


STAMP = "2026-01-01T00:00:00+00:00"


def data(rows):
    return b"".join(map(packed, rows))


def reg(rule="taraguchi10"):
    return audit.registration(rule, [0, 1], "0"*64, STAMP)


def negotiation(registration, seat, mode):
    ids = {}
    for who in audit.SEATS:
        role = audit.role_for(seat, who)
        suffix = " Gomoku-Lab 1" if role == "candidate" else ""
        ids[who] = dict(role=role, sha256=registration[role+"_sha256"],
                        about=f'name="Rapfi", version="0.44.01{suffix}", author="fixture", country="XX"')
    rule = registration["rule"]
    rows = [audit.opening_header(registration, seat),
            dict(t="ready", profile=op.metadata(rule, seat, audit.BUDGET_MS, ids))]
    actors = {s: Synthetic(mode) for s in audit.SEATS}
    state = op.fresh(rule)
    while state.actor is not None:
        event, state = op.live_event(state, actors[state.actor], audit.BUDGET_MS)
        rows.append(dict(t="decision", event=event))
    rows.append(dict(t="settled", handoff=op.settlement(state, seat)))
    return data(rows)


def ordinary_rows(binding, identities):
    """Fabricate a simple legal terminal test after a six-stone policy decision."""
    m, n = binding["wire"], binding["wire_game"]
    key = m["openings"][0]
    state = Position(key["moves"])
    rows = [dict(t="start", game=n, opening_id=key["id"], candidate_color=n,
                 manifest_sha256=wire.digest(packed(binding))),
            dict(t="opening", plies=6, position_sha256=state.digest())]
    for role in wire.ROLES:
        messages = ["MESSAGE Load config from config.toml", "MESSAGE Evaluator set to mix9svq.",
                    *(f"MESSAGE mix9svq nnue: load weight from {name}"
                      for name in wire.NETWORKS["renju"]),
                    "MESSAGE mix9svq nnue: weight loaded in 2ms",
                    "MESSAGE Evaluator Eval[Black]: 4", "MESSAGE Transposition table cleared."]
        rows.append(dict(t="ready", role=role, messages=messages, commands=wire.commands(m),
                         about=identities[role]))
    history = list(map(tuple, key["moves"]))
    for i, xy in enumerate([[2,12], [1,14], [3,12], [4,14], [4,12],
                            [7,14], [5,12], [10,14], [6,12]]):
        color = 1 + i % 2
        role = "candidate" if color == n else "baseline"
        user = dict(role=role, color=color, ply=len(history)+1)
        start = 10_000*(i+1)
        rows.append(dict(t="intent", command=wire.next_command(history, i < 2), **user))
        rows.append(dict(t="move", xy=xy, reply="%d,%d" % tuple(xy), messages=[],
                         start_ns=start, read_ns=start+1000, elapsed_ns=1000,
                         marker="MESSAGE Transposition table full: 0.0%",
                         about_seen=1, about_sent=1, **user))
        rows.append(state.place(xy))
        history.append(tuple(xy))
    rows += [dict(t="close", role=r, clean=True, exit=0, stderr_sha256=wire.EMPTY_DIGEST)
             for r in wire.ROLES]
    rows.append(dict(t="end", result="win" if n == 1 else "loss", reason="five", plies=len(history)))
    return rows


class Binding(unittest.TestCase):
    def test_all_four_to_ordinary_both_seats(self):
        for rule in op.RULES:
            r = reg(rule)
            for seat in audit.SEATS:
                with self.subTest(rule=rule, seat=seat):
                    opened = negotiation(r, seat, rule)
                    handoff, ids = audit.handoff(r, seat, opened)
                    moves = ordinary_rows(handoff, ids)
                    report = audit.check_complete(r, seat, {
                        "opening.jsonl": opened, "handoff.json": packed(handoff),
                        "ordinary.jsonl": data(moves)})
                    self.assertEqual(report["black7"], [2,12])
                    self.assertEqual(report["candidate_color"], handoff["candidate_color"])
                    self.assertEqual(report["plies"], 15)
                    self.assertTrue(report["valid_game_replayed"])

    def test_reject_opening_extra_seventh_and_changed_role(self):
        r = reg()
        opened = negotiation(r, "A", "offer10")
        with self.assertRaises(ValueError):
            audit.handoff(r, "B", opened)
        rows = [audit.canonical(s) for s in opened.splitlines(keepends=True)]
        for change in (
            lambda ev: ev.insert(-1, ev[-2]),
            lambda ev: ev[-1]["handoff"].update(black="B"),
            lambda ev: ev[-1]["handoff"]["board"].append([9,9,1]),
            lambda ev: ev[-2]["event"].update(ns=20_000_000_001),
            lambda ev: ev[1]["profile"]["engines"]["A"].update(sha256="b"*64),
            lambda ev: ev.pop(-2),
        ):
            bad = deepcopy(rows)
            change(bad)
            with self.assertRaises(ValueError):
                audit.handoff(r, "A", data(bad))

    def test_ordinary_binding_and_physical_b7(self):
        r = reg()
        opened = negotiation(r, "B", "allswap")
        handoff, ids = audit.handoff(r, "B", opened)
        self.assertEqual(handoff["wire_game"], 1)  # initial B, final black
        rows = ordinary_rows(handoff, ids)
        changes = [
            lambda rows: rows[0].update(game=2, candidate_color=2),
            lambda rows: rows[0].update(manifest_sha256="f"*64),
            lambda rows: rows[1].update(plies=7),
            lambda rows: rows[2].update(about=ids["candidate"]),
            lambda rows: rows[4].update(command="TURN 7,7"),
            lambda rows: rows[5].update(role="baseline"),
            lambda rows: rows[5].update(elapsed_ns=500_000_001),
            lambda rows: rows[6].update(accepted=False),
            lambda rows: rows.pop(6),
            lambda rows: rows.insert(7, rows[4]),
        ]
        for index, change in enumerate(changes):
            with self.subTest(index=index):
                bad = deepcopy(rows)
                change(bad)
                with self.assertRaises(ValueError):
                    audit.judge(data(bad), handoff, ids)
        bad = deepcopy(handoff)
        bad["wire"]["openings"][0]["moves"].append([2,12])
        with self.assertRaises(ValueError):
            audit.check_complete(r, "B", {"opening.jsonl": opened, "handoff.json": packed(bad),
                                           "ordinary.jsonl": data(rows)})

    def test_whole_chain_can_have_two_same_colors_and_reject_rewrite(self):
        r = reg()
        pin = wire.digest(packed(r))
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/"registration.json").write_bytes(packed(r))
            entries = []
            for seat, mode in (("A", "offer10"), ("B", "allswap")):
                slot = folder/seat
                slot.mkdir()
                opened = negotiation(r, seat, mode)
                binding, ids = audit.handoff(r, seat, opened)
                (slot/"opening.jsonl").write_bytes(opened)
                (slot/"handoff.json").write_bytes(packed(binding))
                (slot/"ordinary.jsonl").write_bytes(data(ordinary_rows(binding, ids)))
                status = dict(utc=STAMP, mode=audit.MODE, registration_sha256=pin, candidate_seat=seat,
                              state="complete", stage="complete", fault=None)
                (slot/"status.json").write_bytes(packed(status))
                entries.append(audit.receipt(slot, r, seat))
            receipt = packed(audit.summary(r, entries))
            (folder/"summary.json").write_bytes(receipt)
            (folder/"attempts.jsonl").write_bytes(data(entries))
            seal = wire.digest(receipt)
            report = audit.audit(folder, pin, seal)
            self.assertEqual((report["black"], report["white"]), (2, 0))
            self.assertFalse(report["qualification"] or report["native"])
            for wrong in ((pin, "0"*64), ("0"*64, seal)):
                with self.assertRaises(ValueError):
                    audit.audit(folder, *wrong)
            (folder/"A"/"handoff.json").write_bytes(packed(binding))
            with self.assertRaises(ValueError):
                audit.audit(folder, pin, seal)

    def test_incomplete_or_post_invalid_seat_is_rejected(self):
        r = reg()
        rows = [dict(report=dict(candidate_seat=s, result="invalid")) for s in audit.SEATS]
        self.assertEqual(audit.summary(r, rows[:1])["unstarted"], 1)
        with self.assertRaises(ValueError):
            audit.summary(r, rows)
        with self.assertRaises(ValueError):
            audit.summary(r, list(reversed(rows)))
        with self.assertRaises(ValueError):
            audit.summary(r, [dict(report=dict(candidate_seat="A", result="win"))])


@unittest.skipUnless(sys.platform == "linux", "live coordinator needs Linux")
class Controller(unittest.TestCase):
    def test_never_ask_opening_engine_for_b7(self):
        with TemporaryDirectory() as tmp:
            actors = {s: Synthetic("allswap") for s in audit.SEATS}
            with (Path(tmp)/"acts").open("xb") as log:
                result = live.write_actions(log, actors, "taraguchi10", "B")
            self.assertEqual(len(result["handoff"]["board"]), 6)
            self.assertEqual(result["handoff"]["black"], "B")
            for actor in actors.values():
                self.assertTrue(actor.calls)
                self.assertTrue(all(len(call[0]) < 6 and not call[3] for call in actor.calls))

    def test_single_call_actual_color_not_initial_seat(self):
        r = reg()
        opened = negotiation(r, "B", "allswap")
        handoff, ids = audit.handoff(r, "B", opened)
        with TemporaryDirectory() as tmp, patch.object(live.ordinary, "play", return_value="win") as play:
            slot = Path(tmp)
            (slot/"handoff.json").write_bytes(packed(handoff))
            live.continue_once(slot, slot, handoff, ids)
            play.assert_called_once_with(slot/"ordinary.jsonl", slot, handoff["wire"],
                                         wire.digest(packed(handoff)), 1, ids)

    def test_failure_burns_registration_before_seat_b(self):
        r = reg()
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            folder = Path(tmp)
            pin = wire.digest(packed(r))
            (folder/"registration.json").write_bytes(packed(r))
            args = SimpleNamespace(output=folder, registration_sha256=pin)
            with patch.object(live, "affinity", return_value=[0, 1]), \
                 patch.object(live, "check_inputs"), patch.object(live.core, "stage"), \
                 patch.object(live, "negotiate", side_effect=ValueError("synthetic failure")) as probe, \
                 patch.object(live, "continue_once") as play:
                self.assertEqual(live.run(args), 2)
                probe.assert_called_once()
                play.assert_not_called()
                self.assertFalse((folder/"B").exists())
                with self.assertRaisesRegex(ValueError, "one use"):
                    live.run(args)


if __name__ == "__main__":
    unittest.main()
