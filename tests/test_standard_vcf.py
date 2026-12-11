import json
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import audit_standard_vcf as a


def bb(points):
    return sum(a.from_xy(p) for p in points)


def rot(pt):
    x,y=pt
    return [14-y,x]


class AuditTests(unittest.TestCase):
    def test_exact_both_ends(self):
        for start, gap, end in ((2,3,7),(2,5,7),(0,2,5)):
            for transform in (lambda p:p,rot):
                own=bb([transform((x,7)) for x in range(start,end+1) if x!=gap])
                fill=a.from_xy(transform((gap,7)))
                self.assertFalse(a.direct(own,0)&fill)  # bridge makes six, no win
                self.assertFalse(a.ray_win(own|fill,fill))
        stones=bb([(x,7) for x in (3,4,6,7)])
        fill=a.cell(5,7)
        self.assertEqual(a.direct(stones,0),fill)
        self.assertTrue(a.ray_win(stones|fill,fill))

    def test_open_closed_end_and_counterwin(self):
        own=bb([(5,7),(6,7),(7,7)])
        play=a.cell(8,7)
        ends=(a.cell(4,7),a.cell(9,7))
        a.verify(own,0,[(play,ends)])
        block=a.cell(4,7)
        with self.assertRaises(ValueError):a.verify(own,block,[(play,ends)])
        self.assertEqual(a.ray_wins(own|play,block),ends[1])
        with self.assertRaises(ValueError):a.verify(own,block,[(play,(ends[1],))])
        defend=bb([(x,2) for x in (4,5,6,7)])
        self.assertIsNone(a.solve(own,defend,5))
        with self.assertRaisesRegex(ValueError,"counter"):
            a.verify(own,defend,[(play,ends)])

    def test_historical_witness_and_rotated_witness(self):
        games=a.load_games(ROOT/'analysis/standard8_positions.jsonl')
        g=games[3]
        seq=g['opening']+g['moves']
        for F in (lambda p:p, rot):
            own=bb([F(v) for v in seq[:20:2]]) # Rapfi black now to move
            opp=bb([F(v) for v in seq[1:20:2]])
            points=[((4,10),((3,10),)),((5,9),((3,11),)),
                    ((5,8),((5,6),(5,11)))]
            line=[(a.from_xy(F(m)),tuple(sorted(a.from_xy(F(r)) for r in rs))) for m,rs in points]
            a.verify(own,opp,line)
            alt=(opp ^ a.from_xy(F((8,10)))) | a.from_xy(F((4,10)))
            self.assertIsNone(a.solve(own,alt,4))
            with self.assertRaises(ValueError): a.verify(own,alt,line)

    def test_all_responses_to_bait(self):
        g=a.load_games(ROOT/'analysis/standard8_positions.jsonl')[1]
        seq=g['opening']+g['moves']
        # Position after G2's candidate white 20 and Rapfi black 21.
        rapfi=bb(seq[:21:2]);cand=bb(seq[1:21:2])
        count=0
        for reply in a.members(a.FULL & ~(rapfi|cand)):
            self.assertFalse(a.ray_win(cand|reply,reply))
            line=a.solve(rapfi,cand|reply,7)
            self.assertIsNotNone(line)
            a.verify(rapfi,cand|reply,line)
            count+=1
        self.assertEqual(count,204)


class ReversedBait(unittest.TestCase):
    def test_direct_absence_does_not_mean_safe(self):
        game=a.load_games(ROOT/'analysis/standard8_positions.jsonl')[1]
        seq=game['opening']+game['moves']
        opp=bb(seq[:19:2]);own=bb(seq[1:19:2])
        alt=a.cell(10,9); forced=a.cell(11,10)
        self.assertIsNone(a.solve(opp,own|alt,7))
        self.assertEqual(a.ray_wins(own|alt,opp),forced)
        self.assertFalse(a.ray_wins(opp,own|alt))
        for reply in a.members(a.FULL & ~(own|alt|opp|forced)):
            self.assertFalse(a.ray_win(own|alt|reply,reply))
            proof=a.solve(opp|forced,own|alt|reply,7)
            self.assertIsNotNone(proof)
            a.verify(opp|forced,own|alt|reply,proof)


if __name__=="__main__":
    unittest.main()
