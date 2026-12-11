# Standard 20-second depth-cap diagnostic (not match evidence)
The production source permits at most ten completed iterative depths by default for serial
and opt-in split. Does the cap, rather than the clock, explain early responses? A small,
preregistered check found **yes on all four sampled serial boards; extra time changed zero
of four moves**. This is not strength evidence. No games were played or rescored.

## Method
- Eight completed games in `benchmarks/standard-20s-interrupted.jsonl`, SHA256
  `62078e021b1c784e78215e01a7af0ab953a9705319e088cae7e33cea917c8d92`.
  Selected candidate turns were frozen before running the current search: G1 ply9, G2 ply6,
  G3 ply17, G4 ply16. Ply includes original opening. These are historical positions,
  not a holdout for playing strength, and the four-turn sample is not a frequency estimate.
- Normal PBrain START 15 / INFO rule 1 / INFO timeout_turn 20000 / chronological BOARD.
  Original serial search SHA256 `202ec639f2555353e85fa28a67cac491981c0c27d03d0f2a3f3207e52497e48d`
  (Git blob `9810079fd861fcbfa4ab1e04bc725ce73a496bf9`), main SHA256
  `d6b4ed3e05ff0e0799ac52aee6f36d59919d8f50166c587c3ec16d61aaa9b2e2`.
  A single GNU C++17 -O3 binary counted recursive search calls on both arms and recorded
  exit branch. No changes to evaluation, move ordering or proof budgets. Cap16 enabled
  only for internally available budgets >=2000ms; unset switch retains cap10. At 20s,
  unchanged official guards target return at 19.800s, excluding small protocol overhead.
  Isolated single CPU (Linux x86-64), nice 19, new process per decision, wall includes
  process startup/shutdown. The optional multicore path was inspected, not benchmarked.
- Cap16 tested only for cases actually stopped by the ten-depth limit. A change of move
  was not to be called an improvement without independent adjudication.

| Candidate turn | Cap10: depth / recursive nodes / seconds | Cap16: depth / recursive nodes / seconds | Both moves (0-based) |
|---|---|---|---|
| G1 ply9 | 10 / 196,835 / 0.520 | 13 / 6,715,606 / 19.805 | (7,6) |
| G2 ply6 | 10 / 102,252 / 0.327 | 13 / 7,246,068 / 19.805 | (8,7) |
| G3 ply17 | 10 / 368,307 / 1.182 | 12 / 6,125,624 / 19.804 | (4,7) |
| G4 ply16 | 10 / 51,769 / 0.174 | 15 / 6,273,930 / 19.804 | (9,8) |

All cap10 exits: depth exhausted. All cap16 exits: time cutoff while searching the next depth;
no hard 20s PBrain overrun. Nodes count an incomplete last iteration too; listed depths are
completed only. G4 scored a large *negative* selective score in both arms, not a proved game
outcome. No method was used to credit a different non-losing move. 86.733 CPU seconds
combined for compilation plus eight measured decisions (the archive postclassification took
under 0.3s).

## Archived timing context, independently classified
The historical binary predates the current diagnostic. Of 152 candidate turns across the
eight games, median 0.348s, 121 under 2s, max 19.008s. Exact-five single-placement
enumeration independently identified 1 empty opening, 19 unique immediate opponent win
squares (all blocked), 8 multiple-endpoint opponent threats (all blocked one but not all),
124 with neither side immediately winning. Of these 124, 93 used under 2s, median 0.585s.
A historical non-immediate return might still have a search mate or another tactical exit:
**do not retroactively label these 93 depth-limited.** No archived stop reasons were logged.

## Decision
The cap is a real source of underutilization, but raising it expended about 79s across four
requests and changed none of the four moves. Keep default unchanged on this evidence.
If predictable long-clock compute is specifically desired, a separate opt-in ordinary
Standard experiment is defensible; short clocks and tactical exits should remain unchanged.
Any strength claim requires fresh prospective games under identical clocks/resources,
not another replay of these positions. No evidence here for other rules or multithread speed.
