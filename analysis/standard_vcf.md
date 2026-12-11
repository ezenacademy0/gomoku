# Standard exact-five: independent tactical audit of eight completed losses

This is **retrospective regression data**, not a fresh strength measurement. It
contains eight board-terminated games from an originally planned ten-game
series. The other two games are not counted. Both candidates' final color
allocation and the original opening stones are retained, not just the replies
produced by the engines. All coordinates are zero-based `[x,y]`; ply numbers
include the supplied opening. No further games were played for this audit.

The original JSONL file has SHA-256
`99bcc73bd284e9688a1d8dbd9cb73f9c0f54afa45856d4d97ad3d2692af8035e`.
The portable projection contains only the input needed by the independent
checker, not executable paths or machine information. Run from the repo root:

```sh
python3 tests/test_standard_vcf.py
python3 tools/audit_standard_vcf.py analysis/standard8_positions.jsonl > /tmp/standard-audit.json
cmp /tmp/standard-audit.json analysis/standard_vcf.json
```

## What was, and wasn't, proved

All eight recorded outcomes match the first exact five on the board; replay
checks both ends of the maximal line. A legal six-in-a-row does **not** win.
For each candidate move a separate attacker search examines continuous-four
certificates through at most seven attacker turns. A quiet move, a more distant
forcing line, or losses to a non-continuous-four plan can all escape the search.

A four gives an immediate threat: its recorded defense is mandatory unless
the defender can win instantly. With two distinct winning cells, one stone
cannot cover both. Every published line and each solved response in the sweep
was independently replayed by a full-board ray oracle in addition to the
window-based generating search. Enumerated replies include moves far from
existing stones; the solver does not silently exclude them.

| Game | Earlier forcing-four bait → forced Rapfi block | Candidate ply swept | Legal replies with proved loss / all |
|---|---|---:|---:|
| 1 | 55: [6,5] → [5,4] | 57 | 169/169 |
| 2 | 20: [11,10] → [10,9] | 22 | 204/204 |
| 3 | 41: [3,7] → [1,9] | 43 | 183/183 |
| 4 | not established | 20 | 205/206 |
| 5 | not established | 35 | 175/191 |
| 6 | 20: [5,4] → [4,3] | 22 | 204/204 |
| 7 | not established | 49 | 175/177 |
| 8 | not established | 22 | 204/204 |

In the four bait cases neither side had an immediate win before the candidate
created its four. The opponent's forced blocking stone then left **no legal
candidate reply** without a verified loss. Playing the block square in advance
instead changes the position and avoids a directly found short continuous-four
certificate. Nevertheless **all four such alternatives are proved losses**:
they create a reversed forcing four, Rapfi blocks on the original candidate
square, and *every* candidate reply has a verified continuous-four loss. The
new reverse-branch coverage is respectively 169/169, 204/204, 183/183 and
204/204. This second-order result illustrates why failure to find a direct
line cannot establish safety.

Concrete earlier regression: G4, white ply 20. After [8,10], black has
[4,10] (white must play [3,10]), [5,9] (white must play [3,11]), then [5,8]
with winning ends [5,6] and [5,11]. Playing [4,10] at ply 20 prevents that
attack and is the only one of 206 moves with no opponent certificate in this
bounded family. The oracle does **not** prove a full minimax value for [4,10].

The JSON includes reproducible hashes of the branch certificates and every
bounded escape coordinate. A sweep is at the earliest candidate ply in the
implemented scan with a short forced loss after a non-obligatory candidate move;
this is *not* an assertion that an earlier loss is impossible. No tested
alternative was proved to be a global win or draw. Training on these losses
alone cannot demonstrate improvement against new openings.
