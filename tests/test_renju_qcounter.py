import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import check_renju_qcounter as q


class QCounterTests(unittest.TestCase):
    def test_dihedral_pairing(self):
        cases=list(q.cases())
        self.assertEqual(len(cases),16)
        self.assertEqual(len({str(c["moves"]) for c in cases}),16)
        for a,b in zip(cases[:8],cases[8:]):
            self.assertEqual(a["attack"],b["attack"])
            self.assertEqual(a["other"],b["other"])
            self.assertEqual([i for i,(x,y) in enumerate(zip(a["moves"],b["moves"])) if x!=y],[10,12])

    def test_blocklist(self):
        for c in q.cases():
            mask=q.command(c).split("YXBLOCK\n",1)[1].split("\nDONE",1)[0].splitlines()
            points={tuple(map(int,r.split(","))) for r in mask}
            self.assertEqual(len(points),205)
            self.assertEqual(q.v.CELLS-points-set(map(tuple,c["moves"])),
                             {tuple(c["attack"]),tuple(c["other"])})

    def test_rank_and_depth(self):
        c=next(q.cases())
        r=dict(messages=["MESSAGE (1) -358 | 1-3 | I8 G8",
                         "MESSAGE (2) -M4 | 1-3 | G8 I8"], xy=[8,7])
        self.assertEqual(q.decode(c,r),dict(rank=2,choice=[8,7],score="-M4"))
        self.assertIsNone(q.decode(c,dict(r,xy=[6,7])))
        r["messages"][1]=r["messages"][1].replace("1-3","2-3")
        self.assertIsNone(q.decode(c,r))

    def test_malformed_or_duplicate_line(self):
        c=next(q.cases())
        line="MESSAGE (1) -M4 | 1-3 | G8 I8"
        for lines in [[],[line],[line,line],[line,line.replace("(1)","(2)")]]:
            self.assertIsNone(q.decode(c,dict(messages=lines,xy=[6,7])))

    @staticmethod
    def sample():
        return {c["case"]:{k:dict(score="-M4" if k=="trial" and c["case"].startswith("foul") else "-221",
                                  choice=c["attack"]) for k in q.VERSIONS}
                for c in q.cases()}

    def test_requires_full_agreement(self):
        t=self.sample()
        self.assertTrue(q.score(t)["protocol_gate"])
        t["control-4"]["trial"]["score"]="-220"
        self.assertFalse(q.score(t)["protocol_gate"])
        t=self.sample()
        t["foul-1"]["stock"]=None
        self.assertFalse(q.score(t)["protocol_gate"])

    def test_does_not_upgrade_unchanged_problem(self):
        t=self.sample()
        for k,r in t.items():
            if k.startswith("foul"):
                r["rc1"]["score"]="-M4"
        self.assertFalse(q.score(t)["protocol_gate"])
        self.assertEqual(q.score(t)["rc1_choice_changes"],{"foul":0,"control":0})


if __name__=="__main__":
    unittest.main()
