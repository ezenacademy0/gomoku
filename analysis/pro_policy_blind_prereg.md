# Blind policy QA: four ordinary post-opening Pro/Long Pro decisions

Selection and scoring preregistered before examining game moves or seeing the
new policy candidate. Input is exactly the four receipt-matched completed
811c02dc-v2 500ms games in slot order: Pro black, Pro white, Long Pro black,
Long Pro white. This is retrospective about the recorded 811c02dc candidate;
it is independent of the forthcoming candidate. No fixed quota of positives,
substituted openings, replacement plies or post-selection of easier controls.

Within each game scan actual candidate turns in increasing ply order from
**ply eight inclusive**. First accept only if the actual move (i) did not
already end the game and allows a positive opponent direct continuous-four
win in **at most 5 of the opponent's turns**, AND (ii) at least one legal
move does NOT allow the same bounded family. If none qualifies, that entire
game is one miss; do not backfill. Squares are 0-based x,y and ply 1 is black.
After the third placement the ordinary board rule is standard exact five in
any direction for either color; overlines are legal and not winning.

Bound includes the final exact-five stone (a double-ended fork uses a turn
to create the fork and one to complete it). At each attack the opponent may
win immediately instead of blocking; unique ends force the block, distinct
ends win, no end is outside this family. At a selected board, enumerate ALL
legal points with NO timing/node/beam cutoff: compute opponent direct loss
after the move, and own forced win beginning with the specified move, each
within its own five-attack-turn bound; include an immediate own terminal win
and a counterwin that answers an opponent threat. If neither side proves the
position under these narrow tests, label UNKNOWN, not safe, saved, drawn, or
won. Independently replay each positive through a separate ray enumerator.
Provide the same labels for the actual recorded move, counts and every action.

Predeclared inexpensive baseline/control: choose by lexicographic tuple own
immediate exact-five, blocking an existing opponent exact-five, own immediate
winning endpoints created (cap two), opponents' hypothetical winning endpoints
created if they occupied this square (cap two), maximum contiguous run through
the candidate point (capped at 4, taking max across both colors), smaller
Chebyshev distance to center, then lower row-major index. No search. Separately
flag boards with an immediate root win or required single block, and whether
the actual recorded move already lets opponent win in 1 or 2 turns vs 3–5.
These make scalar/tactical controls visible; a scalar pass is not a solution
to the full game. A/B, if requested later, must grade the ACTUAL chosen actions
against the frozen labels; no credit for switching to another proved losing
move. No games, engines, or Rapfi process will be used to label positions.
