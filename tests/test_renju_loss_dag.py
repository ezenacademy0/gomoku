import copy,json,os,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from verify_renju_loss_dag import verify_book
FOLDER=Path(os.environ.get('RENJU_PLACEMENT_RECORDS',str(ROOT/'benchmarks/ordinary-renju-29a5e9a2-500ms')))
BOOK=ROOT/'analysis/renju_placement_loss_dag.json'
class RecordedRenjuLossProofs(unittest.TestCase):
    def test_exhaustive_nodes_and_remaining_unknowns(self):
        verified=verify_book(FOLDER,json.loads(BOOK.read_text()))
        self.assertEqual(verified['verified_nodes'],16)
        self.assertEqual([verified['roots'][k]['proved_losing'] for k in ('1','2')],[183,207])
        for n in ('g1-41','g1-43','g2-18','g2-20','g2-22','g2-24'):
            self.assertTrue(verified['nodes'][n]['exhaustive'])
    def test_broken_witness_rejected(self):
        b=json.loads(BOOK.read_text());name=next(iter(b['nodes']))
        b['nodes'][name]['direct'][0]['attacks']=[b['nodes'][name]['direct'][0]['moves'][0]]
        with self.assertRaises(AssertionError): verify_book(FOLDER,b)
if __name__=='__main__': unittest.main()
