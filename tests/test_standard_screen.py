"""Development split audit. Never consult a candidate or invoke an engine here."""
from hashlib import sha256
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))

import screen_standard as screen


class StockScreen(unittest.TestCase):
    def test_frozen_order_and_cutoffs(self):
        split = (ROOT / "openings/standard-development-v3.json").read_bytes()
        record = (ROOT / "analysis/standard-development-v3.json").read_bytes()
        self.assertEqual(sha256(split).hexdigest(),
                         "e729b5659fe46b80d14b44d262b449ab43e11d9b33235f522c08e9832c4e0a4d")
        self.assertEqual(sha256(record).hexdigest(),
                         "a81f57c04e1e4cc17471714ade00a8788e00e100b14ef4a3a2a64ad5b98f32c0")
        evidence = screen.parse(record)
        got, log = screen.select(lambda i, _:evidence["trials"][i]["scores"], True, True)
        self.assertEqual(screen.pack(got), split)
        self.assertEqual(screen.pack(log), record)
        self.assertEqual([len(x["moves"]) for x in got["openings"]], [7, 10, 11, 14])
        self.assertEqual(len(log["trials"]), 740)

    def test_reject_mate_and_outside_boundary(self):
        self.assertTrue(screen.acceptable({"7":-100, "10":100, "13":-150}))
        for bad in ({"7":-101, "10":0, "13":0}, {"7":0, "10":101, "13":0},
                    {"7":0, "10":0, "13":151}, {"7":0, "10":"+M11", "13":0}):
            self.assertFalse(screen.acceptable(bad))
        self.assertRaises(ValueError, screen.acceptable, {"7":0, "10":0})


if __name__ == "__main__":
    unittest.main()
