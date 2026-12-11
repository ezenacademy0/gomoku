"""Additional offline evidence checks. No engine is launched."""
import gzip,hashlib,json,tempfile,unittest
from pathlib import Path
import assisted_rif as a
FIX=Path(__file__).with_name('locked')
SCOPE='9c46f4d8aa5c2696514eef540c1fe3f74a0145ee7060684a8bed4ff11bad9b25'
RAW='9bd65f0fd9faaeeea4c5cc8b564539c47bfa046a08882d52b6e2d310e58d0292'
class Ledger(unittest.TestCase):
 def test_seal_and_exact_outcomes(self):
  buf=(FIX/'evidence.json.gz').read_bytes()
  self.assertEqual(hashlib.sha256(buf).hexdigest(),RAW);self.assertEqual(a.c.sha(FIX/'scope.json'),SCOPE)
  self.assertEqual(json.loads((FIX/'started.json').read_bytes())['scope_sha256'],SCOPE)
  rows=a.audit(FIX/'scope.json',FIX/'evidence.json.gz')
  self.assertEqual([row['seats'][row['black']] for row in rows],[a.B,a.B])
  self.assertEqual([row['events'][-1][-2:] for row in rows],[((8,5),(4,9)),((8,4),(7,6))])
 def test_tampered_or_partial_denied(self):
  for corrupt in ('lost_fixture','inferred_exit','extra_command','truncated_class','referee_side','late'):
   data=json.loads(gzip.decompress((FIX/'evidence.json.gz').read_bytes()));f=data['fixtures'][1]
   if corrupt=='lost_fixture':data['fixtures'].pop()
   elif corrupt=='inferred_exit':f['exit'][a.B]=None
   elif corrupt=='extra_command':f['blocks'][0]['cmd'].append('BEGIN')
   elif corrupt=='truncated_class':f['phases'][0]['answer']['scored'].pop()
   elif corrupt=='referee_side':f['phases'][0]['actor']='B'
   else:f['phases'][0]['ns']=500000001
   with self.subTest(corrupt),tempfile.TemporaryDirectory() as td:
    p=Path(td)/'bad.gz';p.write_bytes(gzip.compress(a.pack(data)))
    with self.assertRaises((ValueError,StopIteration)):a.audit(FIX/'scope.json',p)
if __name__=='__main__':unittest.main()
