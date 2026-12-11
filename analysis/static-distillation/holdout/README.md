# Untouched synthetic trajectory validation of positional distillation

**Result:** the fitted model approximates the frozen teacher better than the side/phase-only control, but not as closely as the calibrated existing static evaluation across these 60 unseen positions. No new playing-strength or move-quality evidence.

| Expected-score metric | Simple side + phase | Inherited static | Fitted model |
|---|---:|---:|---:|
| Full mean absolute error (6 equal-size families) | .28293 | **.20027** | .21263 |
| Correctly ordered pairs (teacher gap ≥.05; no ties) | 36/70 | **56/70** | 55/70 |
| Rank agreement, equally weighting each family | .540 | **.786** | .750 |

Teacher: standard 15×15 static WDL only; p = W+.5D from current side's perspective. These labels are neither true endgame outcomes nor game results. Four open-four polarity controls and one replay/reset check passed. No opponent moves, hint, search or game. All six deterministic synthetic 35-ply paths frozen intact before observing model estimates. 60 unique positions equally cover Black and White, plies 8/11/14/17/20/23/26/29/32/35. All legally reachable, with no current exact-five win or immediate winning square for either side. No scored D4 collisions with any of the 1,645 developer boards (1,129 train, 452 other synthetic, 64 historical) and no train row even matched an unscored prefix. This is *six* paths, not 60 unrelated games.

Our preregistered mild p∈[.2,.8] subset is inadequate for a separate robust conclusion (12 positions, 4 families; 6 informative pairs, 3 families, below minima 16/4 and 20/4 respectively). Macro-family mild MAE simple/inherited/fitted .17320/.26103/.22289, descriptive only. Teacher p averaged .891 for Black to move, .729 for White; model means .744/.705. 48/60 extreme teacher scores dominate the full error metric.

The developer also preregistered equal averaging by confidence, not by board. This produces a different ordering. Mean absolute error simple / inherited / fitted:

- |p-.5| < .1, 5 rows: .189751 / .255335 / .195781.
- .1 ≤ |p-.5| < .3, 7 rows: .205636 / .280705 / .230576.
- |p-.5| ≥ .3, 48 rows: .303912 / .182810 / .211767.
- Unweighted three-bin mean: .233100 / .239617 / **.212708**.

The fitted predictor therefore passes the developer's per-bin external noninferiority condition, but this does not reverse the result for typical test positions or establish generalization on realistic middlegames. No recalibration, test-directed retraining or match was conducted.

## Reproduce as a local original-experiment audit

Requires the existing, authorized pinned local teacher release and frozen developer model; no release assets are redistributed here. All paths can be chosen locally. First run each to create output, or use original files to inspect it. Grade will not overwrite a prior report.
    
    python3 -B generate.py frozen.json
    python3 -B label.py frozen.json /path/to/pinned/local/rapfi labels.json
    python3 -B prepare_identity.py /path/to/frozen/trainer/corpus.json frozen.json trainids.json
    python3 -B predict_frozen.py /path/to/frozen/trainer frozen.json predictions.json
    python3 -B grade.py frozen.json labels.json predictions.json trainids.json new-report.json

Board sha 956bc0788f40d8ff487defc2e6be0dc35aa6e4376bb1027e31f5a5a3bf58ff68; labels 75b70b5327cd772b3e6b06b69e95eedd7a90eba912301361c85a3d2bd16b7c00; graded report 0540ff97cb732bb9fe3fb15a634fb5459be1ce1ad30f8c860e479f94e0a0f148. Model freeze d71757ab2ec6bec275c1868810eccf6740dff50b69d3dd5b6ce19d92cb295027. Neither stock teacher nor model assets are included in this independent evidence directory.
