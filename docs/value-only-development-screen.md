# Preregistered private static-value A/B (8 games maximum)

A and B are project-engine research builds, **not Rapfi players**. Their search
and instrumentation have the same frozen input-source manifest; only A uses the
external static value at eligible quiet leaves. It does not receive search,
moves, policy, opening choices or result claims from Rapfi. B is the compiled
non-neural control. The host source is a mixed worktree snapshot, not a single
published project release. Its source-manifest digest is the relevant identity.
No change of either binary, candidate ordering, expression, threshold or opening
after viewing outcomes.

Ordinary Standard, 15×15, exact five, no overline win. Preset six stones in
chronological Black/White/Black/White/Black/White order (x,y zero based):

| Pair | Six preplaced stones |
|---|---|
|1|(6,7) (7,7) (8,8) (6,8) (8,6) (7,9)|
|2|(7,6) (7,7) (5,8) (8,6) (9,7) (6,9)|
|3|(6,6) (7,7) (8,5) (7,4) (6,8) (8,8)|
|4|(8,6) (7,7) (5,7) (6,5) (9,8) (7,9)|

The four shapes differ from one another and from the first six plies of 25
previously recorded games, even allowing rotation, reflection, and translation.
The previous candidate ladder used four rather than six preset stones. These
are fresh test fixtures, not known balanced/perfect-play positions. Play A
Black then White on each. One shared logical CPU (3); both sides get one
thread, no pondering, the same strict 200ms/turn. Same symmetric unscored
tactical setup, followed by a separate fixed nonforced calibration on each
**actual persistent process**. Each calibration has a 15s setup deadline;
then RESTART before timed play. No replacing an unfavorable or slow result.

**Predeclared gate:** all 8 games valid; A ≥6 points (win=1, draw=½), AND A
scores >1 point in ≥3 of the 4 reversed pairs. Otherwise a completed series
does not meet the gate. Any time, engine or integrity failure stops the experiment;
no automatic forfeits, replay, next pair, Elo or Rapfi acceptance claim.

## Private runtime and rights boundary

The static inference helper is a private research use of the
[GPL-3.0-or-later value implementation](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/eval/mix9svqnnue.cpp)
from release 250615. The [weight repository's CC0 terms](https://github.com/dotb1ue/rapfi-networks/blob/918b757a129258e9e765f77fe17d507c2bb1a60b/LICENSE)
apply to the checked weight blobs, not the compiled GPL helper. The helper
eagerly opens four model blobs (freestyle, Standard, and two Renju) even though
only Standard is played. Pin and validate all four. Do not publish either
binary, helper, upstream source, weights, local paths, stderr dumps or license
bundles from the private archive. No claim that dynamic loading changes the
license. A public production engine is a separate decision.

Before staging, verify A, B, helper, host-source/build manifest, notices, known
system library fingerprints and all weight hashes. Only approved local inputs
are frozen under private/. All other environment variables are stripped; no
fixed-depth override or library preloading. Before each game, hash actual
executable-backed mappings of the two child processes: only A may have the
pinned helper and LZ4. The control sees no active neural evaluator. Check A's
startup 'loaded 1 1 1', positive neural leaves + active flag on the calibration,
B's non-neural counters, and per-timed-decision counters. A genuinely forced
or proven move can exit with zero nodes/leaves before static search. A searched
position silently falling back, missing counters, no neural leaves in the
entire scored game, unknown stderr, or a changed mapped binary invalidates
the fixture. Private stderr is retained; only normalized telemetry and the digest
are included in the portable trace. Fail closed instead of estimating a result.

## Repeatable commands (only after separate run approval)

    python3 -B tools/value_only_screen.py stage --state ABSENT_STATE --bundle PRIVATE_PINNED_BUNDLE --weights VERIFIED_ARCHIVED_WEIGHTS
    # Record the printed scope independently.
    python3 -B tools/value_only_screen.py run --state STATE --scope SCOPE_HASH
    python3 -B tools/value_only_screen.py audit --evidence STATE/evidence --scope SCOPE_HASH

Read-only evidence verification uses the pinned first-party supervisor,
development_ladder.py, and match.py; it does **not** load the helper, run either
engine, or require redistributing a model. Public numerical telemetry and
hashes prove consistency, not a signed remote attestation. A trial in progress
or interrupted with no final receipt has no gate decision and is not resumable.

    python3 -B tests/test_value_only_screen.py -v

All process tests in this suite use fabricated actors and inert helper/weights.

## Observed disposition: no game result

The first candidate received START and returned OK, but pre-play attestation rejected an unexpected file-backed executable mapping. No game move was issued, the control did not launch, and the other seven fixtures did not start. **Zero scored games, no strength decision.** The closed scope is not being reconstructed or retried. [Receipt](../benchmarks/value-only-85a23307-vs-control-200ms-stopped/receipt.json).

In a subsequent two-process **startup-only** check (START/ABOUT/END, no playing/search commands), the candidate mapped the host LZ4 library's declared dependency libxxhash.so.0, whose digest was absent from the preregistered list. This reproduced the mismatch without weakening the guard. The original stopped process did not preserve the SHA of the unexpected mapping, so the later [preflight](../benchmarks/value-only-85a23307-vs-control-200ms-stopped/startup-diagnosis.json) cannot retroactively attest its identity.

The following replays only the four original evidence files; the corroborating startup note is outside their receipt:

```sh
python3 -B tools/value_only_screen.py audit --evidence benchmarks/value-only-85a23307-vs-control-200ms-stopped --scope f8d79fa2e48f56f44c5ab30398a8389356354bd505a4954e83abb1ffbc99e5fe
```
