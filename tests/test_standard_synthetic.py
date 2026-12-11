from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import verify_standard_synthetic as v

class FrozenHoldout(unittest.TestCase):
    def test_labels_and_family_counts(self):
        r=v.run(v.load())
        self.assertEqual((r["fixtures"],r["families"]),(17,8))
        self.assertEqual(sum(row["label"]=="poisoned_four_proved" for row in r["rows"]),7)
        by_id={row["id"]:row for row in r["rows"]}
        for id,row in by_id.items():
            if not id.endswith("-base"): continue
            rotated=by_id[id[:-4]+'rotation']
            self.assertEqual(row['label'],rotated['label'])
            self.assertEqual(row.get('number_of_unresolved_replies'),rotated.get('number_of_unresolved_replies'))
        self.assertGreater(by_id['N01-base']['number_of_unresolved_replies'],0)
        self.assertGreater(by_id['N04-base']['number_of_unresolved_replies'],0)
        for row in r['rows']:
            if row['label']=='poisoned_four_proved':
                self.assertEqual(row['proven_losing_replies'],row['legal_replies_after_block'])
                self.assertGreater(row['legal_replies_after_block'],200)
        self.assertEqual(by_id['P02-white-translated']['label'],by_id['P02-base']['label'])

if __name__=='__main__':unittest.main()
