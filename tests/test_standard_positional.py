import json
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'tools'))
from verify_standard_positional import load, oracle


class FrozenPositional(unittest.TestCase):
    def test_geometry_and_labels(self):
        out=oracle(load()); rows={r['id']:r for r in out['oracle']}
        self.assertEqual(len(rows),6)
        for name in ('Q01','Q02','Q03'):
            self.assertGreater(rows[name]['anchor_check']['all_defender_replies'],210)
        for name in ('D01','D02','D03'):
            self.assertIn(rows[name]['anchor'],rows[name]['bounded_evasions'])
            self.assertNotIn(rows[name]['decoy'],rows[name]['bounded_evasions'])
        self.assertEqual(rows['D02']['bounded_evasions'],[[7,7]])


if __name__=='__main__': unittest.main()
