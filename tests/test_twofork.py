from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import check_twofork as study


class TwoForkTests(unittest.TestCase):
    def test_schedule(self):
        runs=list(study.schedule())
        self.assertEqual(len(runs),46)
        self.assertEqual(sum(x["cap"]==4096 for x,_ in runs),23)
        self.assertEqual(sum(x["threads"]==1 for x,_ in runs),16)
        self.assertEqual(len({tuple(study.flat(h)) for x,h in runs if x["case"].startswith("focus-")}),8)

    def test_boards(self):
        cases=list(study.public())
        self.assertEqual(len(cases),15)
        self.assertEqual(len(set(n for n,_,_ in cases)),15)
        self.assertEqual(study.flat([[7,7],[8,7],[9,7]])[112:115],"212")
        self.assertEqual(study.flat([[7,7],[8,7]])[112:114],"12")
        with self.assertRaises(ValueError): study.flat([[7,7],[7,7]])

    def test_audit_tag(self):
        good="MESSAGE TwoFork | Removed 1 | Kept 8 | Mask "+"0"*224+"1 | Time 1ms"
        self.assertTrue(study.REG.fullmatch(good))
        self.assertFalse(study.REG.fullmatch(good.replace("0","",1)))
        self.assertFalse(study.REG.fullmatch(good.replace("0","2",1)))
