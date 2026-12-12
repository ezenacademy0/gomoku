"""Small independent controls. Production enumeration is the standalone proof command."""
from pathlib import Path
import sys
from unittest import TestCase

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import prove_vcf_counter as w


class CounterWitness(TestCase):
    def test_transpose_then_reflect(self):
        self.assertEqual([w.transform((2,4),i) for i in range(8)],
                         [(2,4),(4,2),(12,4),(10,2),(2,10),(4,12),(12,10),(10,12)])
        self.assertEqual({w.transform((7,7),i) for i in range(8)},{(7,7)})
        with self.assertRaises(ValueError):
            w.transform((7,7),8)

    def test_exact_overline_priority(self):
        # Legal center-first case. Fill (6,7): horizontal six AND vertical exact five.
        black = [(7,7),(2,7),(3,7),(4,7),(5,7),(6,3),(6,4),(6,5),(6,6)]
        white = [(x,y) for y in (0,6,12) for x in (0,12,14)]
        for i in range(8):
            seq = [list(w.transform(p,i)) for pair in zip(black,white) for p in pair]
            b = w.trace.Position(seq).stones
            p = w.transform((6,7),i)
            self.assertEqual(w.lengths(b[1],p),[1,1,5,6])
            self.assertEqual(w.adjudicate(b,p,w.BLACK),"win")
            # Remove the vertical support only: a non-chronological primitive check.
            altered = {**b,1:b[1]-{w.transform((6,3),i)}}
            self.assertEqual(w.adjudicate(altered,p,w.BLACK),"overline")

    def test_malformed_history(self):
        won = [m for j in range(5) for m in ([7+j,7],[2*j,0])]
        for history in ([[3,5]],[[7,7],[7,7]],[[7,7],[15,8]],[[7,7],[1,True]],won):
            with self.assertRaises(ValueError):
                w.trace.Position(history)

    def test_renju_has_no_enemy_end_cap_exception(self):
        b = {1:{(x,7) for x in (5,6,8,9)},2:{(4,7),(10,7)}}
        self.assertEqual(w.adjudicate(b,(7,7),w.BLACK),"win")
        with self.assertRaises(ValueError):
            w.adjudicate(b,(10,7),w.BLACK)
