"""Cross-check experiment summaries; no engine launches or online lookup."""
from pathlib import Path
import json
import statistics
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
import verify_standard_counterfour as cf


def load(name):
    return json.loads((ROOT / "analysis" / (name + ".json")).read_bytes())


class LabExperiments(unittest.TestCase):
    def test_counterattack_certificate(self):
        recorded = load("standard-counterfour-results")
        self.assertEqual(recorded["proof"], json.loads(json.dumps(cf.prove())))
        base, alt = recorded["base"], recorded["candidate"]
        self.assertEqual(len(base), 8)
        self.assertEqual(len(alt), 8)
        for a, b in zip(base, alt):
            self.assertEqual((a["score"], b["score"]), ("-M6", "+M7"))
            self.assertEqual(a["target"], b["target"])
            self.assertEqual(a["chosen_move"], b["chosen_move"])

    def test_kernel_throughput(self):
        count = 0
        for suffix in ("", "-depth18", "-prior", "-total"):
            report = load("mix9-head4" + suffix)
            pairs = report["pairs"]
            count += len(pairs)
            expected = {(n, i) for n in range(report["rounds"])
                        for i in range(len(report["positions"]))}
            self.assertEqual(len(pairs), len(expected))
            self.assertEqual({(r["round"], r["index"]) for r in pairs}, expected)
            for r in pairs:
                self.assertEqual(r["nodes"], report["trace_per_position"][str(r["index"])]["nodes"])
            a = [r["ref_ms"] for r in pairs]
            b = [r["candidate_ms"] for r in pairs]
            self.assertGreater(min(a + b), 0)
            self.assertEqual(report["summary"]["all"], {
                "pairs": len(pairs), "nodes_per_build": sum(r["nodes"] for r in pairs),
                "ref_ms": sum(a), "candidate_ms": sum(b), "speedup": round(sum(a)/sum(b), 5),
                "median_pair_speedup": round(statistics.median(x/y for x, y in zip(a, b)), 5),
                "faster_pairs": sum(y < x for x, y in zip(a, b))})
        self.assertEqual(count, 308)
