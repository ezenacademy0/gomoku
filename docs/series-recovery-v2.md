# Recovery protocol 2: an incomplete result is not a lost process

`status` is read-only: it verifies the externally recorded scope digest, pinned
assets, immutable committed results, and attempt evidence. It never starts an
engine, adds a VOID marker, promotes a record, or changes the series. Inspect
only trusted state directories made by this harness (the pinned harness is
Python code).

    python3 -B tools/series_recover.py status --state STATE --scope KNOWN_SHA256

`ledger_cursor` (also `next_fixture`, for old readers) is the next *unscored*
fixture, **not permission to play it**. Read `may_resume`,
`next_permitted_fixture`, `disposition`, `reasons`, and `identity_blocks`. Exit
status zero on inspection means the report was produced, not that resumption
is allowed. A wrong scope hash or corrupted pinned file fails inspection.

- An accepted terminal with the pinned rules, a matching journal, and clean worker
  exit can be published exactly once. A complete ledger never launches a match.
- An explicit incomplete result, error, concluded journal marker, nonzero worker
  exit (including code 2), ambiguous terminal, mismatched raw reply, or torn
  record **quarantines the whole series**. No result or forfeit is invented.
  Status and repeated resume calls leave the evidence untouched. All attempts
  are inspected, including earlier fixtures and legacy VOID markers.
- Only a missing worker exit, while the writer lock is free, with matching
  fixture identity, heartbeat, validated nonterminal journal, completed warm-up
  and raw replies matching every recorded move for both players can be retried
  automatically from its original opening. Missing setup, normal END, unacknowledged
  replies, and evidence of partial shutdown require manual review. This is
  intentionally conservative. The protocol does not claim to identify what
  physically killed the process. A fresh fixture with no attempts is separate.
- A recorded timeout cannot be overridden with `--max-games` or
  `--finish-failed-series`. The latter only overrides an *arithmetically failed
  9/10 target*, not any evidence/clock/identity quarantine.
- A status taken while the writer lock is held reports BUSY, no permission
  and no next permitted fixture. No process is terminated by inspection.

## Old scopes: inspect, do not migrate in place

Use the same read-only status command with the **old** externally recorded
SHA-256. No re-import, new engines or conversion is needed to inspect.
Every old or unpinned scope stays read-only to v2, including archive imports.
V2 pins its own digest and the host fingerprint for both new imports and fresh
runs. An old binary does not learn a new policy: do not launch historical
controllers on closed scopes. Keep their records and any published terminal
disposition. If an independently authorized new trial is needed, use a separate
scope and a different candidate; do not copy prior scores or retry the known
failure to improve a score.

Example historical outcome (Standard, four planned at 500 ms): `finished=2`,
`counts={"loss":2}`, `ledger_cursor=3`, `disposition=QUARANTINED`,
`may_resume=false`, `next_permitted_fixture=null`. Rapfi failed its hard clock
on fixture 3, ply 12. No forfeit or replay; fixture 4 never started. Fixture 1
also has a prior verified nonterminal process-loss attempt which does not score.

## Linux tests (local fake engines only)

    python3 -B -m unittest discover -s tests -p 'test_series*.py' -v

For the original archived driver set `SERIES_TEST_MATCH` to its pinned copy of
`harness.py`. The tests simulate an actual fake-engine deadline, invalid move
response, killed controller, late/unacknowledged raw move, exit-only failure,
early journal end, prior VOID, duplicate writer and terminal promotion.
