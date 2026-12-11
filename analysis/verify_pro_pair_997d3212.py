"""Independent read-only verifier for the stopped 997d3212 four-slot profile."""
import hashlib,json,pathlib,sys
sha=lambda x:hashlib.sha256(x).hexdigest()
e=pathlib.Path(sys.argv[1])
scope='997d32126a8594584c4b295a93db62e4a4655c0abb22e43dcdc62069daf90e57'
assert sha((e/'manifest.json').read_bytes())==scope
receipt=json.loads((e/'receipt.json').read_text())
assert receipt['scope']==scope and receipt['status']=='STOPPED'
assert receipt['files']=={p.name:sha(p.read_bytes()) for p in (e/'started.json',e/'game-01.jsonl')}
assert sorted(p.name for p in e.glob('game-*.jsonl'))==['game-01.jsonl']
rows=[json.loads(line) for line in (e/'game-01.jsonl').read_text().splitlines()]
qs=[q for q in rows if q.get('ms')==500]
wires=['BEGIN','BOARD\n7,7,2\nDONE','BOARD\n7,7,1\n7,6,2\nDONE','BOARD\n7,7,2\n7,6,1\n7,10,2\nDONE']
answers=['7,7','7,6','7,10','ERROR Unknown command: 7,7,2']
assert len(qs)==4
for i,q in enumerate(qs):
    assert q['digest']==sha(wires[i].encode()) and q['reply']==answers[i] and q['actor']==('rapfi' if i%2 else 'candidate')
    assert 0<q['ns']<=500_000_000 and q['lo']<=q['hi']
m=[v for v in rows if v.get('type')=='move']
assert [(x['xy'],x['color']) for x in m]==[([7,7],1),([7,6],2),([7,10],1)]
assert [x['constraint'] for x in m]==['center',None,'candidate-pro-restriction']
assert not any(v.get('type')=='mask_restored' for v in rows)
assert {v['actor']:v['rc'] for v in rows if v.get('t')=='exit'}=={'candidate':0,'rapfi':0}
assert any(v.get('type')=='result' and v['status']=='incomplete' and v['winner'] is None for v in rows)
assert rows[0]['t']=='interval_start' and rows[-1]['t']=='interval_end' and rows[-1]['rc']==1 and rows[0]['id']==rows[-1]['id']
assert any(v.get('type')=='setup' and v['actor']=='rapfi' and
           'MESSAGE mix9svq nnue: load weight from mix9svqstandard_bs15.bin.lz4' in v['messages'] for v in rows)
print('STOPPED: three legal Pro plies, stock Rapfi protocol error on W4; no terminal, scores or additional attempts.')
