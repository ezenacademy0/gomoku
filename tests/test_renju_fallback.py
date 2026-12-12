"""Host-only controls. No engine imports execute player processes."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import renju_fallback as rf


class Safety(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.study = rf.plan()
        cls.cases = {x["name"]:x for x in cls.study["cases"]}

    def test_corner_and_alternatives(self):
        c = self.cases["corner-0"]
        self.assertEqual(len(c["moves"]),16)
        self.assertEqual(c["check"],[0,0])
        self.assertIn([0,0],c["forbidden"])
        self.assertNotIn([4,0],c["forbidden"])
        proof = self.study["proof"]
        self.assertEqual(sum(proof["black_choices"].values()),209)
        self.assertGreater(proof["black_choices"]["legal"],0)
        self.assertTrue(proof["every_legal_black_move_allows_immediate_white_win"])

    def test_d4_is_not_independent(self):
        expected = []
        for n in range(8):
            c = self.cases["corner-%d"%n]
            _,labels,white = rf.diagram(rf.core.pack(c["moves"]))
            self.assertEqual(white,[rf.transform((0,0),n)])
            self.assertEqual(labels[white[0]],"double_four")
            if labels[next(iter(labels))]!="legal":
                expected.append(n)
        self.assertEqual(expected,[0,4])

    def test_controls(self):
        for name in ("nested-fake","legal-block","priority"):
            self.assertNotIn(self.cases[name]["check"],self.cases[name]["forbidden"])
        for name in ("cross","nested-real","overline","line-four"):
            self.assertIn(self.cases[name]["check"],self.cases[name]["forbidden"])

    def test_nested_continuation(self):
        for name,label in (("nested-fake","double_three"),("nested-real","legal")):
            c = self.cases[name]
            s = rf.trace.Position(c["moves"]).stones
            s[1].add((6,7))
            self.assertEqual(rf.trace.agree(s,(8,7),1)[0],label)

    def test_masked_and_physical_exhaustion(self):
        c = self.cases["only-overline"]
        self.assertEqual(len(c["moves"]),224)
        self.assertEqual(c["forbidden"],[[3,0]])
        self.assertEqual(c["mask"],[])
        for name in ("all-masked","only-foul","masked-center","only-overline"):
            c = self.cases[name]
            self.assertEqual(c["roles"],["candidate"])
            self.assertEqual(c["mode"],"reject")
            self.assertEqual(rf.commands(c)[-1],"YXSHOWFORBID")

    def test_forbid_wire(self):
        self.assertEqual(rf.forbids("FORBID ."),[])
        self.assertEqual(rf.forbids("FORBID 14000000."),[[0,0],[14,0]])
        for bad in ("FORBID 00000000.","FORBID 0015.","FORBID 0.","FORBID 0000","PASS"):
            with self.assertRaises(rf.v.BadRecord):
                rf.forbids(bad)


if __name__=="__main__":
    unittest.main()
