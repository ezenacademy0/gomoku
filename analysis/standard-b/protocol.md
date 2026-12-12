# Standard B — blind supplementary replication, protocol 1

Registration precedes any stock evaluation of B. Frozen Lab 1 candidate:
4822c4812faaa5c6cfda48d677b050ef4db592d5, tree
4fa323e8b9d04193f994b6a90325d7d33fee9462. This is **not a replacement for A**
(22dd1c8f1e4968742d5a78c68df3decdc4ea0be8ae92b2c47a61c7064d68d582).
A, B and diagnostic results must be published separately, including failures.
B was designed after observing Black bias in A's stock-only screen and long
draws in development; the B sample itself was not selected on candidate results.
A stock filter does not prove fairness, tactical interest, or absence of a forced win.

- Hold a single private raw 32-byte seed; prepublish its SHA-256 and that of
  registration.json. Registration binds the generator, stock hash, protocol and
  sorted blocked-key list + source inventory. Preserve the blind until the candidate
  and all conditions are frozen. No engine invocation at registration time.
- Standard 15×15, black first. k = 0…499999, n = 9+(k mod 6) (9…14 plies).
  Each SHAKE256 draw starts at center, then samples from the sorted unoccupied
  Chebyshev-adjacent frontier in the central 7×7 using consecutive big-endian
  32-bit words modulo its size. Only unopposed five-cell windows count: at least
  two with two stones for each color, at least one with three of either color,
  none containing four or five. This forbids any completed prefix five or
  immediate one-move win. It is a tactical proxy, not a solvability claim.
- For every B proposal compare **all** prefixes starting at 6 stones with
  committed prefixes (length 6–14) of A, all 740 development trials including
  discarded v3 probes, both smoke starts, all pre-existing Lab 1 self-play and
  A/B diagnostic **starting fixtures** and forced wire probes per scope.json.
  Do not read candidate replies or outcomes. Reject identical end boards across
  B proposals. Canonicalize translation, D4, within-color order and color swap.
  No claim is made about inaccessible third-party NNUE training examples.
- In strict order evaluate up to 2,048 eligible unique boards, fresh pinned
  0.44.01 development stock process only, CPU 6, one thread, 32 MiB TT,
  strength 100, no pondering/database, 15s safety cap, max depth 13.
  Reject any printed depth with a mate marker, missing numeric d7/d10/d13,
  |d7| or |d10| > 350, or |d13| outside inclusive 100…250. A positive Eval
  favors the side to move (Black on even n, White on odd n); negate on odd
  n to obtain Black's perspective. No candidate, release, or human scoring.
- Stop at first prefix with five qualifying boards having 2 or 3 Black-favored
  evaluations and 2 or 3 Black-to-move starts (thus 2 or 3 of their complements).
  Use lexicographically earliest tuple of qualifying trial ordinals within
  this first feasible prefix. Dynamic programming keeps the earliest tuple at
  each count. Do not replace, relax, reorder, cherry-pick, or reseed. No set if
  exhausted or if protocol/clock/exit/receipt integrity fails. A clean early
  reply missing required depths is an ineligible trial; malformed evidence
  or interrupted execution halts the run. Save append-only intents and scores.
- Hash the split and journal before the candidate sees a single position. Match
  both colors per fixture under the same competition conditions as A. Neither
  split nor their union can promote a diagnostic to primary evidence. Report
  10 games separately, W/D/L, color sweeps, invalids, and the original criterion
  (at least nine actual wins; never draws or invalids). Never choose the better
  of A and B as the main result. Neither set establishes literal "10×" strength.

Offline integrity: python3 -B blind_standard_b.py
Replay after unblinding: add --audit --registration RECEIPT_SHA256.
Explicit live command requires --registration RECEIPT_SHA256 --stock PINNED_FILE
--assets ASSET_DIRECTORY, under taskset -c 6. The script will never run an
engine by default. Replay validates recorded ordering and eligibility, not
proof of engine execution. Rebuilding scope alone uses local source paths
in make_exclusions.py; the screener itself requires only its bundled files.

