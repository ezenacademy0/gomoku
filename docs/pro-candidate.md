# Candidate Pro and Long Pro (15×15 exact five)

This extension is not an official Piskvork command set. Before the first game
position, the host sends `START 15`, `INFO rule 1` and either
`INFO opening pro` or `INFO opening longpro`. INFO has no reply.
`YXOPENINGINFO` reports `OPENING PRO` or `OPENING LONGPRO` if that combination
was accepted. Treat UNKNOWN, a mismatch or ERROR as unsupported; do not score
that engine under this profile. `INFO opening none` switches the mode off.

BEGIN/TURN work as usual; send chronological relative-color BOARD entries when
restoring Pro history. The engine validates restrictions on both players. A
RESTART clears stones but keeps settings. To change an ongoing opening,
RESTART or send a complete fresh BOARD. SWAP2BOARD is not combinable with Pro.

Only the first black center placement is forced. The white second placement is
unrestricted and uses regular search. For black's third, the candidate scores
every empty point outside the central 5×5 or 7×7, then considers White's best
one-ply response to the highest-ranked options within a short time budget. The
host does not replay a scripted opening or pick the third placement. After the
opening, both players use ordinary exact-five search. This is a baseline
opening policy; legal opening choices do not establish strength against Rapfi.

Chronological Pro/Long Pro BOARD input rejects a replay that continues after an exact five, even when a later overline makes the final position no longer show that win. This does not change normal play; do not apply this chronology rule to unordered Standard BOARD fixtures. After Swap2 completion a fresh authoritative BOARD (or a reset to a new game) is required before incremental TURN/BEGIN; a failed BOARD does not clear the barrier.
