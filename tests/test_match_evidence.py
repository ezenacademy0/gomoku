"""Pin complete published records and link the loss proof to the actual game."""
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import verify_rapfi as audit


class PublishedMatches(unittest.TestCase):
    def test_certificate_prefix(self):
        name = "lab1-dev-500-2t"
        p = ROOT / "benchmarks" / name
        game = [json.loads(line) for line in (p/"game-005.jsonl").read_bytes().splitlines()]
        opening = next(row for row in json.loads((p/"openings.json").read_bytes())["openings"]
                       if row["id"] == game[0]["opening_id"])
        moves = opening["moves"] + [x["xy"] for x in game if x["t"] == "move"]
        fixture = (ROOT/"tests/verify_standard_line.cpp").read_text().split("Prefix =",1)[1].split(";",1)[0]
        witness = "".join(re.findall('"([^"]+)"',fixture)).split()
        self.assertEqual(witness, [chr(65+x)+str(y+1) for x,y in moves[:72]])
        self.assertEqual(witness[-2:], ["D12", "I10"])

    def test_scorecards(self):
        for name, counts in (("lab1-dev-500-2t", (1, 1, 6)), ("lab1-standard-20s", (5, 5, 0)),
                             ("lab1-release-500-2t", (3, 0, 5))):
            reference = json.loads((ROOT / "analysis" / (name+"-audit.json")).read_bytes())
            result = audit.audit(ROOT/"benchmarks"/name, release="release" in name,
                                  manifest_sha256=reference["manifest_sha256"],
                                  summary_sha256=reference["summary_sha256"],
                                  openings_sha256=reference["openings_sha256"])
            self.assertEqual(tuple(result[k] for k in ("wins", "losses", "draws")), counts)
            self.assertEqual(result["games"], reference["games"])
            self.assertEqual(result["invalid"], 0)
            self.assertFalse(result["pinned_threshold_met"])
