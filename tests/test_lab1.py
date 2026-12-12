"""Independent replay contracts for archived Lab 1 probes, not win-rate tests."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("endpoint", ROOT / "tools/verify_renju_endpoint.py")
endpoint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(endpoint)


def load(name):
    return json.loads((ROOT / "analysis" / (name + ".json")).read_text(encoding="utf-8"))


class LabOne(unittest.TestCase):
    def test_same_compilers_and_flags(self):
        a, b = load("build-stock"), load("build-lab1")
        self.assertIs(a.pop("stock"), True)
        self.assertIs(b.pop("stock"), False)
        for key in ("source_tree", "binary_sha256"):
            self.assertNotEqual(a.pop(key), b.pop(key))
        self.assertEqual(a, b)

    def test_integrated_pro(self):
        single, lab = load("pro-opening-probe"), load("pro-opening-lab1")
        self.assertEqual(lab["hashes"]["stock"], load("build-stock")["binary_sha256"])
        self.assertEqual(lab["hashes"]["candidate"], load("build-lab1")["binary_sha256"])
        self.assertNotEqual(single["hashes"].pop("candidate"), lab["hashes"].pop("candidate"))
        self.assertEqual(lab, single)

    def test_replay_unique_win(self):
        result = load("renju-endpoint-results")
        self.assertEqual(result["proof"], json.loads(json.dumps(endpoint.prove())))
        for role, expected in (("base", (0, 8)), ("candidate", (8, 8))):
            for order, count in zip(("stale", "fresh"), expected):
                row = result[role][order]
                self.assertEqual(8, len(row["moves"]))
                self.assertEqual(count, row["correct"])
                self.assertEqual(count, sum(tuple(move) == endpoint.transform(endpoint.WIN, i)
                                            for i, move in enumerate(row["moves"])))


if __name__ == "__main__":
    unittest.main()
