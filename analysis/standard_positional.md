# Six-board positional gate for the multi-threat evaluator

**Result: no decision-quality difference.** Both frozen evaluators chose the
same move on all six boards at 100 ms and again at fixed depth 3. Each found
three proven attacking wins and escaped the checked short loss on all three
defense boards. Fixed-depth node totals were 1,035 (baseline) and 970
(candidate); six synthetic inputs do not establish a speed or strength gain.
No game was played. The defensive metric is not a forced draw or win.

| ID | Common move (x,y) | Independently checked tactical condition |
|----|-------------------|-------------------------------------------|
| Q01 | 7,7 | Quiet attack wins after every one of 216 legal replies. |
| Q02 | 4,4 | Quiet attack wins after every one of 216 legal replies. |
| Q03 | 10,10 | White wins after every one of 215 legal replies. |
| D01 | 5,8 | Among 3 of 215 moves that avoid the opponent's short win. |
| D02 | 7,7 | Only 1 of 214 moves avoids the short win. |
| D03 | 10,9 | Among 3 of 209 moves avoiding the loss; 6,4, the decoy overline gap, loses. |

The fixture (boards, named positive/negative labels, and scoring rule) was
frozen by the independent reviewer before the candidate owner supplied the
legacy and revised executable hashes. The six hand-drawn geometries were not
selected using any engine's answers. Clocked and deterministic-depth
executables each received a single fresh process per board in alternating
A/B order. CPU-time readings are illustrative rather than benchmark-quality.

The independent oracle checks exact five at both ends. On the offense boards,
the selected moves are genuinely quiet (no one-move exact five is threatened).
After **each legal defensive reply**, the attacker can either win immediately or
create two distinct exact-five completions without allowing a prior
counterwin. On the defense boards all initial legal choices were enumerated.
Missing those short certificates is *not* proof that long-term defense works.
Full inputs, witnesses, hashes, choices, per-search node counts and elapsed
times are in standard_positional_{holdout_v1,oracle_v1,comparison_v1}.json.

From the project root (Python 3.10+, standard library, no live matches):

```sh
python3 tests/test_standard_positional.py
python3 tools/verify_standard_positional.py > /tmp/pos-oracle.json
cmp /tmp/pos-oracle.json analysis/standard_positional_oracle_v1.json
python3 tools/compare_standard_positional.py --base legacy/pbrain \
  --candidate revised/pbrain --base-depth legacy/pbrain-depth \
  --candidate-depth revised/pbrain-depth
```
