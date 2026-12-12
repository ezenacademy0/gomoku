# Freestyle F1 — registered stock-only screen, version 1

Purpose: freeze five 15×15 Freestyle starting positions, to be tested once
each way in a distinct run. This is not Standard A, development v3 or
Standard B. Selection must not read candidate binaries, replies, scores or
game outcomes. It makes no claim about unknowable NNUE training examples.

1. Commit the SHA-256 of a single unrevealed 32-byte seed, this UTF-8 protocol,
   blocked.json and scope.json before generating positions or running stock.
   Bind the exact selector code in a second preflight registration. No
   reseeding, changing criteria after observing positions, or best-of-runs.
2. Deterministic proposal k = 0,...,499999, n = (7,8,15,16,17,18)[k mod 6].
   Generate 4(n-1) bytes from SHAKE256(b"gomoku:freestyle:F1\x00" || seed ||
   k as 4 big-endian bytes). Black (7,7) first. Sequential unsigned big-endian
   32-bit words select by modulo from the lexicographically sorted (x,y)
   vacant frontier in [3,11]^2 at Chebyshev distance 1 from any placed stone.
   Alternate black and white. No engine move is ever fed to the generator.
3. Use only in-board horizontal, vertical and two diagonal five-cell segments
   containing stones of one color and no opponent. Require two or more
   two-stone segments per color and at least one three-stone segment in total.
   Reject any four- or five-stone segment, repeated or out-of-bounds stone,
   or any terminal prefix (Freestyle means contiguous five or more).
   For any prefix of length >=6 reject a key in the frozen exclusion set
   (1,948 keys, source inventory in scope.json, including A, all 740 v3
   stock trials, earlier smoke/diagnostic starts). Reject a final key
   already screened in F1. For each optional axis swap and both axis
   signs sort triples (x,y,i mod 2), i starting at 0. Subtract the first
   point and XOR its color, take the lexicographic minimum over transforms,
   SHA-256 of compact JSON plus LF. This identifies within-color reorder,
   D4, translation and color swap. Lengths disjoint from Standard B's
   9–14 exclude identical final positions, not every possible shared prefix.
4. Evaluate at most 2,048 such proposals in sequence with a fresh unmodified
   development Rapfi 0.44.01 (1387d113, executable SHA-256
   ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468)
   process per proposal, pinned runtime from v1, normal v1 warmup and TT
   clear, Linux CPU 2, 1 thread, 32 MiB TT, strength 100, no pondering/DB,
   INFO rule 0, INFO max_depth 13. One BOARD command; 15 s engine safety
   limit, 20 s external wall limit. Require the v1 engine setup, legal
   in-range decision, clean protocol and clean exit. Do not play out any game.
5. Consider completed depth lines from this single search, root side's POV.
   Reject mate markers at any printed depth or a clean early finish missing
   d7/d10/d13. Require numeric |d7|,|d10| <=350 and 75<=|d13|<=250 inclusive.
   Positive favors side to move (Black for even n, White for odd n).
   Keep the first qualifying proposal per each of four strata
   (to-move color × d13 sign) and the earliest additional qualifying proposal
   in any stratum. Stop immediately upon all four plus one extra; output in
   original trial order. This yields 2:3 or 3:2 each for Black-to-move,
   Black-favored and mover-favored positions, without optimizing scores.
6. Log an intent and an outcome per trial with fsync. A requested pause is
   allowed at a completed trial boundary only; resume after deterministic
   replay against the original pins. Abort on damaged/incomplete history,
   changed pins, malformed/duplicated depth, timeout, runtime or protocol
   failure. No alternate split or relaxation if exhausted. Freeze split and
   journal hashes and candidate identity before disclosing to engine workers.
   Publish shortfalls as well as successes. Replay checks stored evidence;
   it cannot authenticate historical execution. Nonzero moderate evaluations
   and active lines are proxies, not evidence against draws or forced wins.
   Evaluate 5 paired starts each color (10 games) at 20 s/move separately;
   9 actual wins, not draws or invalids, is the pre-existing criterion.
