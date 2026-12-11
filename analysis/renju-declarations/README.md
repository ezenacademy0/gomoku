# Genuine candidate-only declarations: Yamaguchi and Soosõrv-8

Two independent processes running `candidate-window-declaration-v1` completed one six-stone opening under each named rule on CPU 2. These are **not RIF substitutions**, placement games, Rapfi comparisons or strength tests. Each actor selected only from the observed board and decisions. The referee validated sides, phases, declaration sizes, coordinates, forbidden moves, symmetry and time; it did not choose a move or a declaration. [Full decisions, clocks, scored frontiers and roles](candidate_openings.json).

| Rule and declaration | Decisions actually made | Max decision wall time |
|---|---|---:|
| **Yamaguchi:** initial A chose triplet + N=1 from 26 × 12 alternatives | A placed B (7,7), W (7,6), B (6,6); B kept White, W4 (5,5); A proposed B5 (5,7); B selected it, W6 (6,5) | 11.86 ms |
| **Soosõrv-8:** White B chose W4 (8,4) + N=1 from six fourths × eight counts | A placed B (7,7), W (6,6), B (6,5); B kept White; after W4+N **A as current Black explicitly kept Black** (predicted value zero); A offered B5 (7,5); B selected it, W6 (8,5) | 12.13 ms |

Coordinates are zero-based. **Both unseeded negotiations selected N=1 and did not swap.** At the final choice these actors therefore had only one fifth to select, but searched all 220 legal sixth cells. This does not show a broad or well-calibrated competitive opening repertoire. Two separate protocol tests supplied nontrivial legal mid-opening states: Yamaguchi N=17 led to 17 inequivalent actual proposals and 17×220 sixth evaluations; in Soosõrv N=8 the acting Black chose the second swap, the new Black supplied eight inequivalent candidates, and the new White selected/played. Those seeded cases are tests, not extra unseeded openings or game results.

## What changes between the rules

- Under the [RIF's Yamaguchi rules](https://www.renju.net/rule/5/), A gives the starting pattern **and N together**. The next player may swap. White chooses W4, Black must supply N non-equivalent alternatives, and White selects one and plays W6. The official description does **not** impose Soosõrv's eight-offer cap. The policy's *own* first-player menu is 1…12, a computational restriction rather than a rule. Later phases accept feasible larger supplied declarations; the host checks the number of free cells and equivalence. An impossible/insufficient frontier fails closed.
- Under the [RIF's Soosõrv-8 rules](https://www.renju.net/rule/24/), the initial triplet has no declaration; the other player may swap. Now **White places W4 and declares 1…8 together**. The *current Black* decides whether to swap again. Only after that decision are the offering Black and selecting White locked in. No second swap is accepted under Yamaguchi. This is ordinary Soosõrv-8, not its indulgence variant.

## How the candidates actually decide

They reuse the [Classic candidate's](../rif-policy/README.md) signed unblocked-five-window evaluation and canonical geometry. For a fixed fourth, each Black fifth is valued at its **minimum** across White's legal sixth moves. Sort non-equivalent fifths by decreasing Black value. If N must be offered, Black's best N and White's free selection yield the **Nth-highest** value, not the highest individual fifth. The player who actually selects receives the offered coordinates, not the proposer's forecasts, and recomputes its own W6 on each of the N boards.

Yamaguchi's triplet and N maximize the initial player's worst utility after a possible swap. The other participant takes Black for positive predicted Black value, else keeps White. White chooses W4 to minimize Black value. In Soosõrv-8, White's W4 and N face another color choice, so that actor minimizes the **absolute** predicted Black value. At the second swap the current Black keeps Black for non-negative value, else takes White. For the first swap in this identical-model, zero-sum forecast, the provisional Black role is worth the best absolute value thanks to that later right; the initial chooser takes Black only if that value is positive. Zero-value ties retain current colors. Non-swap comparisons always use numeric evaluation rather than a fixed referee answer.

Each proposal class and allowed declaration count is evaluated in opening forecasts. All 222 W4 cells receive static ranks but only six are deepened. All 221 B5 cells receive static ranks; normally the first 16 inequivalent classes are deepened (expand to at least N when responding to a larger declaration). Every one of the 220 W6 cells is evaluated per included fifth. Computations for different N reuse one shared score frontier and clock; no separate per-alternative clock. Both initial actors made 589,368 static evaluations, under a 650,000 work ceiling and 450 ms internal / 500 ms external per-action budget. White's terminal horizon can bias scores: the Yamaguchi model's best declaration **was 1 for each of the 26 classes**, not just the selected one. No calibration or victory claim follows.

## Offline checks

The independent Python scorer enumerates window contributions again, recalculates every retained branch and corresponding declaration/right, verifies all work counts, and replays the official stage sequence with the host. Source and trace IDs are pinned in the evidence; recorded wall times are not remote attestation. Trace SHA-256 `7232a30599bb0ca965d05781c2f9812ddf5219da1e5c87ca79325766f68d97ba`. To reproduce from repository root (suggested location `analysis/renju-declarations`):

```sh
d=analysis/renju-declarations
python3 -B "$d/replay_variants.py" "$d/candidate_openings.json" # launches no engine
python3 -B "$d/build.py" /tmp/variant_actor
VARIANT_ACTOR=/tmp/variant_actor python3 -B "$d/test_variants.py"
# Optional fresh candidate-only negotiation, never Rapfi:
python3 -B "$d/negotiate_variants.py" /tmp/variant_actor > /tmp/declared.json
```
