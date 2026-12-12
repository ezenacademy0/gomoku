"""Offline evidence tests for the eight archived D3 probes only."""
from hashlib import sha256
from pathlib import Path
import sys
import unittest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/"tools"))
import renju_negotiate as probe
from verify_renju_bridge import BUILDS


class Receipts(unittest.TestCase):
    def test_all_eight_and_shared_positions(self):
        folder = BASE/"analysis"/"renju-openings"
        entries = [line.split("  ") for line in (folder/"SHA256SUMS").read_text().splitlines()]
        known = {name: digest for digest, name in entries}
        self.assertEqual(len(entries), 8)
        self.assertEqual(set(known), {p.name for p in folder.glob("*.json")})
        positions, queries = set(), 0
        for rule in probe.RULES:
            actors = []
            for seat in ("A", "B"):
                p = folder/f"{rule}-{seat}.json"
                self.assertEqual(sha256(p.read_bytes()).hexdigest(), known[p.name])
                record = probe.load(p)
                report = probe.audit(record)
                self.assertEqual((report["rule"], report["seat"], report["games"]),
                                 (rule, seat, 0))
                self.assertFalse(report["qualification"])
                self.assertLess(report["max_action_ms"], 3546)
                for engine in record["engines"].values():
                    self.assertEqual(BUILDS[engine["role"]+"_sha256"], engine["sha256"])
                actors.append([(e["actor"], e["actions"], e["rationale"]) for e in record["events"]])
                positions.add(probe.pack(record["handoff"]["board"]))
                queries += report["queries"]
                self.assertEqual(report["black7"], [8,7] if rule == "taraguchi10" else [7,5])
            self.assertEqual(actors[0], actors[1])
            actions = [act for _, steps, _ in actors[0] for act in steps]
            if rule == "taraguchi10":
                self.assertEqual(sum(a[0] == "swap" for a in actions), 3)
                self.assertEqual(len(next(a[1] for a in actions if a[0] == "offer10")), 10)
            else:
                self.assertEqual(len(next(a[1] for a in actions if a[0] == "propose")),
                                 2 if rule == "rif" else 3)
        self.assertEqual((queries, len(positions)), (754, 2))


if __name__ == "__main__":
    unittest.main()
