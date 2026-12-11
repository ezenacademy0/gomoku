# Standard 15×15 Swap2: minimal five-stone role-consistency fix

**Recommend this change for deterministic role consistency only.** No benchmark or win-rate claim, no research quiescence/value heuristic. Candidate SHA256 `71e9625c7a20eb40d4b7ad85a2afdfe734b202efecb9ac87be7ca4dc9ec13bea`. The patch touches the five-stone heuristic inside the protocol adapter and adds two lightweight regression tests. It does not change the search, the initial triplet, the existing White-move routine, fees, hardware, or the opponent. The engine never has to choose the optional W4/B5 extension; its referee must still allow the choice to another participating engine.

## Why change the behavior?

[RIF Gomoku article 2](https://www.renju.net/gomokurules/) and [Gomocup's SWAP2BOARD specification](https://gomocup.org/news/experimental-tournament-update-2021/) give the **responder** the color/extension right after three stones, and the **original proposer** the final color-only choice after five. In either case a selector of Black sends SWAP and the other player, as White, makes the next placement. Choosing White sends that White placement directly. A five-stone position is not equivalent to a three-stone position with matching initial stones, because the board and remaining rights differ. This fix only changes order dependence *within* matching five-stone positions.

In the same five-stone colored position there are 3!×2!=12 different legal histories of the offers. Every history has the same actor at each phase (proposer places B/W/B, responder offers W/B, proposer now chooses), same final stones, same right and same White-to-move placement game; there are too few earlier stones to have ended the game. Prior order could theoretically convey an opponent's subjective intentions; the original policy models no such signal and purports to judge geometry. But it judged only B1/B3. With one or two geometrically close aligned Black pairs it changes color solely because the order of offers changed.

**Minimum-change normalization.** Apply the unchanged pair predicate (same rank/file/diagonal and Chebyshev distance ≤2) to each of the three unordered Black pairs. Take Black at five only when at least two pairs pass. Each pair appears as the first two black stones in exactly four of twelve histories. With 0,1,2,3 passing pairs the old black counts are 0,4,8,12; the new counts are 0,0,12,12. This is the unique order-independent choice minimizing changed historical color decisions for each colored board. It preserves a canonical representative whose first two black stones have the majority predicate; it cannot preserve both conflicting original actions. Arbitrary row-major sorting can privilege a particular original, but need not minimize changes or commute with board rotations. The fix is also invariant under rotations/reflections. At three only the original single Black pair is available, so both colors and available rights are unchanged. White coordinate search and its wall clock are untouched: the role is now invariant, but independently wall-limited White searches can still return different legal locations.

## Verified scope

Using actual current stock 3993a25b… and new binaries, ran seven five-stone geometries × all twelve histories = 84, plus three three-stone geometries × their two B-orderings = 6, on each binary (180 observed negotiation actions). Five mixed families formerly returned opposing colors. All seven five-stone families now have one stable color; the two unanimous classes and all six three-stone histories retained the old color. Exactly 20/90 tested histories changed color; no family changed more than 4/12. The L-shaped family returned two distinct legal White locations under its short search, explicitly not a role inconsistency. Both proposer/responder ownership modes, optional extension by the other seat, wait-for-BOARD constraints, and both relative-color BOARD handoffs checked. Existing protocol suite: 11/11 passed. New lightweight regression suite: 2/2 passed. No new matches or d3/d4 scoring.

The repeated wire role probe used 40ms nominal and a **separate 500ms guard** (not a time qualification). All 180 replies beat its actual guard. Stock 0/90 above 40ms (max 35.95ms); variant 1/90 above 40ms (max 73.67ms). One observed overrun cannot establish a causal timing regression; when this change flips a former instant SWAP into White, that path now invokes the existing timed White search. No new claim about a 40ms hard ceiling or 20-second competitive strength.

## Reproduce

Set D to this package's absolute path and R to the matching frozen repo; apply in an expendable checkout, not twice:

```sh
git apply "$D/swap2-minimal.patch"
make
GOMOKU_ENGINE="$(pwd)/build/pbrain-gomoku" python3 -m unittest discover -s tests -p test_swap2_permutation.py -v
taskset -c 2 python3 "$D/minimal_test.py" "$R" "$STOCK_PBRAIN_3993" "$(pwd)/build/pbrain-gomoku"
```

`minimal-result.json` contains raw actions/owners/timings for all 180 cases. Its SHA256 is `009c45643a727d8e297a92c92f9a9c3b55fd3ed1c46c820b4daccd27f2e51ff7`. Repeated wall times and particular White coordinates can vary. Neither this study nor the two historical diagnostic losses yields a qualifying score.
