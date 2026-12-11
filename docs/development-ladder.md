# An eight-game development screen: candidate A versus candidate B

This is a separate, predeclared local ladder, not a Rapfi run or an acceptance
test. A is the proposed engine, B the reference. Use two standalone pbrain
executables; do not use engines requiring networks, mutable books, external
weights or relative configuration files in this tool. A and B must have
different pre-approved SHA-256 hashes. The launcher passes neither engine the other binary path;
each has its own working directory. This is **not** an isolation sandbox.

Four fixed positions, in zero-based chronological Black/White/Black/White order:

| Pair | First four stones |
|---|---|
| 1 | (7,7) (9,8) (6,8) (7,5) |
| 2 | (7,7) (9,7) (6,9) (8,5) |
| 3 | (7,7) (9,9) (8,6) (5,8) |
| 4 | (7,7) (10,8) (7,9) (8,6) |

Each position is played twice, A Black then A White. None is the old empty-board
fixture or a rotation/reflection of the other old Rapfi openings: the four
second-stone offsets from center have distinct sorted absolute values (1,2),
(0,2), (2,2), (1,3), versus (0,1)/(1,1) in the old nonempty fixtures.
No claim is made that these openings are theoretically balanced or representative.

**Predeclared screen:** all eight games scored, A earns at least 6 of 8 points
(win=1, draw=½, loss=0), and A earns more than one point in at least three of
the four two-color pairs. Otherwise a complete screen is NOT_MET. A timeout,
malformed/illegal move, missing/unclean process exit or interrupted session
stops the trial: NO_DECISION, no forfeit, no replay or skipping to a different
opening. These are four paired openings, not eight independent samples; do
not estimate Elo or infer general superiority from a pass.

**Clock and referee:** Standard, 15×15, exactly five wins; an overline alone
does not. Both sides receive `INFO timeout_turn 200`, `INFO timeout_match 0`,
`INFO thread_num 1`, `INFO pondering 0`, and share the same selected Linux
logical CPU (inherited process affinity). Single-thread/no-ponder options
are requests; CPU affinity is enforced but does not reserve an uncontended CPU.
The setup clock is 15 s per setup request, separate from the 200 ms wall clock
for each scored request, with fresh processes and identical tactical warm-up.
A clock failure does not become an opponent win. Each accepted coordinate and
elapsed time is independently replayed with an exact-five window enumerator.
No Rapfi strength, model, weights, or special commands are needed.

## Run only an explicitly authorized comparison

    # Stage: no engines launched. Use an ABSENT STATE and independently verified hashes:
    python3 -B tools/development_ladder.py stage --state STATE --cpu CPU \
      --a NEW_BINARY --a-sha SHA_A --b REFERENCE_BINARY --b-sha SHA_B
    # Record the printed scope hash before play, then (only if authorized):
    python3 -B tools/development_ladder.py run --state STATE --scope SCOPE_SHA
    # No engines launched; also works with the evidence/ directory copied elsewhere:
    python3 -B tools/development_ladder.py audit --evidence STATE/evidence --scope SCOPE_SHA

Select one CPU already allowed to the process. The exact ladder and match.py
hashes are embedded in the manifest; use that version to audit. The frozen
executables belong under private/ and need not be published. Copy the entire
evidence/ directory to share, together with the external scope SHA. It contains
preregistration, start marker, per-game logical request/reply/INFO/exit traces,
board and per-move ns, plus the completion receipt and SHA-256 of each game.
Record the receipt SHA-256 separately when publishing; the in-directory hashes
are consistency checks, not a signature or independently trusted timestamp.
An absent receipt leaves the gate undecided; a torn record or evidence hash
mismatch fails audit. The one-shot tool refuses to overwrite or resume a
started trial. Do not evade that rule by creating another state directory.

    python3 -B tests/test_development_ladder.py -v

Tests use trivial scripted actors only. They cover color reversal, input and
trace hashes, timeout under the actual hard clock, protocol errors, overlines,
D4 opening separation, and threshold edge cases.

## Recorded initial comparison

Proposed A (own-VCF, SHA-256 46f8911e…) versus original B (M1, ce1c0f79…): all eight scored, 4–4, no draws or timeouts, 1:1 in all four pairs, Black won all games. The gate was not met. On a shared host both engines were limited to logical CPU 3; no exclusive-host claim. The receipt and all evidence are portable (no binaries):
```sh
python3 -B tools/development_ladder.py audit --evidence benchmarks/ladder-own-vcf-vs-m1-standard-200ms --scope 792044116bf7669e0547c08305b9edcd68ed270840041f9bdf2fa5fb580fa86f
```
