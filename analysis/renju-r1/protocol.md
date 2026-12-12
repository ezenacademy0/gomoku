# Ordinary Renju R1 — blind stock-only selection, version 1

This protocol covers paired ordinary placements only. Rule 4 on a 15×15
board is not a full RIF tournament. There is no opening negotiation, swap,
pass, claim, offer or agreed draw. Black starts at (7,7). Both independent
referees must agree: Black's exact five precedes simultaneous fouls, White
wins with five or more. A Black overline, double-four or real double-three
cannot be scored as a win by either participant.

1. Before generating any registered positions, commit registration.json,
   including this protocol, the digest of exactly one 32-byte private seed,
   the code, the baseline, all runtime assets, profile, blocked.json and
   additional.json. The first exclusion set is the 1,948 previously published
   keys (Standard A, all 740 v3 probes and prior diagnostic starts). The
   second is a sorted unique array of any further SHA-256 keys declared
   before registration. Neither includes results. Disclose what was covered;
   this is not assurance against unknown training-set overlap. Keep seed,
   positions and stock logs from engine workers until the contender and
   conditions are frozen. Never inspect a candidate or its responses here.
2. k = 0,...,499999; n = (7,8,15,16,17,18)[k modulo 6].
   SHAKE256(b"gomoku:renju:R1\x00" || seed || k as unsigned 4-byte big-endian)
   supplies n-1 unsigned big-endian 32-bit integers. From (7,7) alternate
   Black and White. Each integer selects by modulo from the lexicographically
   sorted vacant (x,y) points in [3,11]² within Chebyshev distance one of any
   previously placed stone. No returned engine move enters this sequence.
3. For each color require at least two distinct in-bounds straight five-cell
   segments containing two of its stones and no opponent. Require at least
   one unopposed three-stone segment in total. Reject any unopposed segment
   with four or five. Reject any prefix of 6+ stones whose key is in either
   exclusion set; reject any final key previously screened. Key: for each
   optional axis swap and independent axis signs, sort (x,y,zero-based move
   index mod 2), subtract the first x,y and XOR the first color; SHA-256
   of compact JSON of the lexicographically least list plus LF. This rejects
   rotations/reflections, translations, within-color reorders and color swaps.
   Check every prefix twice (span and bounded segments); skip forbidden or
   already terminal positions. A referee disagreement stops the screen.
4. Take at most 2,048 such trials. Start a fresh unmodified 0.44.01 stock
   process for each (development commit 1387d113; SHA-256
   ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468).
   One pre-registered logical CPU; one thread; strength 100; 32 MiB TT;
   database and pondering off. Verify normal v1 INFO rule 4 warmup,
   both Renju networks, evaluator and cleared TT. One BOARD with
   INFO max_depth 13, 15 s engine safety limit and 20 s external wall clock.
   A missing/invalid/late/foul stock decision, damaged evidence, or unclean
   process exit halts the run, never an alternative position or a win.
5. Reject a mate marker at any printed depth, a clean response without
   numeric completed d7/d10/d13, or |d7|>350, |d10|>350 or |d13| outside
   75...250 inclusive. Positive favors the side to move. Stop as soon as one
   qualifying board per each of (side to move × d13 sign) and the earliest
   additional qualifying board in any stratum exist. Output in trial order.
   Record every intent and result durably and allow a pause only after a
   completed trial. No alternate seed, relaxation, reordering or replacement
   after a failure or exhaustion. Hash the journal, receipt and split.
6. A complete R1 record only licenses a separate move-only comparison. It
   does not prove fairness or absence of a forced outcome. Score exactly
   five pairs with reversed colors, 20 s per move, same clocks and resources.
   Nine actual wins out of ten valid games is the move-only threshold.
   Any pass, foul, disagreement, interruption, protocol or timing error
   quarantines the attempt. This is never full-rule or RIF acceptance.
