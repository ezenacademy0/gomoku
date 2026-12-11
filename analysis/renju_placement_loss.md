# Ordinary Renju, two 500 ms placement games: independent loss audit

The candidate lost as black in 50 plies and as white in 31. The two
receipt-matched records were replayed from the empty board: every stone was
legal under the independent Python Renju referee, and only the last one won.
Warm-up protocol tests were **not** part of either game. Neither game was an
advanced opening negotiation, a qualification series, or a 20 s test.

| Recorded candidate decision | What can actually be proved from that board |
|---|---|
| G1, black ply **39**, (13,4) | White can play (14,3). Then **every one of 185** legal black moves at ply 41 loses. At ply 39 itself **183/187** moves, including the played one, have independently verified loss certificates. (6,3), (10,10), (11,11), (14,3) are **unresolved**, not known saves. |
| G2, white ply **16**, (5,2) | Black can play (9,5). Every white move at plies 18 and 20 then loses along the recorded continuation (208/208; 206/206), and **all 204** at ply 22 do as well. At ply 16 **207/210** moves, including the played one, are proved losing. (3,10), (4,9), (9,6) remain unresolved. |

Coordinates are zero-based (x,y); the first stone is ply 1.
**A particular reply was avoidable; the loss of the game was not proved
avoidable.** At G1 ply 39, (10,10) instead makes the recorded white (14,3)
lose immediately to black (11,11). At G2 ply 16, (3,10) instead makes the
recorded black (9,5) lose immediately to white (4,9). A better opponent
reply could still win. These are not recommendations or claims that the
candidate could have beaten Rapfi. The table is not proof of the earliest
irreversible error in either game.

### Why the late forks do not identify the first error

In G1, after black (10,10) at ply 43 the mandatory white (11,11) leaves all
181 legal black replies losing. Playing the two ends in reverse also leaves
181/181 losing. The other 181 black choices at ply 43 have direct proofs,
so **183/183** lose. Similarly, G2 white (4,9) at ply 24 forces (3,10),
and playing either end first leaves 200/200 replies losing; the other 200
possibilities have direct proofs (**202/202** in all). Reordered forcing
stones transpose to the same checked boards one candidate decision earlier;
the verifier compares color-specific positions and side to move, not just
move numbers.

The candidate had **no immediate winning move** on any of its recorded turns.
Each unique immediate opponent win was legally blocked (G1 plies 33,47;
G2 plies 18,20,28). Each final defensive position had two different winning
endpoints; neither was a forbidden block. No certified loss in this DAG
depends on an illegal block. The exploratory forcing-line search did not find
a missed short own forced win; absence of a bounded search result does not
rule out a longer tactical or quiet win.

### Evidence and limits

`renju_placement_loss_dag.json` contains a compact 16-node strategy
certificate, not just engine scores. The checker rebuilds every position
from the real game plus explicit hypothetical legal moves. For each
candidate placement marked losing, it either replays the opponent's
forcing attack or checks a legal reply into an exhaustively lost
successor. It independently enumerates all candidate legal placements before
calling a node exhaustive. At each tactical attack, the referee checks legal
wins on the whole board for **both** colors; it never assumes a black block
is legal, and it cannot accept a move that leaves a winning counter. A
unique legal winning end requires a block; two distinct legal ends cannot
both be occupied by one placement. Black's exact five outranks a simultaneous
foul, and white may win with an overline
([RIF sections 3 and 9](https://www.renju.net/rifrules/)). The checked
certificate includes **3,092** direct move/witness pairs over dependent
nodes (2,680 terminal forks, 412 immediate wins), **not** 3,092 distinct
games or independently sampled positions. A certificate found from an actual
loss is retrospective evidence, never validation of playing strength.

From repository root, using only Python and the project's independent
`renju_referee.py` (no candidate process, no matches):

```sh
python3 tools/verify_renju_loss_dag.py benchmarks/ordinary-renju-29a5e9a2-500ms \
  analysis/renju_placement_loss_dag.json > /tmp/renju-verified.json
cmp /tmp/renju-verified.json analysis/renju_placement_loss_verified.json
python3 tests/test_renju_loss_dag.py
```
