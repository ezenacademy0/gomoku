# Classic RIF: one genuinely negotiated opening, candidate policy versus itself

This is a **candidate-side opening-policy prototype**, not stock Rapfi and not a won game. Two separate processes run the same named policy, `candidate-rif-window-v1`, as participants A and B. The referee supplies no moves, swap outcome or offers. Each process receives only its seat, current color ownership, prior placements and (at selection) the actual two proposed points. The referee checks every action and played stone before asking the next participant. No Rapfi process was run.

| Decision | Who actually made it | Result (zero-based x,y) | Work | Observed wall time |
|---|---|---|---:|---:|
| First three | A, provisional Black | Black (7,7), White (7,6), Black (6,6) | 314,808 evaluations; all 26 opening classes | 8.10 ms |
| Choose colors | B | **Keep White.** Estimated Black value −17; White utility +17 | 12,108 | 0.90 ms |
| Fourth stone | B as White | (6,7) | 12,108 | 0.50 ms |
| Two possible black fifths | A as Black | (5,5) and (8,5), different colored-shape symmetry classes | 1,981 | 0.68 ms |
| Select actual B5 + play W6 | B as White | Chose Black (8,5), then played White (4,9) | 440; all 220 sixth choices on *each* of the two separate boards | 0.36 ms |

White's independent process valued the black fifths at 0 and −17 in **Black's** units and selected −17. The rejected offer did not become a stone or a block. On the six-stone handoff the frozen ordinary-placement candidate (`29a5e9a2…`) consumed the genuine chronological Renju `BOARD` and produced a legal B7 (5,8) as A in 428.80 ms (500-ms cap; isolated query, no game). Both the opening actor processes and the placement probe exited cleanly. [Negotiation trace](research_trace.json), [placement receipt](handoff.json).

**Policy.** Enumerate the 26 canonical central opening classes. For a hypothetical board, signed static score is the sum of every five-intersection window: a black-only window adds and a white-only window subtracts a stone-count weight (0, 1, 8, 42, 240, 4000); a mixed window is zero. On the held six-stone boards there are at most three stones of either color. These are heuristic points, not win probabilities. For each color decision:
- For each fourth, forecast Black's **second-best distinct** fifth, because White can reject Black's strongest. Static ranking examines all 222 fourths, deepening only the six lowest. For each of those, rank all 221 fifths, evaluate the eight strongest distinct classes through **every** legal W6, and take the two best minima. This is not an exhaustive search over all fourth/fifth continuations.
- White selects the lower-valued offer and minimizes again over legal sixth moves in its own process. Ties are deterministic by row-major cell index. Whole colored board equivalence uses translation, rotation and reflection.
- B swaps for Black when predicted Black utility is strictly positive, otherwise stays White. A anticipates this and chooses the triplet maximizing its own worst utility (minimizing the absolute predicted Black score). **All 26 estimated values in this version are negative (−108 to −17).** The leaf immediately after White plays can systematically favor White. This experiment does not establish a well-calibrated color-selection policy or a reliably strong opening.
- Each of the five actual actions, including **both offered options and W6 together**, has one 500-ms wall clock including protocol and referee checks. The actor checks a 450-ms internal stop and at most 340,000 static evaluations per action. A partial search, missing/duplicate alternatives, out-of-turn actor, foul/illegal input, or deadline is rejected, not converted to a default move. Shared Linux host, CPU 2 only.

**Independent check.** The offline Python oracle reconstructs the evaluator by distributing window contributions across every empty cell, independently recomputes D4 triplets and all candidate branches, checks the color/second-best-offer/choice math, and replays the exact transition against the existing RIF referee. Synthetic corruption and alternate-seat tests include malformed or equivalent offers, swapped roles, unauthenticated moves, missing branches, altered work and wrong color tags. The replay alone runs no engine. Contrast this with the [earlier official-binary terminal-only probe](../rif-terminal/README.md), which used a *fixed* pair of offers and did not negotiate an opening.

From repository root (suggested directory `analysis/rif-policy`):
```sh
d=analysis/rif-policy
python3 -B "$d/replay_rif_policy.py" "$d/research_trace.json"
c++ -O3 -std=c++17 -Wall -Wextra -Werror "$d/rif_actor.cpp" -o /tmp/rif_actor
RIF_ACTOR=/tmp/rif_actor python3 -B "$d/test_rif_policy.py"
# Optional new candidate-only opening, no match. Timing may differ.
python3 -B "$d/negotiated_rif.py" /tmp/rif_actor > /tmp/rif-trace.json
```
The trace SHA-256 is `e9e762a1396084bff13b98b73729c75ad79c9f60c4e8dbb6e12197127dcd4e74`. A real match would still need separately named and validated opening policies for both participants, fair settings and actual scored games. This experiment is not a qualification result.
