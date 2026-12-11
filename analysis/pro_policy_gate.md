# Predeclared blind policy gate: no qualifying position (0/4 slots)

**There is no A/B result.** The four newly completed Pro/Long Pro games did
not contain a decision meeting the rule fixed before viewing the new policy:
the recorded move yields a direct opponent VCF in at most five attacking
turns **and** a legal alternative exists without that short certificate.
Each game counts as a miss; no later or substitute board was selected.
Neither comparison engine was launched, and no policy activation, timing,
win rate, failure rate, or strength difference was measured.

| Game | Actual candidate seat | Final ply | Candidate turns examined, ≥8 | Played move has no short opponent VCF | All legal moves proved losing |
|---|---|---:|---:|---:|---|
| 1 | Pro black | 26 | 9 | 6 | plies 21, 23, 25 (205, 203, 201 moves) |
| 2 | Pro white | 25 | 9 | 6 | plies 20, 22, 24 (206, 204, 202 moves) |
| 3 | Long Pro black | 28 | 10 | 8 | plies 25, 27 (201, 199 moves) |
| 4 | Long Pro white | 51 | 22 | 20 | plies 48, 50 (178, 176 moves) |
| **Total** | Both colors of each opening | | **50** | **40** | **10 boards, 1,975 move/witness pairs** |

The runner receipt and independent Pro opening referee confirm the scheduled
variants, seat alternation, valid third black placements, admitted move
order and board wins. Only actual candidate turns from ply 8 are counted.
A strict exact-five, five-attacker-turn search scanned the games without
a clock or beam cutoff. An independent secondary search generates possible
winning completions by walking maximal lines through the new stone rather
than the primary five-window recurrence; it agrees on all 50 played moves.
Separate ray-based replay checks every positive refutation on all 1,975
legal actions at the ten excluded, already-losing boards. No absence of
a bounded certificate is called a safe defense.

The fixture/rule preregistration hash is
`b308c2c75ec9417274a83ae685e5a8d136636a7d656e0e5ba321e7c2460a73d2`.
The completed immutable gate, before any new candidate output, is
`4d3144072577b26a77ee5a9138d3e261fd89d1b9e3038de2ccb2cd7476d6c652`.
Its empty row set and nullable comparison metric are explicit. A retrospective
**future-only** inventory of the last recorded move still unrefuted before
each all-loss interval is saved separately; those four pointers are not
new eligible positions. No model was used for it. The cheap scalar falls
within the unknown set for the first three pointers and picks a proved
loser on the fourth, which may be useful for future design, not promotion.

## Reproduction

Use standard Python with the repository's unmodified `audit_standard_vcf.py`
and `pro_opening.py`. Example from the project root:

```sh
DIR=benchmarks/pro-longpro-811c02dc-v2-500ms
python3 tools/freeze_pro_policy_gate.py "$DIR" > /tmp/eligibility.json
cmp /tmp/eligibility.json analysis/pro_policy_blind_v1.json
python3 tools/verify_pro_policy_zero_gate.py "$DIR" analysis/pro_policy_blind_v1.json > /tmp/reasons.json
cmp /tmp/reasons.json analysis/pro_policy_blind_exclusions.json
python3 tools/pro_policy_gate_grade.py analysis/pro_policy_blind_v1.json
python3 tests/test_pro_policy_gate.py
```
