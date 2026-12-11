# Offline static-value imitation: faster inference, no production promotion

We tested whether a compact, original position evaluator could approximate a static teacher on
15×15 Standard without paying for full neural inference at each search leaf. It sometimes
approximates the teacher more closely, but the incumbent did better on the full independent
60-position set. **Keep the existing evaluator.** No matches, promotion, redistribution of
coefficients, or claim about win probability against another engine.

## Study design

A local, hash-verified [Rapfi static evaluator (GPLv3+)](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/eval/mix9svqnnue.cpp)
used the Standard model at [this pinned Networks revision](https://github.com/dotb1ue/rapfi-networks/blob/918b757a129258e9e765f77fe17d507c2bb1a60b/README.md).
That revision [documents CC0 for the weights](https://github.com/dotb1ue/rapfi-networks/blob/918b757a129258e9e765f77fe17d507c2bb1a60b/LICENSE).
The teacher returned only side-to-move static scores, not moves, policies or searches.
Target was W + 0.5 D, recovered to within native rounding from W − L. This is the
teacher's assessment, not a game's observed outcome. No weights or upstream source
were copied into the student. This report contains neither evaluator binary nor coefficients.

Fit once: ordinary ridge, 114 original geometric/tempo inputs including own/opponent
open-line masks, exact-five outer obstructions, shared threat directions and local stone pairs.
Two separate baselines received the same training: (a) color to move and turn progress,
(b) those features plus calibrated incumbent static evaluation. 1,129 generated positions
from 144 independently seeded trajectories trained the predictors. Three held-out checks:
452 positions from 57 whole generated trajectories; 64 quiet positions from 8 previously
published real games (not used for training; known historically); and 60 independently held
positions from six new legal trajectories. Exact-five terminal boards or immediate
wins by either side were excluded. Full colored board rotations/reflections were excluded
across sets; the independent six were also collision-checked. The three predictors froze
before independent testing. Prelabel split SHA256: f3d1b283ce956ac4554ea0e2383d8b506fdf17e722581b10ee4d4640fadd5b2e.

| Dataset | MAE over all positions: tempo / incumbent / student | MAE with equal weight for three teacher-confidence bins: tempo / incumbent / student |
|---|---|---|
| Generated, 452 | .3191 / .2020 / **.1953** | .2232 / .2022 / **.1671** |
| Historical games, 64 | .3761 / .3514 / **.3358** | .3241 / .3562 / **.3230** |
| Independent, 60 | .2829 / **.2003** / .2126 | .2331 / .2396 / **.2127** |

Bins use |target − .5|: below .10, .10–below .30, and at least .30. The prespecified
generated equal-bin result improved 17.3%, but raw MAE improved only 3.3%. In the
historical sample the student only tied the trivial progress baseline on equal-bin MAE.
On the independent set, the student met the preregistered equal-bin tolerance while
*losing* to the incumbent on full MAE and ordering: 55/70 versus 56/70 eligible
same-family/side comparisons (tempo 36/70). Its independent low/middle/high errors
were .1958/.2306/.2118, versus incumbent .2553/.2807/.1828, on just 5/7/48 positions
respectively. Unbalanced strata do not justify selecting the most favorable metric.
Nothing here supplies evidence of better move selection or playing strength.

## Local timing, not search throughput

The full geometry recomputation plus score took roughly 7.4–7.9 μs per position across
three repeated runs. Incremental features matched full recomputation on 16,544 push/pop
checkpoints per pass across 456 oriented histories; rotations/reflections gave exactly
the same native student prediction. Cached score alone took 0.13 μs, *not* a full update.
A paired single-core experiment on the same 57 held-out positions timed make + child
score + undo across varied local empty points (512 per position, three repeats with
ordering alternated by board). Across-board medians were 2.02–2.10 μs for the original
incremental prototype and 6.05–6.18 μs for the verified static neural component.
Initial position setup is excluded; this is not whole-engine throughput. Non-evaluated
tree edges also incur update costs if the cache is maintained everywhere. Current
production search uses its own heuristic, not the slower neural component. The
1,645 static label queries used about 0.195 process CPU seconds after initialization.
This bounded offline study involved no network requests, paid resources or games.
