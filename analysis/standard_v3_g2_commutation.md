# Supplement: both remaining white checks only delay the G2 loss

This extends the [two-game audit](standard_v3_fresh_audit.md) by reordering independent stones, not by extrapolating from a partial search. After actual W10 [4,5] (277.97 ms), B11 [5,3] leads to W12 with **214/214 moves proved losing**. The analysis does not establish whether some other W10 move saves the position.

209 W12 moves have ray-verified direct continuous-four losses. W [5,2], [5,4] and [5,7] (the three alternatives in the existing verified tree) all lose to B [8,6] and the ensuing all-defense cover. The last two, W [4,9] and [3,10], force B to take the other square before playing [8,6]. After each such block, 209 of the 212 W14 continuations have a direct verified loss. The other three are [5,2], [5,4] and [5,7]. B [8,6] then reaches precisely the same board, with the same side to move, already proved losing in the first ordering of the same four stones. The script checks uniqueness of the forced blocks and checks both players' win conditions across the transposition.

From the repo root:
```sh
python3 tools/standard_v3_g2_commutation.py > /tmp/standard_v3_g2_commutation.json
cmp /tmp/standard_v3_g2_commutation.json analysis/standard_v3_g2_commutation.json
```
This updates the earlier note that W10 was not resolved by the first, more restricted tree. It does not prove a winning alternative at W10 or imply that the late W20 defense was at fault.
