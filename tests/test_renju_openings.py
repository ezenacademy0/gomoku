import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from renju_openings import Opening, _images, fifth_orbit_key

OPEN=((7,7), (7,8), (7,6))


def prepared(rule, first_swap=False, second_swap=False, count=2):
    s=Opening(rule)
    s.triplet("A", OPEN, count if rule=="yamaguchi" else None)
    s.swap("B",first_swap)
    s.fourth(s.white,(7,5),count if rule=="soosyrv8" else None)
    if rule=="soosyrv8":
        s.swap(s.black,second_swap)
    return s


class Openings(unittest.TestCase):
    def test_central_constraints_match_exactly_26_D4_classes(self):
        keys=set(); placements=0
        for x in range(6,9):
            for y in range(6,9):
                for u in range(5,10):
                    for v in range(5,10):
                        points=((7,7),(x,y),(u,v))
                        s=Opening("rif")
                        try: s.triplet("A",points)
                        except ValueError: continue
                        key=min(tuple((i,j,c) for i,j,c in img) for img in
                                _images([(i-7,j-7,k) for k,(i,j) in enumerate(points)]))
                        placements+=1; keys.add(key)
        self.assertEqual((placements,len(keys)),(184,26))

    def test_all_initial_colors_and_optional_second_swap(self):
        for rule in ("rif","yamaguchi","soosyrv8"):
            for first in (False,True):
                for second in ((False,True) if rule=="soosyrv8" else (False,)):
                    s=prepared(rule,first,second)
                    self.assertEqual(s.black, "B" if first!=second else "A")
                    black,white=s.black,s.white
                    s.offer(black,[(0,0),(0,2)])
                    self.assertEqual(len(s.board),4) # offers not simultaneously placed
                    s.select(white,(0,2),(0,0)) # unchosen offer is available for sixth
                    self.assertEqual(s.stage, "complete")
                    self.assertEqual(s.board[-2:],[(0,2,1),(0,0,2)])
                    self.assertEqual((s.black,s.white),(black,white))
                    self.assertEqual([r[0] for r in s.events],
                            ["triplet","swap3","place4"] +
                            (["swap4"] if rule=="soosyrv8" else []) + ["propose","choose"])

    def test_phase_declarations_and_invalid_input_are_atomic(self):
        s=Opening("yamaguchi")
        for a,ps,num in [("B",OPEN,2),("A",OPEN,None),("A",OPEN,0),("A",OPEN,True),
                         ("A",OPEN,222),("A",[(7,7),(9,7),(5,5)],2)]:
            with self.assertRaises(ValueError): s.triplet(a,ps,num)
        self.assertEqual((s.stage,s.board),("triplet",[]))
        s.triplet("A",OPEN,9) # Yamaguchi is not capped at eight.
        s.swap("B",False)
        with self.assertRaises(ValueError): s.fourth("B",(7,5),2)
        s.fourth("B",(7,5))
        with self.assertRaises(ValueError): s.swap("A",True)
        with self.assertRaises(ValueError): s.offer("A",[(0,0)])

        q=Opening("soosyrv8"); q.triplet("A", OPEN); q.swap("B", True)
        for count in (None,-1,0,9):
            with self.assertRaises(ValueError): q.fourth(q.white,(7,5),count)
        self.assertEqual(len(q.board),3)
        q.fourth(q.white,(7,5),8)
        with self.assertRaises(ValueError): q.swap(q.white,True)
        q.swap(q.black,False)
        q.offer(q.black,[(0,i) for i in (0,1,2,3,4,5,6,14)])

    def test_rif_offers_and_choice(self):
        s=prepared("rif")
        for bad in ([(0,0)], [(0,0),(0,0)], [(0,0),(7,7)], [(0,0),(15,3)],
                    [(6,7),(8,7)], [(6,7),(6,6)]):
            with self.assertRaises(ValueError): s.offer(s.black,bad)
        self.assertEqual(s.proposals,())
        s.offer(s.black,[(0,0),(0,2)])
        for actor,fifth,sixth in ((s.black,(0,0),(3,3)),(s.white,(2,3),(4,4)),
                                  (s.white,(0,0),(0,0)), (s.white,(0,2),(7,7))):
            with self.assertRaises(ValueError): s.select(actor,fifth,sixth)
        s.select(s.white,(0,0),(7,4))
        self.assertIsNone(s.actor)

    def test_ignore_edge_distance_for_shape_symmetry(self):
        black=[(7,7),(7,6)]; white=[(7,8),(7,5)]
        # Horizontal mirror axis lies between rows 6 and 7, not at board center.
        self.assertEqual(fifth_orbit_key(black,white,(6,7)),fifth_orbit_key(black,white,(6,6)))
        self.assertNotEqual(fifth_orbit_key(black,white,(6,7)),fifth_orbit_key(black,white,(2,3)))


if __name__=="__main__":
    unittest.main()
